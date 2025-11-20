import os
import csv
import time
from typing import Dict, Any, List, Optional
from celery import Task
from celery.utils.log import get_task_logger
from redis import Redis
from sqlalchemy.orm import Session

from .celery_app import celery
from .database import SessionLocal
from .crud import upsert_products_batch, truncate_products
from .config import REDIS_URL


logger = get_task_logger(__name__)
redis = Redis.from_url(REDIS_URL, decode_responses=True)

PROGRESS_PREFIX = 'import_progress:'


def update_progress(task_id: str, current: int, total: int) -> None:
    """Update progress in Redis."""
    progress = {
        'current': current,
        'total': total,
        'percent': int((current / total) * 100) if total > 0 else 0,
        'status': 'processing',
        'timestamp': int(time.time())
    }
    redis.hset(f"{PROGRESS_PREFIX}{task_id}", mapping=progress)


def get_progress(task_id: str) -> Dict[str, Any]:
    """Get current progress from Redis."""
    data = redis.hgetall(f"{PROGRESS_PREFIX}{task_id}")
    if not data:
        return {
            'status': 'not_found',
            'current': 0,
            'total': 0,
            'percent': 0
        }
    return {
        'status': data.get('status', 'unknown'),
        'current': int(data.get('current', 0)),
        'total': int(data.get('total', 0)),
        'percent': int(data.get('percent', 0))
    }


@celery.task(bind=True, name='import.products')
def import_products(self, file_path: str, batch_size: int = 1000) -> Dict[str, Any]:
    """
    Import products from a CSV file in batches.
    
    Args:
        file_path: Path to the CSV file
        batch_size: Number of rows to process in each batch
        
    Returns:
        Dict with import statistics
    """
    task_id = self.request.id
    db: Session = SessionLocal()
    total_rows = 0
    processed_rows = 0
    batch = []
    start_time = time.time()
    
    try:
        # Initialize progress
        redis.hset(f"{PROGRESS_PREFIX}{task_id}", 'status', 'started')
        
        # Count total rows (for progress tracking)
        with open(file_path, 'r', encoding='utf-8') as f:
            total_rows = sum(1 for _ in csv.DictReader(f)) - 1  # Subtract header
        
        redis.hset(f"{PROGRESS_PREFIX}{task_id}", 'total', total_rows)
        
        # Process file in batches
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row_num, row in enumerate(reader, 1):
                try:
                    # Normalize and validate row data
                    sku = (row.get('sku') or row.get('SKU') or '').strip()
                    if not sku:
                        logger.warning(f"Skipping row {row_num}: Missing SKU")
                        continue
                    
                    product = {
                        'sku': sku,
                        'name': (row.get('name') or '').strip(),
                        'description': (row.get('description') or '').strip() or None,
                        'price': _parse_float(row.get('price')),
                        'active': _parse_bool(row.get('active', 'true'))
                    }
                    
                    batch.append(product)
                    
                    # Process batch if size reached
                    if len(batch) >= batch_size:
                        _process_batch(db, batch)
                        processed_rows += len(batch)
                        batch = []
                        
                        # Update progress
                        update_progress(task_id, processed_rows, total_rows)
                        
                except Exception as e:
                    logger.error(f"Error processing row {row_num}: {str(e)}")
                    continue
            
            # Process remaining items in the last batch
            if batch:
                _process_batch(db, batch)
                processed_rows += len(batch)
        
        # Finalize
        duration = time.time() - start_time
        result = {
            'status': 'completed',
            'processed': processed_rows,
            'total': total_rows,
            'duration_seconds': round(duration, 2),
            'rows_per_second': round(processed_rows / duration, 2) if duration > 0 else 0
        }
        
        redis.hset(f"{PROGRESS_PREFIX}{task_id}", mapping={
            'status': 'completed',
            'current': processed_rows,
            'total': total_rows,
            'percent': 100,
            'result': str(result)
        })
        
        return result
        
    except Exception as e:
        logger.error(f"Import failed: {str(e)}")
        redis.hset(f"{PROGRESS_PREFIX}{task_id}", 'status', 'failed')
        redis.hset(f"{PROGRESS_PREFIX}{task_id}", 'error', str(e))
        raise
    
    finally:
        db.close()


def _process_batch(db: Session, batch: List[Dict[str, Any]]) -> None:
    """Process a single batch of products."""
    try:
        upsert_products_batch(db, batch)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Batch processing failed: {str(e)}")
        raise


def _parse_float(value: Any) -> Optional[float]:
    """Safely parse a float value."""
    if value is None or value == '':
        return None
    try:
        return float(str(value).strip())
    except (ValueError, TypeError):
        return None


def _parse_bool(value: Any) -> bool:
    """Safely parse a boolean value."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in ('true', '1', 'yes', 'y')
    return bool(value)
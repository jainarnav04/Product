from celery import Celery
from celery.signals import worker_process_init, worker_shutdown
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from .config import CELERY_BROKER_URL, CELERY_RESULT_BACKEND, DATABASE_URL
import logging

# Configure logging
logger = logging.getLogger(__name__)

# Initialize Celery
celery = Celery(
    'acme_importer',
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=['backend.app.tasks']
)

# Global DB session factory
db_engine = None
SessionLocal = None

def init_db():
    """Initialize database connection for Celery workers."""
    global db_engine, SessionLocal
    if db_engine is None:
        db_engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            pool_recycle=3600,
            pool_size=5,
            max_overflow=10
        )
        SessionLocal = scoped_session(
            sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=db_engine
            )
        )

@worker_process_init.connect
def init_worker(**kwargs):
    """Initialize worker session when a worker process starts."""
    logger.info("Initializing worker process")
    init_db()

@worker_shutdown.connect
def shutdown_worker(**kwargs):
    """Clean up worker resources on shutdown."""
    global db_engine
    if db_engine:
        logger.info("Shutting down worker process")
        db_engine.dispose()

# Celery configuration
celery.conf.update(
    # Task settings
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_acks_on_failure_or_timeout=False,
    
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    worker_max_memory_per_child=300000,  # 300MB
    
    # Result backend settings
    result_backend=CELERY_RESULT_BACKEND,
    result_expires=3600,  # 1 hour
    
    # Task time limits
    task_time_limit=3600,  # 1 hour
    task_soft_time_limit=3300,  # 55 minutes
    
    # Serialization
    accept_content=['json'],
    task_serializer='json',
    result_serializer='json',
    
    # Task routes
    task_routes={
        'backend.app.tasks.import_products': {
            'queue': 'imports',
            'delivery_mode': 'persistent'
        }
    }
)

# Add this to ensure tasks are properly registered
celery.autodiscover_tasks(['backend.app'], force=True)
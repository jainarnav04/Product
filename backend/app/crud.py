from typing import List, Dict, Any, Optional
from sqlalchemy import select, update, delete, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models, schemas


def upsert_products_batch(db: Session, rows: List[Dict[str, Any]]) -> None:
    """
    Upsert a batch of products using ON CONFLICT on lower(sku).
    
    Args:
        db: Database session
        rows: List of product dictionaries with keys: sku, name, description, price, active
    """
    if not rows:
        return
        
    stmt = insert(models.Product).values(rows)
    
    # Use the index on lower(sku) for conflict detection
    do_update_stmt = stmt.on_conflict_do_update(
        index_elements=[func.lower(models.Product.sku)],
        set_={
            'name': stmt.excluded.name,
            'description': stmt.excluded.description,
            'price': stmt.excluded.price,
            'active': stmt.excluded.active,
            'updated_at': func.now()
        }
    )
    
    db.execute(do_update_stmt)
    db.commit()


def get_products(
    db: Session, 
    skip: int = 0, 
    limit: int = 50, 
    filters: Optional[Dict[str, Any]] = None
) -> List[models.Product]:
    """
    Retrieve products with optional filtering and pagination.
    
    Args:
        db: Database session
        skip: Number of records to skip
        limit: Maximum number of records to return
        filters: Dictionary of filter conditions (sku, name, active)
    """
    query = select(models.Product)
    
    if filters:
        if 'sku' in filters and filters['sku']:
            query = query.where(models.Product.sku.ilike(f"%{filters['sku']}%"))
        if 'name' in filters and filters['name']:
            query = query.where(models.Product.name.ilike(f"%{filters['name']}%"))
        if 'active' in filters and filters['active'] is not None:
            query = query.where(models.Product.active == filters['active'])
    
    query = query.offset(skip).limit(limit).order_by(models.Product.id)
    return db.execute(query).scalars().all()


def get_products_count(
    db: Session, 
    filters: Optional[Dict[str, Any]] = None
) -> int:
    """Get the total count of products matching the filters."""
    query = select(func.count(models.Product.id))
    
    if filters:
        if 'sku' in filters and filters['sku']:
            query = query.where(models.Product.sku.ilike(f"%{filters['sku']}%"))
        if 'name' in filters and filters['name']:
            query = query.where(models.Product.name.ilike(f"%{filters['name']}%"))
        if 'active' in filters and filters['active'] is not None:
            query = query.where(models.Product.active == filters['active'])
    
    return db.execute(query).scalar_one()


def get_product(db: Session, product_id: int) -> Optional[models.Product]:
    """Get a single product by ID."""
    return db.get(models.Product, product_id)


def get_product_by_sku(db: Session, sku: str) -> Optional[models.Product]:
    """Get a single product by SKU (case-insensitive)."""
    stmt = select(models.Product).where(
        func.lower(models.Product.sku) == sku.lower()
    )
    return db.execute(stmt).scalars().first()


def create_product(db: Session, product: schemas.ProductCreate) -> models.Product:
    """Create a new product."""
    db_product = models.Product(**product.dict())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product


def update_product(
    db: Session, 
    product_id: int, 
    product_update: schemas.ProductUpdate
) -> Optional[models.Product]:
    """Update an existing product."""
    update_data = product_update.dict(exclude_unset=True)
    
    if not update_data:
        return get_product(db, product_id)
        
    stmt = (
        update(models.Product)
        .where(models.Product.id == product_id)
        .values(**update_data)
        .returning(models.Product)
    )
    
    result = db.execute(stmt).scalars().first()
    db.commit()
    
    if result:
        db.refresh(result)
    return result


def delete_product(db: Session, product_id: int) -> bool:
    """
    Delete a product.
    
    Returns:
        bool: True if a product was deleted, False otherwise
    """
    stmt = delete(models.Product).where(models.Product.id == product_id)
    result = db.execute(stmt)
    db.commit()
    return result.rowcount > 0


def truncate_products(db: Session) -> None:
    """
    Truncate the products table and reset the sequence.
    
    WARNING: This will delete all products!
    """
    db.execute('TRUNCATE TABLE products RESTART IDENTITY CASCADE')
    db.commit()
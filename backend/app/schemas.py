from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, HttpUrl, validator


class ProductBase(BaseModel):
    sku: str = Field(..., max_length=128, description="Unique product identifier (case-insensitive)")
    name: str = Field(..., max_length=255, description="Product name")
    description: Optional[str] = Field(
        None, 
        max_length=2000, 
        description="Detailed product description"
    )
    price: Optional[float] = Field(
        None, 
        gt=0, 
        description="Product price (must be greater than 0)"
    )
    active: bool = Field(
        default=True, 
        description="Whether the product is active and visible"
    )

    @validator('sku')
    def sku_must_not_contain_spaces(cls, v):
        if ' ' in v:
            raise ValueError('SKU must not contain spaces')
        return v.strip()


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(
        None, 
        max_length=255, 
        description="Updated product name"
    )
    description: Optional[str] = Field(
        None, 
        max_length=2000, 
        description="Updated product description"
    )
    price: Optional[float] = Field(
        None, 
        gt=0, 
        description="Updated product price (must be greater than 0)"
    )
    active: Optional[bool] = Field(
        None, 
        description="Set product active/inactive status"
    )


class ProductOut(ProductBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "sku": "PROD123",
                "name": "Example Product",
                "description": "A great product",
                "price": 99.99,
                "active": True,
                "created_at": "2023-01-01T00:00:00Z",
                "updated_at": "2023-01-01T00:00:00Z"
            }
        }


class ProductList(BaseModel):
    items: List[ProductOut]
    total: int
    skip: int
    limit: int


class WebhookIn(BaseModel):
    url: HttpUrl = Field(..., description="Webhook callback URL")
    event: str = Field(
        ..., 
        max_length=128, 
        description="Event type to subscribe to"
    )
    active: bool = Field(
        default=True, 
        description="Whether the webhook is active"
    )


class WebhookOut(WebhookIn):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True
        json_schema_extra = {
            "example": {
                "id": 1,
                "url": "https://example.com/webhook",
                "event": "product.created",
                "active": True,
                "created_at": "2023-01-01T00:00:00Z"
            }
        }


class WebhookList(BaseModel):
    items: List[WebhookOut]
    total: int
    skip: int
    limit: int
# backend/schemas.py
from uuid import UUID
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel

class ProductOut(BaseModel):
    id: UUID
    name: str
    price: Decimal
    category: str
    tags: list[str]
    description: Optional[str]
    audio_url: Optional[str]
    image_urls: list[str]
    status: str

    model_config = {"from_attributes": True}

class ProductListItem(BaseModel):
    id: UUID
    name: str
    price: Decimal
    category: str
    status: str
    image_urls: list[str]

    model_config = {"from_attributes": True}

class PublishRequest(BaseModel):
    product_id: UUID
    description: str

class GenerateRequest(BaseModel):
    product_id: UUID

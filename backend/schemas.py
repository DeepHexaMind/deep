# backend/schemas.py
from uuid import UUID
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, field_validator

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

    @field_validator("description")
    @classmethod
    def description_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description must not be empty")
        return v

class GenerateRequest(BaseModel):
    product_id: UUID

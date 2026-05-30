# backend/schemas.py
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, field_validator

class ProductOut(BaseModel):
    id: str
    name: str
    price: Decimal
    category: str
    tags: list[str]
    description: Optional[str]
    audio_url: Optional[str]
    image_urls: list[str]
    try_on_image: Optional[str]
    status: str

    model_config = {"from_attributes": True}

class ProductListItem(BaseModel):
    id: str
    name: str
    price: Decimal
    category: str
    status: str
    image_urls: list[str]

    model_config = {"from_attributes": True}

class PublishRequest(BaseModel):
    product_id: str
    description: str

    @field_validator("description")
    @classmethod
    def description_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description must not be empty")
        return v

class GenerateRequest(BaseModel):
    product_id: str


class CaptionRequest(BaseModel):
    product_id: str
    platform: str  # 'instagram' or 'facebook'
    description: str

    @field_validator("description")
    @classmethod
    def caption_description_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description must not be empty")
        return v

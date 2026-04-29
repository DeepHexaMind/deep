# backend/models.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Numeric, ARRAY, Integer, DateTime, Text, Index
from sqlalchemy.dialects.postgresql import UUID
from backend.db import Base

class Product(Base):
    __tablename__ = "products"

    id           = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name         = Column(String, nullable=False)
    price        = Column(Numeric(10, 2), nullable=False)
    category     = Column(String, nullable=False, index=True)
    tags         = Column(ARRAY(String), default=list)
    description  = Column(Text, nullable=True)
    audio_url    = Column(String, nullable=True)
    image_urls   = Column(ARRAY(String), default=list)
    embedding_id = Column(Integer, nullable=True)
    status       = Column(String, default="draft", index=True)
    created_at   = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at   = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
                          onupdate=lambda: datetime.now(timezone.utc))

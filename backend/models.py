# backend/models.py
import uuid
import json
from datetime import datetime, timezone
from sqlalchemy import Column, String, Numeric, Integer, DateTime, Text, event
from sqlalchemy.types import TypeDecorator, TEXT
from backend.db import Base


class JSONList(TypeDecorator):
    """Stores a Python list as a JSON string in MySQL TEXT column."""
    impl = TEXT
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return "[]"
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return []
        return json.loads(value)


class Product(Base):
    __tablename__ = "products"

    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name         = Column(String(255), nullable=False)
    price        = Column(Numeric(10, 2), nullable=False)
    category     = Column(String(100), nullable=False, index=True)
    tags         = Column(JSONList, default=list)
    description  = Column(Text, nullable=True)
    audio_url    = Column(String(500), nullable=True)
    image_urls   = Column(JSONList, default=list)
    embedding_id = Column(Integer, nullable=True)
    try_on_image = Column(String(500), nullable=True)
    status       = Column(String(20), default="draft", index=True)
    created_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                          onupdate=lambda: datetime.now(timezone.utc))

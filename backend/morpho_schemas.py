# backend/morpho_schemas.py
from pydantic import BaseModel
from typing import Optional


class AnalyzePhotoIn(BaseModel):
    """Base64-encoded image sent by the frontend."""
    image_b64: str                   # raw base64 or data-URL
    session_id: Optional[str] = None  # if provided, persists body_type to session store


class BodyRatios(BaseModel):
    shoulder_hip: float
    waist_hip: float
    torso_leg: float


class BodyTypeOut(BaseModel):
    body_type: str
    confidence: float
    description: str
    recommended_fits: list[str]
    ratios: Optional[BodyRatios] = None
    source: str                          # "mediapipe" | "quiz"
    estimate_disclaimer: Optional[str] = None


class MorphoRecommendIn(BaseModel):
    body_type: str
    budget: Optional[float] = None


class ProductLite(BaseModel):
    id: str
    name: str
    price: float
    category: str
    tags: list[str]
    image_urls: list[str]


class MorphoPackItemOut(BaseModel):
    slot: str
    product: ProductLite
    fit_match: str
    score: float


class MorphoPackOut(BaseModel):
    body_type: str
    recommended_fits: list[str]
    total_price: float
    items: list[MorphoPackItemOut]

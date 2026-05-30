from pydantic import BaseModel, Field


class SessionEventIn(BaseModel):
    session_id: str = Field(min_length=4)
    product_id: str
    event_type: str = Field(default="view")


class RecommendPackIn(BaseModel):
    session_id: str | None = None
    seed_product_id: str | None = None
    budget: float | None = Field(default=None, gt=0)
    template: list[str] | None = None


class ProductLite(BaseModel):
    id: str
    name: str
    price: float
    category: str
    tags: list[str]
    image_urls: list[str]


class PackItemOut(BaseModel):
    slot: str
    score: float
    reason: str
    reason_tags: list[str] = []
    product: ProductLite


class RecommendPackOut(BaseModel):
    template: list[str]
    total_price: float
    has_style_signal: bool
    body_type: str | None = None
    seed_occasion: str | None = None
    seed_occasion_labels: list[str] = []
    seed_formality: float | None = None
    missing_slots: list[str] = []
    items: list[PackItemOut]

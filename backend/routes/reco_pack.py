from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import Product
from backend.reco_pack_schemas import SessionEventIn, RecommendPackIn, RecommendPackOut
from backend.services.reco_pack_store import add_event, get_events, get_body_type
from backend.services.reco_pack_model import build_user_style_vector, recommend_pack

router = APIRouter(prefix="/api/reco-pack", tags=["reco-pack"])


@router.post("/session/event")
def track_event(payload: SessionEventIn, db: Session = Depends(get_db)):
    # Skip silently if product not found — keeps CORS clean and tolerates race conditions
    product = db.get(Product, payload.product_id)
    if not product:
        return {"ok": True, "skipped": True}
    event = add_event(payload.session_id, payload.product_id, payload.event_type)
    return {"ok": True, "event": event}


@router.post("/recommend", response_model=RecommendPackOut)
def recommend(payload: RecommendPackIn, db: Session = Depends(get_db)):
    events   = get_events(payload.session_id) if payload.session_id else []
    user_vec = build_user_style_vector(db, events)

    body_type = None
    if payload.session_id:
        body_type, _ = get_body_type(payload.session_id)

    result = recommend_pack(
        db=db,
        user_vec=user_vec,
        template=payload.template,
        seed_product_id=payload.seed_product_id,
        budget=payload.budget,
        body_type=body_type,
    )

    items = []
    for p in result["items"]:
        prod = p["product"]
        items.append({
            "slot":        p["slot"],
            "score":       p["score"],
            "reason":      p["reason"],
            "reason_tags": p.get("reason_tags", []),
            "product": {
                "id":         prod.id,
                "name":       prod.name,
                "price":      float(prod.price),
                "category":   prod.category,
                "tags":       prod.tags or [],
                "image_urls": prod.image_urls or [],
            },
        })

    return {
        "template":             result["template"],
        "total_price":          result["total_price"],
        "has_style_signal":     result["has_style_signal"],
        "body_type":            result.get("body_type"),
        "seed_occasion":        result.get("seed_occasion"),
        "seed_occasion_labels": result.get("seed_occasion_labels") or [],
        "seed_formality":       result.get("seed_formality"),
        "missing_slots":        result.get("missing_slots") or [],
        "items":                items,
    }

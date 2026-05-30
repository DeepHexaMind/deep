from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.morpho_schemas import (
    AnalyzePhotoIn,
    BodyTypeOut,
    BodyRatios,
    MorphoRecommendIn,
    MorphoPackOut,
    MorphoPackItemOut,
    ProductLite,
)
from backend.services import morpho_pose, morpho_model
from backend.services.reco_pack_store import save_body_type

router = APIRouter(prefix="/api/morpho", tags=["morpho"])

ESTIMATE_DISCLAIMER_PHOTO = (
    "Estimates are based on 2D pose landmarks and may vary with clothing, "
    "pose angle, or image quality. Use manual override if needed."
)


def _make_body_type_out(
    body_type: str,
    confidence: float,
    ratios: dict | None,
    source: str,
    disclaimer: str | None = None,
) -> BodyTypeOut:
    info = morpho_model.get_body_type_info(body_type)
    return BodyTypeOut(
        body_type=body_type,
        confidence=confidence,
        description=info["description"],
        recommended_fits=info["fits"],
        ratios=BodyRatios(**ratios) if ratios else None,
        source=source,
        estimate_disclaimer=disclaimer,
    )


@router.post("/analyze-photo", response_model=BodyTypeOut)
def analyze_photo(payload: AnalyzePhotoIn):
    try:
        import mediapipe  # noqa
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail=(
                "mediapipe is not installed. "
                "Run: pip install mediapipe>=0.10.14 then restart the server."
            ),
        )

    measurements = morpho_pose.extract_measurements(payload.image_b64)
    if measurements is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Could not detect a body pose in this image. "
                "Please use a front-facing full-body photo with a plain background, "
                "or use the Quiz mode instead."
            ),
        )

    ratios = morpho_pose.measurements_to_ratios(measurements)
    body_type, confidence = morpho_model.classify_ratios(ratios)

    if payload.session_id:
        try:
            save_body_type(payload.session_id, body_type, confidence)
        except Exception:
            pass  # non-fatal

    return _make_body_type_out(
        body_type, confidence, ratios,
        measurements.get("source", "mediapipe"),
        disclaimer=ESTIMATE_DISCLAIMER_PHOTO,
    )


@router.post("/analyze-quiz", response_model=BodyTypeOut)
def analyze_quiz(shoulder: str, waist: str, hips: str, session_id: str | None = None):
    body_type, confidence = morpho_model.classify_from_quiz(shoulder, waist, hips)

    if session_id:
        try:
            save_body_type(session_id, body_type, confidence)
        except Exception:
            pass  # non-fatal

    return _make_body_type_out(body_type, confidence, None, "quiz")


@router.post("/recommend", response_model=MorphoPackOut)
def recommend_pack(payload: MorphoRecommendIn, db: Session = Depends(get_db)):
    items_raw, total, fits = morpho_model.recommend_morpho_pack(
        db=db,
        body_type=payload.body_type,
        budget=payload.budget,
    )

    items_out = [
        MorphoPackItemOut(
            slot=item["slot"],
            fit_match=item["fit_match"],
            score=item["score"],
            product=ProductLite(
                id=str(p.id),
                name=p.name,
                price=float(p.price or 0),
                category=p.category,
                tags=list(p.tags or []),
                image_urls=list(p.image_urls or []),
            ),
        )
        for item in items_raw
        for p in [item["product"]]
    ]

    return MorphoPackOut(
        body_type=payload.body_type,
        recommended_fits=fits,
        total_price=round(total, 2),
        items=items_out,
    )

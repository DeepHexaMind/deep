# backend/routes/products.py

import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import Product
from backend.schemas import ProductOut, ProductListItem, PublishRequest, GenerateRequest, CaptionRequest
from backend.services import cagr, tts, similarity
from backend.services.cagr import _infer_category
from backend.services.damage_detection import check_image_quality
from backend.services.ad_generator import generate_advertisement_image

router = APIRouter(prefix="/api/products", tags=["products"])

STATIC_DIR = os.getenv(
    "STATIC_DIR",
    str(Path(__file__).resolve().parent.parent.parent / "static")
)


class DatasetImportRequest(BaseModel):
    slug: str
    name: str
    price: float
    category: str
    tags: str = ""


@router.post("/upload", response_model=ProductOut)
async def upload_product(
    name: str = Form(...),
    price: float = Form(...),
    category: str = Form(...),
    tags: str = Form(""),
    colors: str = Form(""),
    images: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    product_id = str(uuid.uuid4())
    product_dir = Path(STATIC_DIR) / "products" / product_id
    product_dir.mkdir(parents=True, exist_ok=True)

    # Save images temporarily
    temp_image_paths = []
    image_urls = []

    for i, img in enumerate(images):
        suffix = Path(img.filename or "image.jpg").suffix or ".jpg"
        dest = product_dir / f"image_{i}{suffix}"

        with open(dest, "wb") as f:
            shutil.copyfileobj(img.file, f)

        temp_image_paths.append(str(dest))
        image_urls.append(f"/static/products/{product_id}/image_{i}{suffix}")

    # Damage detection
    for idx, image_path in enumerate(temp_image_paths):
        is_valid, message = check_image_quality(
            image_path,
            name,
            category
        )

        if not is_valid:
            # Delete uploaded files if damage detected
            shutil.rmtree(product_dir)

            raise HTTPException(
                status_code=400,
                detail=f"Image {idx + 1}: {message}"
            )

    # Correct category if the product name strongly implies a different one
    category = _infer_category(name, category)

    # Create product
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    color_list = [c.strip().lower() for c in colors.split(",") if c.strip()]
    color_tags = [f"color:{c}" for c in color_list]
    merged_tags = list(dict.fromkeys([*tag_list, *color_tags]))

    product = Product(
        id=str(product_id),
        name=name,
        price=price,
        category=category,
        tags=merged_tags,
        image_urls=image_urls,
        try_on_image=image_urls[0] if image_urls else None,
        status="draft",
    )

    db.add(product)
    db.commit()
    db.refresh(product)

    return product


@router.post("/generate-description")
async def generate_description(req: GenerateRequest, db: Session = Depends(get_db)):
    import asyncio

    product = db.get(Product, req.product_id)

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    if not product.image_urls:
        raise HTTPException(status_code=400, detail="No images uploaded")

    url = product.image_urls[0]

    relative = (
        url[len("/static/"):]
        if url.startswith("/static/")
        else url.lstrip("/")
    )

    first_image = Path(STATIC_DIR) / relative

    # Run BLIP in a thread so the event loop is not blocked
    loop = asyncio.get_event_loop()

    description = await loop.run_in_executor(
        None,
        lambda: cagr.generate_description(
            str(first_image),
            name=product.name,
            category=product.category,
            tags=product.tags or [],
        )
    )

    return {"description": description}


@router.post("/generate-caption")
def generate_caption(req: CaptionRequest, db: Session = Depends(get_db)):
    product = db.get(Product, req.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    base_description = req.description.strip()
    product_name = (product.name or "This piece").strip()
    category = (product.category or "fashion").strip()
    price_text = f"${float(product.price):.2f}"
    tag_list = [str(t).strip() for t in (product.tags or []) if str(t).strip() and not str(t).startswith("color:")]

    def _title_case(s: str) -> str:
        return " ".join(part.capitalize() for part in s.split())

    def _hashtagify(s: str) -> str:
        raw = "".join(ch for ch in s if ch.isalnum() or ch == " ")
        compact = "".join(word.capitalize() for word in raw.split())
        return f"#{compact}" if compact else ""

    platform = (req.platform or "").lower().strip()
    if platform == "instagram":
        default_hashtags = ["#Fashion", "#OutfitInspo", "#StyleGoals", "#ShopNow", "#NewCollection"]
        generated_tags = [_hashtagify(t) for t in [category, product_name, *tag_list[:6]]]
        hashtags = [h for h in [*default_hashtags, *generated_tags] if h]
        hashtags = list(dict.fromkeys(hashtags))[:12]
        hashtag_block = " ".join(hashtags)

        short_desc = base_description[:260].strip()
        caption = f"""✨ {_title_case(product_name)} is here.

{short_desc}

Why you'll love it:
• Premium finish with all-day comfort
• Easy to style for casual and elevated looks
• Designed to stand out in every outfit

💵 Price: {price_text}
🛍️ Tap the link in bio to shop now.
📸 Save this post and tag us in your look.

{hashtag_block}"""

    elif platform == "facebook":
        benefit_tags = ", ".join(tag_list[:4]) if tag_list else "quality, comfort, modern style"
        short_desc = base_description[:500].strip()
        caption = f"""🌟 New arrival: {_title_case(product_name)} ({_title_case(category)})

{short_desc}

Why customers love it:
✅ Premium quality materials
✅ Comfortable fit for daily wear
✅ Great value at {price_text}
✅ Easy styling for multiple occasions

Style notes: {benefit_tags}

Ready to upgrade your wardrobe? Click to shop now and tell us your favorite way to style it in the comments 👇"""
    else:
        caption = base_description

    return {"caption": caption, "platform": req.platform}


@router.post("/generate-advertisement-image")
def generate_ad_image(req: GenerateRequest, db: Session = Depends(get_db)):
    product = db.get(Product, req.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if not product.image_urls:
        raise HTTPException(status_code=400, detail="No images uploaded")

    url = product.image_urls[0]
    relative = url[len("/static/"):] if url.startswith("/static/") else url.lstrip("/")
    first_image_path = Path(STATIC_DIR) / relative

    if not first_image_path.exists():
        raise HTTPException(status_code=404, detail=f"Product image not found on disk: {first_image_path}")

    title = f"{product.name} - Limited Offer"
    description = product.description or f"Discover {product.name} now."

    try:
        generate_advertisement_image(
            product_id=product.id,
            product_image_path=first_image_path,
            title=title,
            description=description,
            static_dir=STATIC_DIR,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate advertisement image: {e}")

    ad_url = f"/static/products/{product.id}/advertisement.png"
    return {"ad_image_url": ad_url, "product_id": product.id}


def _generate_audio_background(product_id: str, description: str, audio_path: str):
    """Runs after publish returns — generates TTS audio and updates the product record."""
    try:
        result = tts.generate_audio(description, audio_path)
        if result:
            audio_url = "/static/products/" + product_id + "/" + Path(result).name
            from backend.db import SessionLocal
            session = SessionLocal()
            try:
                product = session.get(Product, product_id)
                if product:
                    product.audio_url = audio_url
                    session.commit()
            finally:
                session.close()
            print(f"[publish] audio ready: {audio_url}")
    except Exception as e:
        print(f"[publish] audio generation failed (non-fatal): {e}")


@router.post("/publish", response_model=ProductOut)
async def publish_product(
    req: PublishRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    import asyncio

    product = db.get(Product, req.product_id)

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    if not product.image_urls:
        raise HTTPException(status_code=400, detail="No images to embed")

    url0 = product.image_urls[0]
    relative = (
        url0[len("/static/"):]
        if url0.startswith("/static/")
        else url0.lstrip("/")
    )
    first_image = str(Path(STATIC_DIR) / relative)

    # Embed image synchronously (fast after first model load, ~1-2s)
    loop = asyncio.get_event_loop()

    def _run_embed():
        try:
            emb = similarity.embed_image(first_image)
            return similarity.add_embedding(emb)
        except Exception as e:
            print(f"[publish] embedding failed: {e}")
            return None

    embedding_id = await loop.run_in_executor(None, _run_embed)

    product.description = req.description
    product.audio_url = None  # will be filled in by background task
    product.embedding_id = embedding_id
    product.status = "published"

    db.commit()
    db.refresh(product)

    # Schedule TTS in background — product is already published when this runs
    audio_path = str(Path(STATIC_DIR) / "products" / str(product.id) / "audio.mp3")
    background_tasks.add_task(
        _generate_audio_background, str(product.id), req.description, audio_path
    )

    return product


@router.get("", response_model=list[ProductListItem])
def list_products(
    category: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Product)

    if status != "all":
        q = q.filter(Product.status == (status or "published"))

    if category:
        q = q.filter(Product.category == category)

    return (
        q.order_by(Product.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    rows = (
        db.query(Product.category, func.count(Product.id))
        .filter(Product.status == "published")
        .group_by(Product.category)
        .all()
    )

    return [{"category": r[0], "count": r[1]} for r in rows]




@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: str, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)

    if not product or product.status != "published":
        raise HTTPException(status_code=404, detail="Product not found")

    return product


def _color_tags(product) -> set:
    return {
        t.replace("color:", "").strip().lower()
        for t in (product.tags or [])
        if str(t).startswith("color:")
    }


@router.get("/{product_id}/similar", response_model=list[ProductListItem])
def get_similar(product_id: str, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)

    if not product:
        return []

    print(f"[similar] query product: id={product.id!r} name={product.name!r} category={product.category!r}")

    query_colors = _color_tags(product)

    same_cat = (
        db.query(Product)
        .filter(
            Product.category == product.category,
            Product.status == "published",
            Product.id != product_id,
        )
        .all()
    )

    print(f"[similar] same_cat results: {[(p.name, p.category) for p in same_cat]}")

    if not same_cat:
        return []

    # Products with embeddings go through FAISS; others fall back to color/tag ranking
    with_emb = [p for p in same_cat if p.embedding_id is not None]
    without_emb = [p for p in same_cat if p.embedding_id is None]

    visual_ranked: list = []
    if product.embedding_id is not None and with_emb:
        url0 = product.image_urls[0]
        relative = (
            url0[len("/static/"):]
            if url0.startswith("/static/")
            else url0.lstrip("/")
        )
        first_image = Path(STATIC_DIR) / relative

        try:
            emb = similarity.embed_image(str(first_image))
            candidate_ids = [p.embedding_id for p in with_emb]
            top_ids = similarity.query_similar(emb, candidate_ids, top_k=12)
            id_to_product = {p.embedding_id: p for p in with_emb}
            visual_ranked = [id_to_product[eid] for eid in top_ids if eid in id_to_product]
        except Exception as e:
            print(f"[similar] visual embedding failed: {e}")
            visual_ranked = with_emb

    fallback = [p for p in without_emb if p not in visual_ranked]

    all_candidates = visual_ranked + fallback

    # Re-rank: boost products sharing colors with the query product
    def _rank_score(p):
        shared_colors = len(query_colors & _color_tags(p))
        return shared_colors

    all_candidates.sort(key=_rank_score, reverse=True)

    return all_candidates[:6]


@router.get("/dataset/manifest")
def get_dataset_manifest():
    manifest_path = Path(STATIC_DIR) / "dataset" / "manifest.json"

    if not manifest_path.exists():
        raise HTTPException(
            status_code=404,
            detail=(
                "Dataset not generated yet. "
                "Run: python scripts/generate_sample_images.py"
            )
        )

    with open(manifest_path) as f:
        return json.load(f)


@router.post("/dataset/import", response_model=ProductOut)
def import_from_dataset(
    req: DatasetImportRequest,
    db: Session = Depends(get_db)
):
    src_image = (
        Path(STATIC_DIR)
        / "dataset"
        / f"{req.slug}.jpg"
    )

    if not src_image.exists():
        raise HTTPException(
            status_code=404,
            detail=(
                f"Dataset image not found: {req.slug}.jpg. "
                "Run generate_sample_images.py first."
            )
        )

    product_id = str(uuid.uuid4())

    product_dir = (
        Path(STATIC_DIR)
        / "products"
        / product_id
    )

    product_dir.mkdir(parents=True, exist_ok=True)

    dest = product_dir / "image_0.jpg"

    shutil.copy2(src_image, dest)

    image_urls = [
        f"/static/products/{product_id}/image_0.jpg"
    ]

    tag_list = [
        t.strip()
        for t in req.tags.split(",")
        if t.strip()
    ]

    product = Product(
        id=product_id,
        name=req.name,
        price=req.price,
        category=req.category,
        tags=tag_list,
        image_urls=image_urls,
        status="draft",
    )

    db.add(product)
    db.commit()
    db.refresh(product)

    return product
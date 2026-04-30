# backend/routes/products.py
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import Product
from backend.schemas import ProductOut, ProductListItem, PublishRequest, GenerateRequest
from backend.services import cagr, tts, similarity

router = APIRouter(prefix="/api/products", tags=["products"])

STATIC_DIR = os.getenv("STATIC_DIR", "./static")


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
    images: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    product_id = str(uuid.uuid4())
    product_dir = Path(STATIC_DIR) / "products" / product_id
    product_dir.mkdir(parents=True, exist_ok=True)

    image_urls = []
    for i, img in enumerate(images):
        suffix = Path(img.filename or "image.jpg").suffix or ".jpg"
        dest = product_dir / f"image_{i}{suffix}"
        with open(dest, "wb") as f:
            shutil.copyfileobj(img.file, f)
        image_urls.append(f"/static/products/{product_id}/image_{i}{suffix}")

    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    product = Product(
        id=str(product_id),
        name=name,
        price=price,
        category=category,
        tags=tag_list,
        image_urls=image_urls,
        status="draft",
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.post("/generate-description")
def generate_description(req: GenerateRequest, db: Session = Depends(get_db)):
    product = db.get(Product, req.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if not product.image_urls:
        raise HTTPException(status_code=400, detail="No images uploaded")
    # image_urls are like "/static/products/{id}/image_0.jpg"
    url = product.image_urls[0]
    relative = url[len("/static/"):] if url.startswith("/static/") else url.lstrip("/")
    first_image = Path(STATIC_DIR) / relative
    description = cagr.generate_description(
        str(first_image),
        name=product.name,
        category=product.category,
        tags=product.tags or [],
    )
    return {"description": description}


@router.post("/publish", response_model=ProductOut)
def publish_product(req: PublishRequest, db: Session = Depends(get_db)):
    product = db.get(Product, req.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if not product.image_urls:
        raise HTTPException(status_code=400, detail="No images to embed")

    # TTS — failure is non-fatal
    audio_url = None
    audio_path = str(Path(STATIC_DIR) / "products" / str(product.id) / "audio.mp3")
    try:
        actual_path = tts.generate_audio(req.description, audio_path)
        audio_url = "/static/products/" + str(product.id) + "/" + Path(actual_path).name
    except Exception:
        pass

    # Image embedding
    url0 = product.image_urls[0]
    relative = url0[len("/static/"):] if url0.startswith("/static/") else url0.lstrip("/")
    first_image = Path(STATIC_DIR) / relative
    emb = similarity.embed_image(str(first_image))
    embedding_id = similarity.add_embedding(emb)

    product.description = req.description
    product.audio_url = audio_url
    product.embedding_id = embedding_id
    product.status = "published"
    db.commit()
    db.refresh(product)
    return product


@router.get("", response_model=list[ProductListItem])
def list_products(
    category: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    # status param: "published" (default for frontend), "all" (admin), "draft"
    q = db.query(Product)
    if status != "all":
        q = q.filter(Product.status == (status or "published"))
    if category:
        q = q.filter(Product.category == category)
    return q.order_by(Product.created_at.desc()).offset((page - 1) * limit).limit(limit).all()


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


@router.get("/{product_id}/similar", response_model=list[ProductListItem])
def get_similar(product_id: str, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.embedding_id is None:
        return []
    same_cat = (
        db.query(Product)
        .filter(
            Product.category == product.category,
            Product.status == "published",
            Product.id != product_id,
        )
        .all()
    )
    candidate_ids = [p.embedding_id for p in same_cat if p.embedding_id is not None]
    if not candidate_ids:
        return []
    url0 = product.image_urls[0]
    relative = url0[len("/static/"):] if url0.startswith("/static/") else url0.lstrip("/")
    first_image = Path(STATIC_DIR) / relative
    emb = similarity.embed_image(str(first_image))
    top_ids = similarity.query_similar(emb, candidate_ids, top_k=6)
    id_to_product = {p.embedding_id: p for p in same_cat}
    return [id_to_product[eid] for eid in top_ids if eid in id_to_product]


@router.get("/dataset/manifest")
def get_dataset_manifest():
    manifest_path = Path(STATIC_DIR) / "dataset" / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Dataset not generated yet. Run: python scripts/generate_sample_images.py"
        )
    with open(manifest_path) as f:
        return json.load(f)


@router.post("/dataset/import", response_model=ProductOut)
def import_from_dataset(req: DatasetImportRequest, db: Session = Depends(get_db)):
    src_image = Path(STATIC_DIR) / "dataset" / f"{req.slug}.jpg"
    if not src_image.exists():
        raise HTTPException(status_code=404, detail=f"Dataset image not found: {req.slug}.jpg. Run generate_sample_images.py first.")

    product_id = str(uuid.uuid4())
    product_dir = Path(STATIC_DIR) / "products" / product_id
    product_dir.mkdir(parents=True, exist_ok=True)

    dest = product_dir / "image_0.jpg"
    shutil.copy2(src_image, dest)
    image_urls = [f"/static/products/{product_id}/image_0.jpg"]

    tag_list = [t.strip() for t in req.tags.split(",") if t.strip()]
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

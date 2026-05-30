0# FashionAI Platform — Design Spec
**Date:** 2026-04-29

## Overview

A fashion e-commerce platform where an admin uploads products that are displayed on a consumer frontend. Before publishing, the system auto-generates an AI product description using the CAGR v3 model (from `notebookde170d3cbb3.ipynb`), converts it to audio via Coqui TTS, and indexes the product image for similarity search. The frontend shows a 360° image carousel (DeepFashion multi-view), plays the audio description, and recommends similar products.

---

## Repository Structure

```
deep/
├── admin/                          # CoreUI React admin (cloned from GitHub)
├── frontend/                       # fashion-cube React frontend (cloned from GitHub)
├── backend/                        # FastAPI backend (new)
│   ├── main.py
│   ├── routes/
│   │   └── products.py             # upload, generate, publish, list, similar
│   ├── services/
│   │   ├── cagr.py                 # CAGR v3 inference wrapper (ecommerce goal)
│   │   ├── tts.py                  # Coqui TTS → mp3
│   │   └── similarity.py           # ViT embedding + FAISS index
│   ├── models/
│   │   └── cagr_checkpoint/        # fine-tuned weights + vocab.pkl
│   ├── db.py                       # SQLAlchemy + PostgreSQL
│   └── schemas.py                  # Pydantic models
├── fine_tuning/
│   ├── deepfashion_prepare.py      # format DeepFashion captions for CAGR
│   └── train_cagr_fashion.py       # LoRA/full fine-tune on DeepFashion
├── static/
│   └── products/{id}/              # uploaded images + audio.mp3 per product
└── docker-compose.yml
```

---

## Data Flow

### Admin Upload Pipeline

1. Admin fills form: name, price, category, tags[], uploads 1–N images (multi-view)
2. `POST /api/products/upload` → saves images to `static/products/{id}/`, inserts DB row with `status=draft`
3. `POST /api/products/generate-description` → CAGR service runs inference with `ecommerce` goal on the first (front-view) image → returns description text
4. Admin reviews and edits description in the UI → clicks **Publish**
5. `POST /api/products/publish` →
   - Coqui TTS converts final description to `static/products/{id}/audio.mp3`
   - ViT encoder (frozen, same as CAGR backbone) embeds the front image → stored in FAISS flat index
   - DB row updated: `description`, `audio_url`, `embedding_id`, `status=published`

### Frontend Display Pipeline

1. `GET /api/products/{id}` → returns full product: name, price, category, tags, description, `audio_url`, `image_urls[]`
2. Frontend renders:
   - **360° carousel**: cycles through `image_urls[]` (front, back, side views from DeepFashion)
   - **Audio player**: plays `audio_url` — reads description aloud
   - **Description text**: displayed below carousel
3. `GET /api/products/{id}/similar` → FAISS query on same-category products → returns top-6 by image embedding cosine similarity
4. Frontend renders **Similar Products** grid below the main product

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/products/upload` | Multipart: images[], name, price, category, tags |
| POST | `/api/products/generate-description` | Body: `{product_id}` → runs CAGR, returns description |
| POST | `/api/products/publish` | Body: `{product_id, description}` → TTS + FAISS + publish |
| GET | `/api/products` | Query: `?category=&page=&limit=` → paginated list |
| GET | `/api/products/{id}` | Full product detail |
| GET | `/api/products/{id}/similar` | Top-6 similar products (same category, nearest embedding) |
| GET | `/api/categories` | List all categories with product counts |

---

## Database Schema (PostgreSQL)

```sql
CREATE TABLE products (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT NOT NULL,
    price       NUMERIC(10,2) NOT NULL,
    category    TEXT NOT NULL,
    tags        TEXT[],
    description TEXT,
    audio_url   TEXT,
    image_urls  TEXT[],
    embedding_id INTEGER,           -- FAISS index row id
    status      TEXT DEFAULT 'draft' CHECK (status IN ('draft','published')),
    created_at  TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ON products(category);
CREATE INDEX ON products(status);
```

---

## AI Components

### CAGR Description Generator (`backend/services/cagr.py`)

- Loads fine-tuned CAGR v3 checkpoint (`models/cagr_checkpoint/cagr_best.pth` + `vocab.pkl`)
- Uses `goal_idx = GOALS.index('ecommerce')` for all inference calls
- Input: PIL image → Output: description string
- Model loaded once at startup (singleton), runs on CPU (or GPU if available)

### Fine-Tuning on DeepFashion (`fine_tuning/`)

- `deepfashion_prepare.py`: loads DeepFashion annotations → formats as `{image, caption}` pairs matching Flickr8k CSV structure used in the notebook
- `train_cagr_fashion.py`: same training loop as the notebook (`CAGRModel` with frozen ViT-B/16 backbone, dual attention, MoE decoder), 8 epochs on DeepFashion captions, saves checkpoint to `backend/models/cagr_checkpoint/`

### TTS (`backend/services/tts.py`)

- Coqui TTS model: `tts_models/en/ljspeech/tacotron2-DDC`
- Input: description text → Output: `static/products/{id}/audio.mp3`
- Model loaded once at startup

### Similarity Search (`backend/services/similarity.py`)

- ViT-B/16 encoder (same frozen backbone from CAGR, reused)
- FAISS `IndexFlatIP` (inner product = cosine on normalized vectors)
- Index persisted to `static/faiss.index` and reloaded on startup
- On publish: add embedding, save index
- On query: filter candidate IDs by category from DB, then query FAISS for top-6

---

## Frontend Changes

### fashion-cube Frontend

- **Product Detail page** (`/product/:id`):
  - 360° image carousel: array of `image_urls[]`, arrow navigation, auto-rotate option
  - Audio player: HTML5 `<audio>` element with play/pause, uses `audio_url`
  - Description text block
  - Similar products grid (6 cards, same layout as existing product cards)
- **Category page** (`/category/:name`): filtered product grid, uses `GET /api/products?category=`
- **Home page**: show categories as nav tiles (fetched from `GET /api/categories`)

### CoreUI Admin

- **Products list page**: table of all products with status badge (draft/published)
- **Upload page** (`/admin/products/new`):
  1. Form: name, price, category dropdown, tags input
  2. Multi-image dropzone (drag & drop, preview thumbnails)
  3. "Generate Description" button → calls API → populates editable textarea
  4. "Publish" button → calls publish API → redirects to product list

---

## Error Handling

- CAGR inference failure: return `500` with message, admin can retry or type description manually
- TTS failure: product publishes without audio, `audio_url` is null, frontend hides audio player
- FAISS index empty: `similar` endpoint returns `[]`, frontend hides similar section

---

## Tech Stack

| Layer | Choice |
|-------|--------|
| Admin UI | CoreUI React (cloned) |
| Frontend UI | fashion-cube React (cloned) |
| Backend | FastAPI (Python) |
| Database | PostgreSQL + SQLAlchemy |
| Description AI | CAGR v3 fine-tuned on DeepFashion |
| TTS | Coqui TTS (tacotron2-DDC) |
| Similarity | ViT-B/16 + FAISS |
| File storage | Local filesystem (`static/`) |

---

## Out of Scope

- User authentication (admin or customer)
- Payment / checkout
- Real-time notifications
- Mobile app

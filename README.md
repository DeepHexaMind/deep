# Overfitted: AI-powered fashion e-commerce platform

> Deep learning and computer vision behind a fashion shop: automatic product descriptions, visual "similar items" search, body-type based recommendations, damage detection and audio descriptions, served by one FastAPI backend.

**Team project** by the HexaMind team (ESPRIT, Data Science specialisation, 2025–2026).
Repository maintained by [@lobna06](https://github.com/lobna06).

![Storefront](frontend/screen/screen1.png)

---

## The problem

A small fashion seller who uploads a new product has to write a description, photograph it from several angles, tag it, and hope customers find related items. Overfitted automates that work: the seller uploads a photo, the platform generates the description, checks the image, indexes it for visual search and recommends it to the right shoppers.

## Features

| Feature | How it works | Code |
|---|---|---|
| **Product description from the image** | BLIP image captioning, wrapped in product-aware templates (name, category, tags); template fallback if the model is unavailable | `backend/services/cagr.py` |
| **Custom captioning model (CAGR v3)** | Encoder–attention–decoder: ViT-B/16 encoder (timm) + Transformer decoder, trained on Flickr8k | `backend/services/cagr_model.py`, `notebooks/05_cagr_model.ipynb`, `notebooks/05b_cagr_training_kaggle.ipynb` |
| **Visual similarity search** | ViT image embeddings indexed with FAISS (`IndexFlatIP`), top-6 similar products | `backend/services/similarity.py` |
| **Body-type recommendation** | MediaPipe pose landmarks (33 keypoints) → body measurements → RBF network over 5 body types → fit recommendations | `backend/services/morpho_*.py` |
| **RecoPack outfit recommendations** | Multi-criteria scoring: user style vector from browsing events, product compatibility graph, occasion and colour palette signals (k-means dominant colours) | `backend/services/reco_pack_*.py`, `compat_graph.py` |
| **Damage detection** | Image checks on uploaded products (OpenCV); ResNet-18 approach explored in a notebook | `backend/services/damage_detection.py`, `notebooks/03_resnet18_damage_detection.ipynb` |
| **Audio description** | Text-to-speech with Coqui TTS (Tacotron2-DDC), pyttsx3 fallback | `backend/services/tts.py` |
| **Colour variants and ad images** | LAB colour-space recolouring of garments; social-media ad image generation | `color_variant.py`, `ad_generator.py` |

## Architecture

```mermaid
flowchart LR
    subgraph Clients
        S[Storefront<br/>React]
        A[Admin dashboard<br/>React + CoreUI]
    end
    subgraph API[FastAPI backend]
        P[/api/products/]
        M[/api/morpho/]
        R[/api/reco-pack/]
    end
    subgraph Models[AI services]
        C[Captioning<br/>BLIP / CAGR ViT+Transformer]
        V[ViT embeddings<br/>+ FAISS index]
        B[MediaPipe pose<br/>+ RBF network]
        K[RecoPack scoring<br/>+ compatibility graph]
        T[TTS]
        D[Damage detection]
    end
    DB[(MySQL / SQLite)]
    FS[(static/ images, audio, index)]

    S --> P & M & R
    A --> P
    P --> C & V & T & D
    M --> B
    R --> K
    P --> DB
    P --> FS
```

## Results

- **Captioning (CAGR v3, Flickr8k):** BLEU-4 of 0.23, see [`docs/CAGR_v3_report.html`](docs/CAGR_v3_report.html) for the full evaluation.
- **Visual search:** top-6 nearest products by cosine similarity on ViT embeddings.

## My contributions

<!-- Lobna: please check this list and adjust it to what you did yourself vs. the team. -->

- Implemented the encoder–attention–decoder captioning model (ViT-B/16 encoder + Transformer decoder).
- Designed and integrated AI features of the platform: image captioning, ViT + FAISS visual search, anomaly / damage detection.
- Built the FastAPI backend (product upload, description generation, publication, similarity endpoints) and its Docker setup.

## Tech stack

`Python` `PyTorch` `timm` `Transformers (BLIP)` `FAISS` `MediaPipe` `OpenCV` `Coqui TTS` `FastAPI` `SQLAlchemy` `MySQL` `React` `Docker`

## Run it locally

```bash
# 1. Backend
cp .env.example .env          # set DATABASE_URL, STATIC_DIR, model paths
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
# API docs: http://localhost:8000/docs

# or with Docker
docker compose up --build

# 2. Storefront
cd frontend && npm install && npm start

# 3. Admin dashboard
cd admin && npm install && npm run dev
```

Example: find products similar to product `<id>`:

```bash
curl http://localhost:8000/api/products/<id>/similar
```

## Repository layout

```
backend/     FastAPI app: routes/, services/ (AI models), schemas, DB layer
frontend/    Storefront (React), based on the open-source "fashion-cube" template
admin/       Admin dashboard, based on the open-source CoreUI React admin template
notebooks/   Experiments: captioning, BLIP, ResNet-18, RecoPack, TTS, ViT + FAISS, RBF
scripts/     Dataset download and seeding scripts
docs/        Architecture notes
```

## Credits

- Storefront UI based on **fashion-cube** and admin UI based on **CoreUI Free React Admin Template** (MIT); the AI services and backend are the team's work.
- Pretrained models: BLIP (Salesforce), ViT (timm), Coqui TTS, MediaPipe BlazePose.
- Datasets: Flickr8k (captioning).

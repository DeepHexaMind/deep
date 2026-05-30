# backend/services/morpho_api.py
"""
Standalone FastAPI app for the morphology recommendation service.
Run on port 8002:

  cd "C:\\Users\\Nesrine\\Downloads\\deep (1)\\deep\\.worktrees\\feature-fashionai"
  uvicorn backend.services.morpho_api:app --port 8002 --reload

Swagger docs: http://127.0.0.1:8002/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes.morpho import router as morpho_router

app = FastAPI(
    title="Fashion Morpho API",
    description="Body-type analysis (MediaPipe + MLP) and morphology-based outfit recommendation.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(morpho_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "morpho"}

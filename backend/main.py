# backend/main.py
import threading
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from backend.routes.products import router as products_router
from backend.routes.morpho import router as morpho_router
from backend.routes.reco_pack import router as reco_pack_router
from backend.db import engine
from backend.models import Base

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Overfitted API")


@app.on_event("startup")
def preload_models():
    """Preload BLIP and TTS in background so first use is instant."""
    def _load_blip():
        try:
            from backend.services.cagr import _load_blip
            _load_blip()
        except Exception as e:
            print(f"[startup] BLIP preload failed: {e}")

    def _load_tts():
        try:
            from backend.services.tts import _load
            _load()
        except Exception as e:
            print(f"[startup] TTS preload failed: {e}")

    threading.Thread(target=_load_blip, daemon=True).start()
    threading.Thread(target=_load_tts, daemon=True).start()

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://localhost:3002",
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:5175",
    "http://localhost:4173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from fastapi.responses import JSONResponse

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
        headers={"Access-Control-Allow-Origin": "*"},
    )

class StaticCORSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static"):
            response.headers["Access-Control-Allow-Origin"] = "*"
        return response

app.add_middleware(StaticCORSMiddleware)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.include_router(products_router)
app.include_router(morpho_router)
app.include_router(reco_pack_router)


@app.get("/health")
def health():
    return {"status": "ok"}

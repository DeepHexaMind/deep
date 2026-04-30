# backend/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from backend.routes.products import router as products_router
from backend.db import engine
from backend.models import Base

Base.metadata.create_all(bind=engine)

app = FastAPI(title="FashionAI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:4173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

Path("./static").mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory="./static"), name="static")
app.include_router(products_router)


@app.get("/health")
def health():
    return {"status": "ok"}

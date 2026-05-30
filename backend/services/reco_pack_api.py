from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes.reco_pack import router as reco_pack_router


app = FastAPI(title="Overfitted Reco Pack API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reco_pack_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "reco-pack"}

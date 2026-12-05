from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.routes import agent, dashboard, products, sales, shop, udhaar, voice

app = FastAPI(title="Kirana OS API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.0.0"}


for router in (
    shop.router,
    products.router,
    sales.router,
    udhaar.router,
    dashboard.router,
    agent.router,
    voice.router,
):
    app.include_router(router)

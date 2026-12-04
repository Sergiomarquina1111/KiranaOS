from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.routes import agent, dashboard, products, sales, udhaar

app = FastAPI(title="Kirana OS API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


for router in (products.router, sales.router, udhaar.router, dashboard.router, agent.router):
    app.include_router(router)

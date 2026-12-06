import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.routes import agent, dashboard, products, sales, udhaar
from app.services.llm import ModelNotReady, get_llm

log = logging.getLogger("kirana_os")

app = FastAPI(title="Kirana OS API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def load_voice_model():
    """Load the AI model when the server starts, so the first voice command is not slow."""
    try:
        get_llm()
        log.info("Voice model loaded.")
    except ModelNotReady as e:
        log.warning("Voice assistant is off: %s", e)
    except Exception as e:  # never stop the rest of the backend
        log.warning("Voice assistant is off: unexpected error: %s", e)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "auth_mode": config.AUTH_MODE,
        "llm_mode": config.LLM_MODE,
        "storage_backend": config.STORAGE_BACKEND,
        "demo_mode": config.AUTH_MODE == "dev",
    }


for router in (
    shop.router,
    products.router,
    inventory.router,
    forecast.router,
    score.router,
    sales.router,
    udhaar.router,
    dashboard.router,
    agent.router,
    voice.router,
):
    app.include_router(router)

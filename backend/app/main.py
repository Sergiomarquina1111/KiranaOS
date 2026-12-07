import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.core.llm import OllamaProvider
from app.routes import agent, dashboard, forecast, inventory, products, sales, score, shop, udhaar, voice

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if config.AUTH_MODE == "dev":
        logger.warning(
            "SECURITY WARNING: AUTH_MODE=dev is active (DEMO-ONLY fixed shop uid=%s). Never use in production.",
            config.DEMO_SHOP_UID,
        )
    if config.LLM_MODE == "live":
        try:
            ms = OllamaProvider().warm_up(timeout=15.0)
            logger.info("Warmed Ollama model %s in %.1f ms", config.OLLAMA_MODEL, ms)
        except Exception as exc:
            logger.warning("Ollama warm-up skipped (%s): %s", config.OLLAMA_MODEL, exc)
    yield


app = FastAPI(title="Kirana OS API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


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

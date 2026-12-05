import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH", "serviceAccountKey.json")
AUTH_MODE = os.getenv("AUTH_MODE", "firebase").lower()  # firebase | dev (dev is demo-only)
AUTH_ENABLED = os.getenv("AUTH_ENABLED", "true").lower() == "true"
DEMO_SHOP_UID = os.getenv("DEMO_SHOP_UID", "demo-shop").strip() or "demo-shop"
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "auto").lower()
LOCAL_STORE_PATH = os.getenv("LOCAL_STORE_PATH", "").strip()
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

DEFAULT_UPI_VPA = os.getenv("DEFAULT_UPI_VPA", "kiranaos@upi")
DEFAULT_CREDIT_LIMIT = float(os.getenv("DEFAULT_CREDIT_LIMIT", "5000"))

LLM_MODE = os.getenv("LLM_MODE", "off").lower()  # live | replay | off
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "10m")
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "1024"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "128"))
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
LLM_CACHE_PATH = os.getenv(
    "LLM_CACHE_PATH", str(BASE_DIR / "evals" / "cache" / "llm_replay.json")
)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_TIER3_ENABLED = os.getenv("GEMINI_TIER3_ENABLED", "false").lower() == "true"
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "").strip().rstrip("/")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
VOICE_CONFIDENCE_THRESHOLD = float(os.getenv("VOICE_CONFIDENCE_THRESHOLD", "0.60"))
AGENT_CONFIDENCE_THRESHOLD = float(os.getenv("AGENT_CONFIDENCE_THRESHOLD", "0.75"))
AGENT_CONFIRM_SECRET = os.getenv("AGENT_CONFIRM_SECRET", "kirana-dev-confirm-secret")

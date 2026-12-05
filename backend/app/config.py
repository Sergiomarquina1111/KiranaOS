import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH", "serviceAccountKey.json")
AUTH_ENABLED = os.getenv("AUTH_ENABLED", "true").lower() == "true"
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "auto").lower()
LOCAL_STORE_PATH = os.getenv("LOCAL_STORE_PATH", "").strip()
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

DEFAULT_UPI_VPA = os.getenv("DEFAULT_UPI_VPA", "kiranaos@upi")
DEFAULT_CREDIT_LIMIT = float(os.getenv("DEFAULT_CREDIT_LIMIT", "5000"))

LLM_MODE = os.getenv("LLM_MODE", "off").lower()
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "12"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
AGENT_CONFIRM_SECRET = os.getenv("AGENT_CONFIRM_SECRET", "kirana-dev-confirm-secret")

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

# Local AI model (llama.cpp). The file is downloaded by build.bat from MODEL_URL.
MODEL_PATH = os.getenv("MODEL_PATH", "models/qwen2.5-3b-instruct-q4_0.gguf")
MODEL_URL = os.getenv(
    "MODEL_URL",
    "https://huggingface.co/bartowski/Qwen2.5-3B-Instruct-GGUF/resolve/main/Qwen2.5-3B-Instruct-Q4_0.gguf",
)
# -1 = offload every layer to the GPU through OpenCL (if the build supports it). 0 = CPU only.
N_GPU_LAYERS = int(os.getenv("N_GPU_LAYERS", "-1"))
N_CTX = int(os.getenv("N_CTX", "4096"))

# UPI payee for the demo QR code. Put your UPI ID here, for example shop@okhdfcbank.
UPI_VPA = os.getenv("UPI_VPA", "")
UPI_PAYEE_NAME = os.getenv("UPI_PAYEE_NAME", "Kirana OS Store")

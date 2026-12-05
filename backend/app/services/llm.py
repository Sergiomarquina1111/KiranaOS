"""
Local language model (llama.cpp via llama-cpp-python).

The model is loaded once, the first time it is needed, and then reused.
If the model file or the llama-cpp-python package is missing, the app raises
ModelNotReady with a plain message instead of crashing.
"""
import json
import threading
from pathlib import Path

from app.config import BASE_DIR, MODEL_PATH, N_CTX, N_GPU_LAYERS


class ModelNotReady(Exception):
    pass


_llm = None
_lock = threading.Lock()


def model_file() -> Path:
    p = Path(MODEL_PATH)
    return p if p.is_absolute() else BASE_DIR / p


def get_llm():
    global _llm
    with _lock:
        if _llm is None:
            path = model_file()
            if not path.exists():
                raise ModelNotReady(
                    f"The AI model file is missing ({path.name}). Run build.bat again to download it."
                )
            try:
                from llama_cpp import Llama
                _llm = Llama(
                    model_path=str(path),
                    n_ctx=N_CTX,
                    n_gpu_layers=N_GPU_LAYERS,
                    verbose=False,
                )
            except Exception as e:  # missing package, DLL error, or a bad model file
                raise ModelNotReady(
                    f"The AI engine could not start ({e.__class__.__name__}). "
                    "Run build.bat again, or see OPENCL_NOTES.txt."
                )
    return _llm


def chat_json(system: str, user: str, schema: dict) -> dict:
    """Ask the model for an answer that matches the JSON schema."""
    llm = get_llm()
    out = llm.create_chat_completion(
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object", "schema": schema},
        temperature=0.0,
        max_tokens=400,
    )
    try:
        return json.loads(out["choices"][0]["message"]["content"])
    except (KeyError, IndexError, json.JSONDecodeError):
        return {"intent": "none", "reply": "Sorry, I did not understand. Please say it again."}

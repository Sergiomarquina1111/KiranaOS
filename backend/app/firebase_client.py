import os

import firebase_admin
from firebase_admin import credentials, firestore

from app.config import BASE_DIR, FIREBASE_CREDENTIALS_PATH

_initialized = False


def init_firebase():
    """Connect to Firebase once. Safe to call many times."""
    global _initialized
    if _initialized:
        return
    path = FIREBASE_CREDENTIALS_PATH
    if not os.path.isabs(path):
        path = str(BASE_DIR / path)
    if not os.path.exists(path):
        raise RuntimeError(
            f"Firebase key not found at {path}. Put serviceAccountKey.json in the backend folder "
            "and set FIREBASE_CREDENTIALS_PATH in backend/.env."
        )
    firebase_admin.initialize_app(credentials.Certificate(path))
    _initialized = True


def get_db():
    init_firebase()
    return firestore.client()

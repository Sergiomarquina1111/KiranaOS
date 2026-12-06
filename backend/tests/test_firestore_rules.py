import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
ROUTES_DIR = ROOT / "backend" / "app" / "routes"


def test_firestore_rules_enforce_shop_tenancy_and_immutability():
    rules_path = ROOT / "firestore.rules"
    assert rules_path.exists()
    rules = rules_path.read_text(encoding="utf-8")

    # Shop-scoped tenant check
    assert "match /shops/{shopId}" in rules
    assert "request.auth != null && request.auth.uid == shopId" in rules

    # Immutable financial ledgers
    assert "match /sales/{saleId}" in rules
    assert "match /entries/{entryId}" in rules
    assert "allow update, delete: if false;" in rules

    # Default deny catch-all
    assert "match /{document=**}" in rules
    assert "allow read, write: if false;" in rules

    # No legacy top-level collections allowed directly under /databases/{database}/documents
    assert not re.search(r"(?m)^\s{4}match /(products|sales|udhaar)/", rules)


def test_firebase_json_wires_rules_and_indexes():
    fb_cfg = json.loads((ROOT / "firebase.json").read_text(encoding="utf-8"))
    assert fb_cfg["firestore"]["rules"] == "firestore.rules"
    assert fb_cfg["firestore"]["indexes"] == "firestore.indexes.json"
    indexes = json.loads((ROOT / "firestore.indexes.json").read_text(encoding="utf-8"))
    assert len(indexes["indexes"]) >= 2


def test_no_top_level_firestore_collections_anywhere_in_backend():
    backend_dir = ROOT / "backend"
    for py_file in backend_dir.rglob("*.py"):
        if ".venv" in py_file.parts:
            continue
        text = py_file.read_text(encoding="utf-8")
        assert not re.search(r'\.collection\(["\'](products|sales|udhaar)["\']\)', text), (
            f"Top-level collection call found in {py_file}"
        )
    for py_file in ROUTES_DIR.glob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "get_db()" not in text, f"Direct get_db() call left in {py_file.name}"

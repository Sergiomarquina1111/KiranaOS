"""
Downloads the local AI model (GGUF file) named in backend/.env (MODEL_URL).
Runs from build.bat. Skips the download if the file is already there.
"""
import os
import pathlib
import sys
import urllib.request

from dotenv import load_dotenv

BASE = pathlib.Path(__file__).resolve().parents[1]
load_dotenv(BASE / ".env")

url = os.getenv("MODEL_URL", "")
rel = os.getenv("MODEL_PATH", "models/qwen2.5-3b-instruct-q4_0.gguf")
dest = pathlib.Path(rel) if pathlib.Path(rel).is_absolute() else BASE / rel

if dest.exists() and dest.stat().st_size > 100_000_000:
    print(f"AI model already present: {dest.name}")
    sys.exit(0)

if not url:
    print("MODEL_URL is empty in backend\\.env, so the AI model cannot be downloaded.")
    sys.exit(1)

dest.parent.mkdir(parents=True, exist_ok=True)
tmp = dest.with_name(dest.name + ".part")
print(f"Downloading the AI model ({dest.name}). This is about 2 GB, so it can take a while...")

try:
    with urllib.request.urlopen(url) as resp, open(tmp, "wb") as out:
        total = int(resp.headers.get("Content-Length", 0))
        done, next_mark = 0, 5
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if total and done * 100 / total >= next_mark:
                print(f"  {next_mark}% downloaded")
                next_mark += 5
    tmp.replace(dest)
    print("AI model downloaded.")
except Exception as e:
    if tmp.exists():
        tmp.unlink()
    print(f"Model download failed: {e}")
    print("Check your internet connection and run build.bat again.")
    sys.exit(1)

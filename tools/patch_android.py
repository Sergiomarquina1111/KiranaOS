"""
Adds the permissions the app needs to android/app/src/main/AndroidManifest.xml.
Safe to run many times: it only adds what is missing.
  - INTERNET: talk to the backend
  - RECORD_AUDIO: voice commands
  - CAMERA: barcode scanning
  - <queries>: lets Android 11+ find the speech recognizer
"""
import pathlib
import sys

manifest = pathlib.Path("android/app/src/main/AndroidManifest.xml")
if not manifest.exists():
    print("AndroidManifest.xml not found. Run build.bat again after the Android folder is created.")
    sys.exit(1)

text = manifest.read_text(encoding="utf-8")
changed = False

perms = ["android.permission.INTERNET", "android.permission.RECORD_AUDIO", "android.permission.CAMERA"]
missing = [f'    <uses-permission android:name="{p}" />' for p in perms if p not in text]
if missing:
    text = text.replace("<application", "\n".join(missing) + "\n    <application", 1)
    changed = True

if "android.speech.RecognitionService" not in text:
    queries = (
        "    <queries>\n"
        "        <intent>\n"
        '            <action android:name="android.speech.RecognitionService" />\n'
        "        </intent>\n"
        "    </queries>\n"
    )
    text = text.replace("<application", queries + "    <application", 1)
    changed = True

if changed:
    manifest.write_text(text, encoding="utf-8")
    print("Android permissions added.")
else:
    print("Android permissions already set.")

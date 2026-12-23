"""Run with the isolated Label Studio interpreter. Credentials stay in ignored data/."""
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "data"
ACCOUNT = "reviewer@invoice.local"
URL = "http://127.0.0.1:8091"
PASSWORD = LOCAL / "review-password.txt"

if __name__ == "__main__":
    images = LOCAL / "review-images"
    if not images.is_dir():
        raise SystemExit("Build page images first")
    if not PASSWORD.exists():
        with PASSWORD.open("x", encoding="ascii") as f:
            f.write(secrets.token_urlsafe(24))
    env = dict(os.environ)
    for key, value in dict(BASE_DATA_DIR=LOCAL / "ls-state", USERNAME=ACCOUNT,
                           PASSWORD=PASSWORD.read_text().strip(), COLLECT_ANALYTICS="false",
                           DISABLE_SIGNUP_WITHOUT_LINK="true", LOCAL_FILES_SERVING_ENABLED="true",
                           LOCAL_FILES_DOCUMENT_ROOT=images).items():
        env["LABEL_STUDIO_"+key] = str(value)
    exe = Path(sys.executable).with_name("label-studio.exe" if os.name == "nt" else "label-studio")
    subprocess.run([str(exe), "start", "--no-browser", "--internal-host", "127.0.0.1",
                    "--port", "8091", "--username", ACCOUNT], env=env, check=True)

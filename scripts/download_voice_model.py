"""One-time download of the emotional Hindi voice model (Indic Parler-TTS, Apache 2.0, about 3.6 GB) and the
small tokenizer it uses for the speaker description (google/flan-t5-large, tokenizer files only) into models/hf.
Run by: install_once.bat voices (inside .venv-voice)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parent.parent / "models" / "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

from huggingface_hub import snapshot_download  # noqa: E402

model = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DTC_PARLER_MODEL", "naklitechie/indic-parler-tts")
print(f"Downloading the emotional voice model {model} (one time, about 3.6 GB)...", flush=True)
print("Saved to", snapshot_download(model), flush=True)
print("Downloading the description tokenizer (small)...", flush=True)
snapshot_download("google/flan-t5-large", allow_patterns=["*.json", "spiece.model"])
print("Done.", flush=True)

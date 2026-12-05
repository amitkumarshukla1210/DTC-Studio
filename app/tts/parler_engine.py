"""Emotional Hindi voices: Indic Parler-TTS (AI4Bharat, Apache 2.0), offline, in its own environment .venv-voice.

The "voice" is a description of the speaker and the feeling, e.g. "Divya speaks angrily, fast and dramatic" — so one
character can sound happy in one line and furious in the next. Named Hindi speakers: Divya, Rani (female), Rohit,
Aman, Karan (male). Install: install_once.bat voices (about 4 GB)."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from ..config import ROOT

NAME = "parler"
LABEL = "Indic Parler (emotional Hindi)"
LICENCE = "Apache-2.0"
NATIVE_SPEED = False
MODEL = os.environ.get("DTC_PARLER_MODEL", "naklitechie/indic-parler-tts")
WORKER = Path(__file__).with_name("parler_worker.py")
VOICES = [
    ("Divya speaks in a clear, expressive female voice.", "Divya — female, expressive", "hi", "female"),
    ("Rani speaks in a young, energetic female voice.", "Rani — female, young", "hi", "female"),
    ("Rohit speaks in a deep, warm male voice.", "Rohit — male, deep", "hi", "male"),
    ("Aman speaks in a calm, low-pitched male voice.", "Aman — male, low", "hi", "male"),
    ("Karan speaks in a soft, clear male voice.", "Karan — male, soft", "hi", "male"),
]


def _python():
    for p in (ROOT / ".venv-voice" / "Scripts" / "python.exe", ROOT / ".venv-voice" / "bin" / "python"):
        if p.exists():
            return str(p)
    return None


def model_dir():
    repo = ROOT / "models" / "hf" / "hub" / ("models--" + MODEL.replace("/", "--"))
    snaps = sorted((repo / "snapshots").glob("*/config.json")) if (repo / "snapshots").exists() else []
    return str(snaps[-1].parent) if snaps else None


def available():
    if not _python():
        return False, "not installed — run install_once.bat voices"
    if not model_dir():
        return False, "model not downloaded — run install_once.bat voices"
    return True, "Indic Parler-TTS on CPU"


def voices():
    return [{"id": v, "label": l, "lang": lang, "gender": g} for v, l, lang, g in VOICES]


def synth_batch(items, voice, lang, ref=None, progress=lambda d, t: None, cancelled=lambda: False):
    """items = [(text, out_wav)] or [(text, out_wav, description)]; one model load for all lines."""
    job = [{"text": it[0], "out": str(it[1]), "desc": (it[2] if len(it) > 2 else None) or voice or VOICES[0][0],
            "seed": 7} for it in items]
    with tempfile.TemporaryDirectory() as td:
        jf = Path(td) / "job.json"
        jf.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        env = {**os.environ, "HF_HOME": str(ROOT / "models" / "hf"), "HF_HUB_OFFLINE": "1",
               "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.Popen([_python(), str(WORKER), model_dir(), str(jf)], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
        log = []
        for line in proc.stdout:
            log.append(line)
            if line.startswith("PROGRESS"):
                _, d, t = line.split()
                progress(int(d), int(t))
            if cancelled():
                proc.kill()
                break
        proc.wait()
        if proc.returncode not in (0, None) and not cancelled():
            raise RuntimeError("Emotional voice failed:\n" + "".join(log[-8:]))


def synth(text, voice, lang, speed, out_path):
    synth_batch([(text, out_path)], voice, lang)

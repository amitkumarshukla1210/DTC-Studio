"""Picture creator on OpenVINO, using the Intel/AMD/NVIDIA GPU when OpenVINO can, otherwise the CPU.
Runs in its own environment (.venv-image), installed with install_once.bat images.
Three models (quality levels):
  fast  rupeshs/LCM-dreamshaper-v7-openvino (Stable Diffusion 1.5 + LCM, 768 px; CreativeML OpenRAIL-M)
  hd    rupeshs/SDXL-Lightning-2steps-openvino-int8 (Stable Diffusion XL + Lightning, 1024 px, film quality;
        OpenRAIL++). Optional, about 4.8 GB: install_once.bat hd, or the button in Tools > Image.
  best  rupeshs/flux2-klein-4b-int4-ov (FLUX.2 klein 4B, int4, 1024 px: real faces, hands, light; reads long
        prompts, up to 512 tokens; Apache 2.0). Optional, about 4.6 GB, needs 16 GB of memory:
        install_once.bat best, or the button in Tools > Image.
All licences allow commercial use, with the licences' use restrictions."""
import atexit
import json
import os
import subprocess
import threading
import sys
import tempfile
from pathlib import Path

from ..config import ROOT

MODEL = os.environ.get("DTC_IMAGE_MODEL", "rupeshs/LCM-dreamshaper-v7-openvino")
HD_MODEL = os.environ.get("DTC_IMAGE_MODEL_HD", "rupeshs/SDXL-Lightning-2steps-openvino-int8")
HD_SIZE_GB = 4.8
BEST_MODEL = os.environ.get("DTC_IMAGE_MODEL_BEST", "rupeshs/flux2-klein-4b-int4-ov")
BEST_SIZE_GB = 4.6
WORKER = Path(__file__).with_name("image_worker.py")
SIZES = {"16:9": (768, 432), "9:16": (432, 768), "1:1": (512, 512)}     # the pictures you get (fast)
SIZES_HD = {"16:9": (1024, 576), "9:16": (576, 1024), "1:1": (1024, 1024)}   # film quality
STEPS = {"fast": 4, "hd": 2, "best": 4}   # the HD model is distilled for 2 steps (4 looks over-cooked)
ORDER = ("best", "hd", "fast")            # the default: the best one that is downloaded
CACHE_LIMIT_GB = 12                       # compiled models kept in models/ov_cache (oldest removed beyond this)


def draw_size(w, h):
    """The size the model draws at: Stable Diffusion needs multiples of 64 (768x432 fails inside the UNet,
    432/8 = 54 latent rows halve to 27, which does not match on the way back up). Drawn a bit larger,
    then trimmed to the exact shape."""
    up = lambda v: max(64, -(-v // 64) * 64)          # noqa: E731 — round up to a multiple of 64
    return up(w), up(h)


def _trim(png_bytes, w, h):
    """Centre-crop a drawn picture to the exact size asked for."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(png_bytes))
    if im.size == (w, h):
        return png_bytes
    x, y = (im.width - w) // 2, (im.height - h) // 2
    buf = io.BytesIO()
    im.crop((x, y, x + w, y + h)).save(buf, "PNG")
    return buf.getvalue()


def _python():
    for p in (ROOT / ".venv-image" / "Scripts" / "python.exe", ROOT / ".venv-image" / "bin" / "python"):
        if p.exists():
            return str(p)
    return None


def _repo(model):
    return ROOT / "models" / "hf" / "hub" / ("models--" + model.replace("/", "--"))


def _model_cached():
    return _repo(MODEL).exists()


def _complete(model):
    """Downloaded completely: the snapshot has model_index.json and no file is still being downloaded."""
    if model_path(model) == model:
        return False
    blobs = _repo(model) / "blobs"
    return not (blobs.exists() and any(blobs.glob("*.incomplete")))


def hd_ready():
    """The film-quality model is downloaded completely."""
    return _complete(HD_MODEL)


def best_ready():
    """The best model (FLUX.2 klein) is downloaded completely."""
    return _complete(BEST_MODEL)


def ready(q):
    return {"best": best_ready, "hd": hd_ready, "fast": lambda: True}[q]()


def model_for(q):
    return {"best": BEST_MODEL, "hd": HD_MODEL, "fast": MODEL}[q]


def pick(quality=None):
    """The quality asked for when it is downloaded; otherwise the best one that is."""
    if quality in STEPS and ready(quality):
        return quality
    return next(q for q in ORDER if ready(q))


def model_path(model=None):
    """The downloaded model's folder on disk (models/hf/hub/…/snapshots/<rev>). Loading from the folder needs no
    Hugging Face lookup, so it also works offline and with any huggingface-hub version. Falls back to the name."""
    model = model or MODEL
    repo = _repo(model)
    try:
        rev = (repo / "refs" / "main").read_text().strip()
        if (repo / "snapshots" / rev / "model_index.json").exists():
            return str(repo / "snapshots" / rev)
    except OSError:
        pass
    snaps = sorted((repo / "snapshots").glob("*/model_index.json")) if (repo / "snapshots").exists() else []
    return str(snaps[-1].parent) if snaps else model


def status():
    if not _python():
        return {"available": False, "info": "Picture creator: run install_once.bat images (about 3 GB, one time)"}
    if not _model_cached():
        return {"available": False, "info": "Picture model not downloaded yet: run install_once.bat images"}
    have = {q: ready(q) for q in ORDER}
    return {"available": True, "ready": have, "hd": have["hd"], "best": have["best"],
            "size_gb": {"best": BEST_SIZE_GB, "hd": HD_SIZE_GB}, "hd_size_gb": HD_SIZE_GB,
            "info": f"{model_for(pick()).split('/')[-1]} on OpenVINO"}


LOG = ROOT / "models" / "logs" / "picture_creator.log"
# offline and private: no usage statistics from OpenVINO (it would send to Google Analytics), Hugging Face or others
PRIVATE_ENV = {"OPENVINO_TELEMETRY_OPTOUT": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1",
               "HF_HUB_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"}


def _run_worker(args, progress=lambda done, total: None, timeout=None):
    """Runs the worker in .venv-image; keeps its whole output in models/logs/picture_creator.log."""
    env = {**os.environ, **PRIVATE_ENV}
    proc = subprocess.Popen([_python() or sys.executable, str(WORKER), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
    log = []
    for line in proc.stdout:
        log.append(line)
        if line.startswith("PROGRESS"):
            _, d, t = line.split()
            progress(int(d), int(t))
    proc.wait(timeout=timeout)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text("".join(log), encoding="utf-8")
    return proc.returncode, log


def _explain(log):
    """A short, readable reason for the failure (the full text is in the log file)."""
    err = [l.strip() for l in log if l.startswith(("ERROR", "WARN"))]
    tail = [l.rstrip() for l in log[-6:]]
    return "\n".join(dict.fromkeys(err[-4:] + tail)) + f"\n\nFull log: {LOG}"


CACHE = ROOT / "models" / "ov_cache"       # OpenVINO keeps the compiled model here: next start in seconds


def prune_cache(limit_gb=None):
    """Keep the compiled-model cache under CACHE_LIMIT_GB: each model, picture size and setting adds a few GB, so
    remove the files used longest ago. A removed entry is only re-compiled (slower first picture), never lost work."""
    limit = int((limit_gb or CACHE_LIMIT_GB) * 1e9)
    try:
        files = [f for f in CACHE.rglob("*") if f.is_file()]
        total = sum(f.stat().st_size for f in files)
        for f in sorted(files, key=lambda f: max(f.stat().st_atime, f.stat().st_mtime)):
            if total <= limit:
                break
            total -= f.stat().st_size
            f.unlink(missing_ok=True)
    except OSError:
        pass
IDLE_SECONDS = 15 * 60                     # the picture creator closes itself after this long unused


class _Server:
    """The picture creator kept running between requests, so the model is loaded only once."""

    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self.timer = None

    def _start(self):
        prune_cache()
        env = {**os.environ, **PRIVATE_ENV}
        self.proc = subprocess.Popen([_python() or sys.executable, str(WORKER), "--serve"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                     errors="replace", env=env, bufsize=1)

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.alive():
            try:
                self.proc.stdin.write('{"cmd": "quit"}\n')
                self.proc.stdin.flush()
                self.proc.wait(timeout=10)
            except Exception:
                self.proc.kill()
        self.proc = None

    def _idle(self):
        with self.lock:
            self.stop()

    def job(self, job, progress):
        with self.lock:
            if self.timer:
                self.timer.cancel()
            fresh = not self.alive()
            if fresh:
                self._start()
            log = []
            try:
                self.proc.stdin.write(json.dumps(job) + "\n")
                self.proc.stdin.flush()
                for line in self.proc.stdout:
                    log.append(line)
                    if line.startswith("PROGRESS"):
                        _, d, t = line.split()
                        progress(int(d), int(t))
                    elif line.startswith("INFO model ready"):
                        progress(0, len(job["items"]))
                    if line.strip() == "END":
                        break
            except (BrokenPipeError, OSError):
                pass
            if not log or log[-1].strip() != "END":          # the process died
                self.stop()
                log.append("ERROR the picture creator stopped unexpectedly\n")
            LOG.parent.mkdir(parents=True, exist_ok=True)
            LOG.write_text("".join(log), encoding="utf-8")
            self.timer = threading.Timer(IDLE_SECONDS, self._idle)
            self.timer.daemon = True
            self.timer.start()
            return any(l.strip() == "DONE" for l in log), log


SERVER = _Server()


def interrupt():
    """Stop the picture creator in the middle of a picture (the Stop button). The next picture starts it again."""
    proc = SERVER.proc
    if proc is not None and proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
atexit.register(SERVER.stop)


def finish(png_bytes):
    """A light photo finish: a touch more contrast and crispness (the fast models draw a little soft and hazy)."""
    import io
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    im = ImageOps.autocontrast(im, cutoff=0.5, preserve_tone=True)
    im = ImageEnhance.Color(im).enhance(1.05)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=60, threshold=2))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


SIZES_QUICK = {"16:9": (768, 432), "9:16": (432, 768), "1:1": (768, 768)}   # quick edit: about 2x faster


def edit(source, instruction, seed=None, progress=lambda done, total: None, size="quick", aspect=None):
    """Edit a picture with words (FLUX.2 Best quality): change the dress, background, jewellery, hair…; the rest
    stays. The result has the source's shape (16:9, 9:16 or 1:1, whichever is closest)."""
    from PIL import Image
    if not best_ready():
        raise RuntimeError("Editing pictures needs Best quality (FLUX.2): download it in Tools › 2 Image first.")
    with Image.open(source) as im:
        ratio = im.width / im.height
    if aspect not in SIZES_HD:              # by default the source's own shape; or a new one (a portrait → a 16:9 scene)
        aspect = min(SIZES_HD, key=lambda a: abs(SIZES_HD[a][0] / SIZES_HD[a][1] - ratio))
    w, h = (SIZES_QUICK if size == "quick" else SIZES_HD)[aspect]
    dw, dh = draw_size(w, h)
    with tempfile.TemporaryDirectory() as td:
        out = str(Path(td) / "edit.png")
        CACHE.mkdir(parents=True, exist_ok=True)
        ok, log = SERVER.job({"model": model_path(BEST_MODEL), "width": dw, "height": dh, "steps": STEPS["best"],
                              "seed": seed, "cache": str(CACHE), "edit": str(source),
                              "items": [{"prompt": instruction, "out": out}]}, progress)
        if not ok:
            raise RuntimeError("Editing the picture failed.\n" + _explain(log))
        png = _trim(Path(out).read_bytes(), w, h)
        if (w, h) != SIZES_HD[aspect]:               # quick edit: enlarged to the full size, like the other pictures
            import io
            from PIL import Image as I
            buf = io.BytesIO()
            I.open(io.BytesIO(png)).convert("RGB").resize(SIZES_HD[aspect], I.LANCZOS).save(buf, "PNG")
            png = buf.getvalue()
        return finish(png)


def generate(prompts, aspect="16:9", seed=None, steps=None, progress=lambda done, total: None, quality=None):
    """Make one PNG per prompt. Returns a list of PNG bytes. The first picture after starting the app loads the
    model (about a minute, more the very first time); later ones only draw.
    quality: 'best', 'hd' (film quality) or 'fast'; by default the best one that is downloaded."""
    q = pick(quality)
    sizes = SIZES if q == "fast" else SIZES_HD
    w, h = sizes.get(aspect, sizes["16:9"])
    dw, dh = draw_size(w, h)
    steps = steps or STEPS[q]
    model = model_path(model_for(q))
    with tempfile.TemporaryDirectory() as td:
        outs = [str(Path(td) / f"img_{i}.png") for i in range(len(prompts))]
        CACHE.mkdir(parents=True, exist_ok=True)
        ok, log = SERVER.job({"model": model, "width": dw, "height": dh, "steps": steps, "seed": seed,
                              "cache": str(CACHE), "items": [{"prompt": p, "out": o} for p, o in zip(prompts, outs)]},
                             progress)
        if not ok:
            raise RuntimeError("Picture creation failed.\n" + _explain(log))
        return [finish(_trim(Path(o).read_bytes(), w, h)) for o in outs]


def warm():
    """True when the model is already loaded (the next picture starts at once)."""
    return SERVER.alive()


def check():
    """Test the installation: package versions, devices, loading the model, one small picture.
    Returns a plain-text report the user can copy."""
    model = model_for(pick())
    head = [f"Picture creator check — model {model}",
            f"Environment: {_python() or 'NOT INSTALLED (run install_once.bat images)'}",
            f"Model files downloaded: {'yes' if _model_cached() else 'NO (run install_once.bat images)'}"]
    if not _python():
        return {"ok": False, "report": "\n".join(head)}
    with SERVER.lock:                      # free the memory of a running picture creator before testing
        SERVER.stop()
    CACHE.mkdir(parents=True, exist_ok=True)
    code, log = _run_worker(["--check", model_path(model), str(CACHE)], timeout=1800)
    lines = [l.rstrip() for l in log if l.startswith(("CHECK", "INFO", "WARN", "ERROR"))] or [l.rstrip() for l in log[-15:]]
    if code != 0:
        lines += ["", "Last lines:"] + [l.rstrip() for l in log[-8:]]
    return {"ok": code == 0, "report": "\n".join(head + [""] + lines + ["", f"Full log: {LOG}"])}


def download_hd(progress=lambda done, total: None):
    return download("hd", progress)


def download(q, progress=lambda done, total: None):
    """Download a picture model (one time, about 4.6–4.8 GB) into models/hf, with progress by bytes on disk."""
    import time
    model, gb = {"hd": (HD_MODEL, HD_SIZE_GB), "best": (BEST_MODEL, BEST_SIZE_GB)}[q]
    if not _python():
        raise RuntimeError("Install the picture creator first: run install_once.bat images")
    env = {**os.environ, "HF_HOME": str(ROOT / "models" / "hf"), "HF_HUB_DISABLE_TELEMETRY": "1",
           "PYTHONIOENCODING": "utf-8"}
    env.pop("HF_HUB_OFFLINE", None)
    script = ROOT / "scripts" / "download_image_model.py"
    proc = subprocess.Popen([_python(), str(script), model], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=env)
    out = []
    threading.Thread(target=lambda: out.extend(proc.stdout), daemon=True).start()
    total = int(gb * 1e9)
    while proc.poll() is None:
        got = sum(f.stat().st_size for f in _repo(model).rglob("*") if f.is_file()) if _repo(model).exists() else 0
        progress(min(got, total - 1), total)
        time.sleep(2)
    if proc.returncode != 0 or not ready(q):
        raise RuntimeError("Download failed (check the internet connection and try again).\n" + "".join(out[-8:]))
    with SERVER.lock:                     # the next picture loads the new model
        SERVER.stop()
    progress(total, total)
    return {"ok": True}

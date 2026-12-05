"""Worker for the emotional Hindi voices (Indic Parler-TTS, Apache 2.0). Runs inside .venv-voice.

    python parler_worker.py MODEL_DIR job.json
job.json = [{"text": "...", "desc": "Divya speaks angrily ...", "out": "x.wav", "seed": 7}, ...]
The model is loaded once for all lines. Each line is spoken sentence by sentence (long sentences get garbled) and
joined with short pauses. Prints "PROGRESS done total"."""
import json
import os
import re
import sys

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("DO_NOT_TRACK", "1")

CLEAR = " The recording is of very high quality, very clear and close-up, with no background noise."


def main():
    import numpy as np
    import soundfile as sf
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer
    model_dir, job = sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8"))
    model = ParlerTTSForConditionalGeneration.from_pretrained(model_dir).eval()
    tok = AutoTokenizer.from_pretrained(model_dir)
    desc_tok = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)   # the description has its own
    sr = model.config.sampling_rate
    for n, it in enumerate(job):
        parts = [p.strip() for p in re.split(r"(?<=[।?!.])\s+", it["text"]) if p.strip()] or [it["text"]]
        out = []
        for k, p in enumerate(parts):
            torch.manual_seed(int(it.get("seed", 7)) + k)
            d = desc_tok(it["desc"] + CLEAR, return_tensors="pt")
            t = tok(p, return_tensors="pt")
            with torch.no_grad():
                a = model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                                   prompt_input_ids=t.input_ids, prompt_attention_mask=t.attention_mask)
            wav = np.atleast_1d(a.cpu().numpy().squeeze().astype("float32"))
            if wav.size < sr * 0.2:                       # nothing came out (a very short line): try again
                torch.manual_seed(int(it.get("seed", 7)) + k + 100)
                with torch.no_grad():
                    a = model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                                       prompt_input_ids=t.input_ids, prompt_attention_mask=t.attention_mask)
                wav = np.atleast_1d(a.cpu().numpy().squeeze().astype("float32"))
            if wav.size < sr * 0.2:
                wav = np.zeros(int(sr * 0.3), dtype="float32")
            out.append(wav)
            if k < len(parts) - 1:
                out.append(np.zeros(int(sr * 0.25), dtype="float32"))
        sf.write(it["out"], np.concatenate(out), sr)
        print(f"PROGRESS {n + 1} {len(job)}", flush=True)


if __name__ == "__main__":
    main()

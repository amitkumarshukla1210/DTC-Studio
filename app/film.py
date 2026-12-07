"""Film maker: a story (shots, characters, dialogue) → a finished short film, made on this laptop.

    story.json ──► 1 pictures   each shot drawn with Best quality (FLUX.2); a character's face, hair and costume
                                come from their main picture in 1 Character (reference editing), so they stay the same
               ──► 2 voices     every line spoken by the character's voice (Kokoro, Hindi by default)
               ──► 3 sound      forest/river ambience, sound effects, music beds that dip under the voices
               ──► 4 edit       camera moves with a light handheld feel, cuts and dissolves, film grain, phone
                                overlays (profile card, messages, status), titles, Hindi subtitles
               ──► 16:9 (YouTube) and 9:16 (Reels / Shorts) videos in My media › videos
    Optional real lip-sync: "Export for talking video" → run the free Kaggle notebook (scripts/
    kaggle_talking_video.ipynb, WanGP: InfiniteTalk / LongCat Avatar) → "Import clips": the edit then uses
    each talking clip instead of the still picture of that shot.
    Real movement for the other shots: "Export action shots" → the free notebook scripts/action_video.ipynb
    (WanGP: Wan 2.2 image-to-video) makes a moving clip from each shot's own picture → "Import clips".

Everything is saved in my_media/films/<id>/, so a film can be continued, changed and made again: pictures and
voices already made are reused, only what changed is redone. Runs as a background job (⏹ Stop works).

Story format (JSON) — see app/films/panchavati_part1.json for a complete example:
{ "title", "subtitle", "part", "end_title", "end_subtitle", "language": "hi",
  "cast": {"S": {"name": "Shurpanakha", "voice": "hf_alpha", "speed": 1.08}, ...},
  "shots": [{"id", "who": "Shurpanakha" | null, "pic": "what happens", "lines": [["S", "text"], ...],
             "overlay": null | "profile" | ["dm", "S", "text"] | ["status", "text"] | ["live"],
             "sfx": [[seconds, "notify"], ...], "music": "desi_comedy" | null, "move": "push", "secs": 4,
             "cut": "cut" | "dissolve", "title": true, "end": true}] }
"""
import io
import json
import math
import os
import re
import subprocess
import time
import wave
from pathlib import Path

import numpy as np

from . import tools
from .config import ROOT

FILMS = tools.MEDIA / "films"
EXAMPLES = Path(__file__).with_name("films")
W, H, FPS = 1920, 1080, 24
VW, VH = 1080, 1920
SR = 48000
GAP = 0.35                         # pause between two lines
LEAD = 0.45                        # silence at the start of a shot before the first line
DISSOLVE = 0.5
DEFAULT_CAST = {                   # Kokoro Hindi voices
    "N": {"name": "Narrator", "voice": "hf_beta", "speed": 0.98},
    "S": {"name": "Shurpanakha", "voice": "hf_alpha", "speed": 1.08},
    "R": {"name": "Rama", "voice": "hm_omega", "speed": 0.92},
    "L": {"name": "Lakshmana", "voice": "hm_psi", "speed": 0.95},
}


# ---------- films on disk ----------
def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "film").lower()).strip("-")[:40] or "film"


def folder(fid):
    if not re.fullmatch(r"[a-z0-9-]{1,60}", fid or ""):
        raise ValueError("bad film id")
    return FILMS / fid


def examples():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(EXAMPLES.glob("*.json"))}


def save(story, fid=None):
    fid = fid or _slug(story.get("title"))
    d = folder(fid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=1), encoding="utf-8")
    return fid


def load(fid):
    return json.loads((folder(fid) / "story.json").read_text(encoding="utf-8"))


def films():
    out = []
    for d in sorted(FILMS.glob("*/story.json")) if FILMS.exists() else []:
        s = json.loads(d.read_text(encoding="utf-8"))
        fid = d.parent.name
        shots = s.get("shots", [])
        made = sum((d.parent / "shots" / f"{x['id']}.png").exists() for x in shots)
        out.append({"id": fid, "title": s.get("title", fid) + (" (3D animation)" if is_3d(s) else ""),
                    "shots": len(shots), "pictures": made,
                    "videos": [v.name for v in sorted(tools._dir("videos").glob(f"film_{fid}_*.mp4"))]})
    return out


# ---------- 1 · pictures ----------
def _character(name):
    if not name:
        return None
    return next((r for r in tools.refs("characters") if r["name"].lower() == str(name).lower().lstrip("@")), None)


LOOK_3D = ("3D animated feature film style, stylised characters with big expressive eyes and appealing proportions, "
           "smooth soft skin, rich vibrant colours, soft cinematic lighting, detailed high-quality 3D render")
CHAR_3D = ("Turn this person into a 3D animated movie character: keep the same face shape, hair, skin tone, jewellery "
           "and clothes, stylised with big expressive eyes, smooth soft skin and appealing proportions. Head and "
           "shoulders, friendly neutral expression, plain soft studio background. " + LOOK_3D + ".")


def is_3d(story):
    return story.get("style") == "3d"


def _char_file(fid, name):
    return folder(fid) / "chars" / f"{_slug(name)}.png"


def shot_prompt(shot, story):
    ch = _character(shot.get("who"))
    style = story.get("look", "Photorealistic cinematic film still, natural skin, sharp focus on the face, "
                                "professional colour grading, atmospheric light")
    if ch:
        who = "animated character" if is_3d(story) else "person"
        return (f"The same {who} as in this picture, with exactly the same face, hair, skin tone, jewellery and "
                f"clothes: {ch['description']}. Now {shot['pic']}. {style}.")
    return f"{shot['pic']}. {style}."


def make_characters(fid, story, progress=lambda f, m: None, cancelled=lambda: False, size="full"):
    """3D films: one 3D-animated portrait per character, made once from the saved (real) character picture, so that
    every shot shows the same cartoon face. Kept in the film's chars/ folder (delete one to draw it again)."""
    if not is_3d(story):
        return
    from .ai import images
    names = []
    for s in story["shots"]:
        ch = _character(s.get("who"))
        if ch and ch.get("image") and ch["name"] not in names and not _char_file(fid, ch["name"]).exists():
            names.append(ch["name"])
    for k, name in enumerate(names):
        if cancelled():
            return
        progress(k / max(1, len(names)), f"3D character {k + 1} of {len(names)} · {name}")
        ch = _character(name)
        png = images.edit(tools.media_path("images", ch["image"]), CHAR_3D, size=size)
        f = _char_file(fid, name)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(png)


def copy_as_3d(fid):
    """A new film with the same story, voices and edit, drawn again in 3D animation style (pictures, talking clips
    and results are not copied: the new pictures are made on the laptop)."""
    import shutil
    story = load(fid)
    story["style"], story["look"] = "3d", LOOK_3D
    new = (fid[:57] + "-3d") if not fid.endswith("-3d") else fid
    if (folder(new) / "story.json").exists():
        return new
    save(story, new)
    if (folder(fid) / "voice").is_dir():                      # same lines and voices: nothing to make again
        shutil.copytree(folder(fid) / "voice", folder(new) / "voice", dirs_exist_ok=True)
    return new


ACTION_WORDS = r"\b(run|runs|running|chase|chasing|charge|charging|leap|leaping|jump|throw|throwing|fight|attack|battle|strike)"
DANGER_WORDS = r"\b(aim|aiming|stalk|track|tracks|paw prints|hide|hiding|creep|danger)"
BEAST_WORDS = r"\b(tiger|lion|leopard|beast|demon|monster|wolf)"
WILD_WORDS = r"\b(jungle|forest|woods|trees|clearing|grass|rock|river|hermitage)"


def action_sound(story):
    """Make the film sound like an action movie: louder music, jungle and wind under the outdoor shots, roars where
    a beast is seen, heartbeats while aiming or tracking, fast action music for the chase and the fight. A film made
    from an example takes the example's own sound plan (matched by title). Pictures and voices are not touched."""
    ex = next((e for e in examples().values() if e.get("title") == story.get("title")), None)
    plan = {x["id"]: x for x in (ex or {}).get("shots", [])} if ex and ex.get("mix") else {}
    for s in story.get("shots", []):
        if s["id"] in plan:
            s["music"], s["sfx"] = plan[s["id"]].get("music"), [list(x) for x in plan[s["id"]].get("sfx") or []]
            continue
        pic = str(s.get("pic", "")).lower()
        sfx = [x for x in s.get("sfx") or [] if x[1] != "forest"]
        have = {x[1] for x in sfx}

        def add(at, name):
            if name not in have:
                sfx.append([at, name])
                have.add(name)
        if s.get("end"):
            s["sfx"] = sfx
            continue
        if re.search(WILD_WORDS, pic):
            add(0, "jungle")
        if re.search(ACTION_WORDS, pic):
            s["music"] = "action"
            add(0, "wind")
            add(0.2, "whoosh")
        elif re.search(DANGER_WORDS, pic):
            s["music"] = "thriller"
            add(0.3, "heartbeat")
        if re.search(BEAST_WORDS, pic):
            add(0.6, "roar")
        s["sfx"] = sorted(sfx, key=lambda x: float(x[0]))
    m = {"music": 1.0, "ambience": 1.0, "effects": 1.0, "subtitles": True, **(story.get("mix") or {})}
    for k, v in ((ex or {}).get("mix") or {"music": 1.3, "ambience": 1.4, "effects": 1.3}).items():
        if k != "subtitles":
            m[k] = max(float(m.get(k, 1)), float(v))
    story["mix"] = m
    return story


def make_pictures(fid, story, progress=lambda f, m: None, cancelled=lambda: False, size="full"):
    from . import director
    from .ai import images
    d = folder(fid) / "shots"
    d.mkdir(parents=True, exist_ok=True)
    shots = story["shots"]
    todo = [s for s in shots if not (d / f"{s['id']}.png").exists()]
    for k, s in enumerate(todo):
        if cancelled():
            return
        progress(k / max(1, len(todo)), f"Picture {k + 1} of {len(todo)} · {s['id']}")
        ch = _character(s.get("who"))
        text = shot_prompt(s, story)
        face = _char_file(fid, ch["name"]) if ch and is_3d(story) else None
        if face is not None and face.exists():
            png = images.edit(face, text, size=size, aspect="16:9")
        elif ch and ch.get("image"):
            png = images.edit(tools.media_path("images", ch["image"]), text, size=size, aspect="16:9")
        else:
            prompt = director.plan(text, 1, s.get("shot", "wide" if not ch else "auto"), long=True, use_ai=False)[0][0]
            png = images.generate([prompt], "16:9", quality="best")[0]
        (d / f"{s['id']}.png").write_bytes(png)


# ---------- 2 · voices ----------
def _cast(story):
    cast = {k: dict(v) for k, v in DEFAULT_CAST.items()}
    for k, v in (story.get("cast") or {}).items():
        cast[k] = {**cast.get(k, {}), **v}
    return cast


def _line(item):
    """A story line: [speaker, text] or [speaker, text, feeling] (the feeling is used by the emotional voices)."""
    return item[0], item[1], (item[2] if len(item) > 2 else "")


def _post(wav, speed, gain):
    """Speed (atempo) and loudness changes after the voice is made; loudness is normalised first."""
    import subprocess
    from .ffmpeg_utils import ffmpeg_bin
    f = []
    if abs(speed - 1) > 0.01:
        f.append(f"atempo={max(0.5, min(2.0, speed)):.3f}")
    if abs(gain - 1) > 0.01:
        f.append(f"volume={gain:.2f}")
    if not f:
        return
    tmp = wav.with_suffix(".tmp.wav")
    subprocess.run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(wav), "-af", ",".join(f), str(tmp)], check=True)
    tmp.replace(wav)


def make_voices(fid, story, progress=lambda f, m: None, cancelled=lambda: False):
    """One WAV per line (reused when the text, voice and feeling did not change). Lines of the emotional engine
    (parler) are made together with one model load. Returns {shot id: [(file, seconds, speaker, text)]}."""
    import hashlib
    from . import tts
    d = folder(fid) / "voice"
    d.mkdir(parents=True, exist_ok=True)
    cast = _cast(story)
    for k, c in cast.items():          # a voice engine that is not installed (e.g. the emotional Parler voices):
        e = tts.ENGINES.get(c.get("engine", "kokoro"))   # use the standard Kokoro Hindi voice instead of failing
        if e is None or not e.available()[0]:
            fb = DEFAULT_CAST.get(k) or (DEFAULT_CAST["R"] if re.search(r"\bmale\b", str(c.get("voice", "")).lower())
                                         else DEFAULT_CAST["N"])
            cast[k] = {**fb, "name": c.get("name", fb["name"])}
    lang = story.get("language", "hi")
    lines = [(s["id"], n) + _line(it) for s in story["shots"] for n, it in enumerate(s.get("lines") or [])]
    plan = []
    for sid, n, spk, text, feel in lines:
        c = cast.get(spk) or cast["N"]
        eng = c.get("engine", "kokoro")
        desc = " ".join(x for x in (c["voice"], feel) if x)
        key = hashlib.sha1(json.dumps([text, eng, desc, c.get("speed", 1.0), c.get("gain", 1.0)],
                                      ensure_ascii=False).encode()).hexdigest()[:10]
        plan.append((sid, n, spk, text, c, eng, desc, d / f"{sid}_{n}_{key}.wav"))
    todo = [p for p in plan if not p[7].exists()]
    done = [0]

    def step(name):
        done[0] += 1
        progress(done[0] / max(1, len(todo)), f"Voice {done[0]} of {len(todo)} · {name}")

    emo = [p for p in todo if p[5] == "parler"]
    if emo and not cancelled():
        raws = [(p[3], p[7].with_suffix(".raw.wav"), p[6]) for p in emo]
        missing = [r for r in raws if not r[1].exists()]          # lines made before a stop are kept
        if missing:
            tts.ENGINES["parler"].synth_batch(missing, None, lang, progress=lambda a, b: progress(
                a / max(1, len(todo)), f"Emotional voice {a} of {b}"), cancelled=cancelled)
        for (sid, n, spk, text, c, eng, desc, wav), (_, raw, _) in zip(emo, raws):
            if raw.exists():
                tts._finish(raw, wav, 1.0, True)
                _post(wav, float(c.get("speed", 1.0)), float(c.get("gain", 1.0)))
                done[0] += 1
    for sid, n, spk, text, c, eng, desc, wav in todo:
        if cancelled():
            break
        if eng == "parler":
            continue
        step(c.get("name", spk))
        tts.synthesize(eng, text, c["voice"], lang, c.get("speed", 1.0), wav)
        _post(wav, 1.0, float(c.get("gain", 1.0)))
    out = {}
    for sid, n, spk, text, c, eng, desc, wav in plan:
        if wav.exists():
            out.setdefault(sid, []).append((wav, tts.wav_duration(wav), spk, text))
    return out


# ---------- timeline ----------
def timeline(story, voices):
    """Start and length of every shot, and when each line is spoken (lines never overlap; a shot lasts at least
    as long as its lines)."""
    t = 0.0
    plan = []
    for s in story["shots"]:
        start = t
        at = LEAD
        spoken = []
        for wav, dur, spk, text in voices.get(s["id"], []):
            spoken.append({"wav": wav, "at": start + at, "dur": dur, "spk": spk, "text": text})
            pause = 0.6 if text.rstrip().endswith(("?", "!", "...", "…")) else GAP
            at += dur + pause
        length = max(float(s.get("secs", 4)), at + 0.25)
        if s.get("end"):
            length = max(length, 9.0)
        plan.append({"shot": s, "start": start, "len": length, "lines": spoken})
        t += length
    return plan, t


# ---------- 3 · sound ----------
def _read(path):
    with wave.open(str(path), "rb") as w:
        n, ch, rate = w.getnframes(), w.getnchannels(), w.getframerate()
        x = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float32) / 32768
    if ch == 2:
        x = x.reshape(-1, 2).mean(axis=1)
    if rate != SR:
        x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / rate)), np.arange(len(x)), x).astype(np.float32)
    return x


def _loop(x, n):
    reps = int(math.ceil(n / max(1, len(x))))
    return np.tile(x, (reps, 1) if x.ndim == 2 else reps)[:n]


def _smooth(env, ms=180):
    k = max(1, int(SR * ms / 1000))
    c = np.cumsum(np.insert(env, 0, 0))
    out = (c[k:] - c[:-k]) / k
    return np.concatenate([out, np.full(len(env) - len(out), out[-1] if len(out) else 1)])


LOOPS = {"river": 0.16, "jungle": 0.3, "wind": 0.22}   # looping sounds that run under a whole shot
BIG = {"roar", "growl", "impact", "sting"}               # big hits: the music and ambience dip so they stand out
CALLS = {"roar", "growl"}                                # animal calls wait for a spoken line to finish


def _speakers(x):
    """Make a music bed or ambience carry on laptop and phone speakers: cut the deep rumble they cannot play
    (it only used up loudness), soften the bass a little and lift the mid range a little."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.interp(f, [0, 30, 45, 120, 250, 1500, 5000, 9000], [0, 0, 0.5, 0.6, 1.0, 1.25, 1.25, 1.0]).astype(np.float32)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * (g[:, None] if x.ndim == 2 else g), len(x), axis=0).astype(np.float32)


def _heard(x):
    """Loudness as small speakers play it: only the part above 150 Hz counts."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    if not len(m):
        return 1e-9
    step = max(1, len(m) // 2_000_000)                      # long films: measure every n-th sample (fast enough)
    m = m[::step]
    spec = np.fft.rfft(m)
    spec[np.fft.rfftfreq(len(m), step / SR) < 150] = 0
    return float(np.sqrt(np.mean(np.fft.irfft(spec, len(m)) ** 2))) + 1e-9


def _after_lines(at, length, lines, start):
    """Move an animal call that would land on a spoken line to just after that line (if the shot is long enough)."""
    t = start + at
    for line in lines:
        if line["at"] - 0.3 < t < line["at"] + line["dur"]:
            later = line["at"] + line["dur"] + 0.15 - start
            return later if later < length - 0.8 else at
    return at


def mix(plan, total, out_wav, levels=None):
    """Voices on top; sound effects; ambience under everything; music beds that duck under the voices and
    change with the mood of each shot (with crossfades). Writes a 48 kHz stereo WAV."""
    from .ai import library
    lv = {"music": 1.0, "ambience": 1.0, "effects": 1.0, **(levels or {})}
    library.own_folder()
    n = int((total + 1) * SR)
    voice = np.zeros(n, dtype=np.float32)
    fx = np.zeros(n, dtype=np.float32)
    amb = np.zeros(n, dtype=np.float32)
    music = np.zeros((n, 2), dtype=np.float32)
    hits = np.zeros(n, dtype=np.float32)
    forest = _speakers(_read(library.sfx_file("forest")))
    beds = {}
    for p in plan:
        s = p["shot"]
        a, b = int(p["start"] * SR), int((p["start"] + p["len"]) * SR)
        if not s.get("end"):
            amb[a:b] += _loop(forest, b - a)[: b - a] * 0.18
        for line in p["lines"]:
            x = _read(line["wav"])
            i = int(line["at"] * SR)
            voice[i:i + len(x)] += x[: max(0, n - i)]
        for at, name in s.get("sfx") or []:
            if name in LOOPS:                     # a looping bed under the whole shot (river, jungle, wind)
                if name not in beds:
                    beds[name] = _speakers(_read(library.sfx_file(name)))
                amb[a:b] += _loop(beds[name], b - a)[: b - a] * LOOPS[name]
                continue
            if name == "forest":
                continue
            x = _read(library.sfx_file(name))
            x = x / (np.max(np.abs(x)) + 1e-9) * 0.8          # your own files at the same level as the app's
            if name in CALLS:
                at = _after_lines(float(at), p["len"], p["lines"], p["start"])
            i = int((p["start"] + float(at)) * SR)
            if name in BIG:
                hits[i:i + len(x)] += np.abs(x[: max(0, n - i)])
            level = {"sting": 0.55, "buzz": 0.35, "typing": 0.4, "birds": 0.35,
                     "roar": 1.0, "growl": 0.8, "heartbeat": 0.7}.get(name, 0.5)
            fx[i:i + len(x)] += x[: max(0, n - i)] * level
    # music: one continuous bed per run of shots with the same mood
    runs = []
    for p in plan:
        m = p["shot"].get("music")
        if runs and runs[-1][0] == m:
            runs[-1][2] = p["start"] + p["len"]
        else:
            runs.append([m, p["start"], p["start"] + p["len"]])
    fade = 1.2
    for m, a, b in runs:
        if not m:
            continue
        bed = np.zeros(1, dtype=np.float32)
        try:
            from .ai.library import music_file
            with wave.open(str(music_file(m)), "rb") as w:
                bed = (np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768)
                bed = bed.reshape(-1, w.getnchannels())
                if bed.shape[1] == 1:
                    bed = np.repeat(bed, 2, axis=1)
                bed = _speakers(bed)
                bed = np.tanh(bed / (np.max(np.abs(bed)) + 1e-9) * 1.8)  # a little drive: drums heard on small speakers
                bed = bed / _heard(bed) * 0.085                    # every mood equally loud, as you hear it
        except KeyError:
            continue
        i, j = int(max(0, a - fade / 2) * SR), int(min(total, b + fade / 2) * SR)
        seg = _loop(bed, j - i)[: j - i].copy()
        f = min(int(fade * SR), (j - i) // 2)
        env = np.ones(j - i, dtype=np.float32)
        env[:f] = np.linspace(0, 1, f)
        env[-f:] = np.linspace(1, 0, f)
        music[i:j] += seg * env[:, None]
    # duck the music and ambience under the voices
    speaking = _smooth((np.abs(voice) > 0.01).astype(np.float32), 250)
    duck = 1.0 - 0.55 * np.clip(speaking * 3, 0, 1)      # dips under the voice, full and loud between the lines
    duck *= 1.0 - 0.5 * np.clip(_smooth(hits, 120) * 4, 0, 1)   # and under a roar or a big hit, so it stands out
    out = np.zeros((n, 2), dtype=np.float32)
    out += music * (0.75 * lv["music"] * duck)[:, None]
    out += (amb * lv["ambience"] * (0.55 + 0.45 * duck))[:, None]
    out += (fx * 0.9 * lv["effects"])[:, None]
    out += (voice * 1.0)[:, None]
    # loudness: bring the whole film to one level as small speakers hear it (deep bass does not count), then a
    # soft limiter keeps the peaks (roars, impacts) from clipping
    out = out * min(0.2 / _heard(out), 1.6 / (np.max(np.abs(out)) + 1e-9))
    out = np.tanh(out * 1.1) / np.tanh(1.1) * 0.95
    pcm = (out * 32767).astype("<i2")
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ---------- 4 · picture edit ----------
def _font(size, bold=False, script="latin"):
    from PIL import ImageFont
    names = {"latin": (["arialbd.ttf", "segoeuib.ttf"] if bold else ["arial.ttf", "segoeui.ttf"]) +
             ["/usr/share/fonts/truetype/dejavu/DejaVuSans" + ("-Bold" if bold else "") + ".ttf"],
             "deva": (["NirmalaB.ttf"] if bold else []) + ["Nirmala.ttf", "Nirmala.ttc", "mangal.ttf",
                      "/usr/share/fonts/truetype/freefont/FreeSans" + ("Bold" if bold else "") + ".ttf"],
             "serif": ["georgiab.ttf", "timesbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"]}[script]
    for n in names:
        for p in (f"C:/Windows/Fonts/{n}", n):            # the full path first: the Hindi shaper needs the file
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u2712\u2714-\u27BF\uFE0F]")    # keeps the \u2713 tick


def _plain(text):
    return re.sub(r"\s{2,}", " ", _EMOJI.sub("", text)).strip()


def _wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        test = (line + " " + word).strip()
        if draw.textlength(test, font=font) <= width or not line:
            line = test
        else:
            lines.append(line)
            line = word
    return lines + ([line] if line else [])


def _ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Shot:
    """One shot's picture prepared for fast framing (a bigger copy to move the camera over)."""

    def __init__(self, path, move, seed, label=""):
        from PIL import Image, ImageDraw
        if Path(path).exists():
            im = Image.open(path).convert("RGB")
        else:                                            # not drawn yet (preview): a grey card with the shot's text
            im = Image.new("RGB", (W, H), (58, 64, 76))
            d = ImageDraw.Draw(im)
            f = _font(int(H * 0.04))
            for n, line in enumerate(_wrap(d, label, f, int(W * 0.8))[:6]):
                d.text((W // 2, int(H * 0.3) + n * int(f.size * 1.4)), line, font=f, fill=(220, 226, 236), anchor="mt")
        self.big = im.resize((int(W * 1.22), int(H * 1.22)), Image.LANCZOS)
        self.move = move
        self.rng = np.random.default_rng(seed)
        self.ph = self.rng.uniform(0, 6.28, 4)

    def frame(self, u, t):
        """u: 0..1 through the shot, t: seconds (for the handheld drift)."""
        from PIL import Image
        e = _ease(u)
        z0, z1, dx, dy = {"push": (1.0, 1.12, 0, 0), "slowzoom": (1.0, 1.07, 0, 0), "hold": (1.02, 1.05, 0, 0),
                          "pan": (1.08, 1.08, -0.06, 0), "track": (1.1, 1.13, 0.05, 0), "aerial": (1.18, 1.0, 0.03, -0.03),
                          "orbit": (1.06, 1.12, 0.06, -0.01), "pullback": (1.16, 1.0, 0, 0.02)}.get(self.move,
                                                                                          (1.0, 1.06, 0, 0))
        z = z0 + (z1 - z0) * e
        # a light handheld feel: slow, small drift
        hx = 0.004 * math.sin(t * 0.9 + self.ph[0]) + 0.002 * math.sin(t * 2.3 + self.ph[1])
        hy = 0.003 * math.sin(t * 0.7 + self.ph[2]) + 0.0015 * math.sin(t * 1.9 + self.ph[3])
        bw, bh = self.big.size
        cw, ch = bw / 1.22 / z * 1.0, bh / 1.22 / z * 1.0
        cw, ch = W * 1.22 / (1.22 * z) * 1.22, H * 1.22 / (1.22 * z) * 1.22
        cx = bw / 2 + (dx * (e - 0.5) + hx) * bw
        cy = bh / 2 + (dy * (e - 0.5) + hy) * bh
        cw, ch = min(cw, bw), min(ch, bh)
        x0 = min(max(0, cx - cw / 2), bw - cw)
        y0 = min(max(0, cy - ch / 2), bh - ch)
        return self.big.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))


def _grain():
    from PIL import Image
    rng = np.random.default_rng(5)
    return [Image.fromarray((rng.normal(128, 10, (H // 2, W // 2))).clip(0, 255).astype(np.uint8)).resize((W, H))
            for _ in range(4)]


def _vignette():
    from PIL import Image
    y, x = np.mgrid[0:H // 4, 0:W // 4]
    r = np.sqrt(((x - W / 8) / (W / 8)) ** 2 + ((y - H / 8) / (H / 8)) ** 2)
    a = (np.clip((r - 0.75) / 0.6, 0, 1) ** 1.6 * 150).astype(np.uint8)
    return Image.fromarray(a, "L").resize((W, H), Image.BILINEAR)


def _round(draw, box, r, fill, outline=None):
    draw.rounded_rectangle(box, r, fill=fill, outline=outline, width=2 if outline else 0)


def _avatar(name, d):
    """The character's main picture as a round avatar (None when there is none)."""
    from PIL import Image, ImageDraw
    ch = _character(name)
    if not ch or not ch.get("image"):
        return None
    try:
        im = Image.open(tools.media_path("images", ch["image"])).convert("RGB")
    except (OSError, ValueError):
        return None
    s = min(im.size)
    im = im.crop(((im.width - s) // 2, 0, (im.width + s) // 2, s)).resize((d, d), Image.LANCZOS)
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d - 1, d - 1), fill=255)
    out = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out


def _overlay(canvas, ov, story, a, area, portrait=False):
    """Draw a phone-style overlay (an original design) with opacity a (0..1) into area (x, y, w, h)."""
    from PIL import Image, ImageDraw
    if not ov or a <= 0:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y, w, h = area
    cast = _cast(story)
    handles = story.get("handles", {})
    if ov == "profile":
        k = "S"
        bw = int(w * (0.88 if portrait else 0.42))
        bh = int(bw * 0.3)
        bx = x + (w - bw) // 2 if portrait else x + int(w * 0.04)
        by = y + (h - bh) // 2 if portrait else y + int(h * 0.06)
        _round(d, (bx, by, bx + bw, by + bh), 28, (255, 255, 255, int(235 * a)))
        d.ellipse((bx + 20, by + 20, bx + bh - 20, by + bh - 20), fill=(214, 41, 118, int(255 * a)))
        av = _avatar(_cast(story)[k]["name"], bh - 52)
        if av is not None:
            av.putalpha(av.getchannel("A").point(lambda v: int(v * a)))
            layer.alpha_composite(av, (bx + 26, by + 26))
        tx = bx + bh + 4
        handle = handles.get(k, "@" + cast[k]["name"])
        hs = int(bh * 0.17)
        while hs > 12 and d.textlength(handle, font=_font(hs, True)) > bx + bw - tx - 20:
            hs -= 2
        d.text((tx, by + 26), handle, font=_font(hs, True), fill=(20, 20, 20, int(255 * a)))
        d.text((tx, by + 26 + int(bh * 0.25)), story.get("profile_stats", "3.2M followers"), font=_font(int(bh * 0.15), True),
               fill=(214, 41, 118, int(255 * a)))
        for n, line in enumerate(_wrap(d, story.get("profile_bio", ""), _font(int(bh * 0.12)), bw - (tx - bx) - 20)[:2]):
            d.text((tx, by + 26 + int(bh * 0.48) + n * int(bh * 0.16)), line, font=_font(int(bh * 0.12)),
                   fill=(70, 70, 70, int(255 * a)))
    elif isinstance(ov, (list, tuple)) and ov[0] == "dm":
        k, text = ov[1], _plain(ov[2])
        pw = int(w * 0.9) if portrait else int(min(w * 0.42, h * 0.62))
        px = x + (w - pw) // 2 if portrait else x + w - pw - int(w * 0.05)
        f = _font(int(pw * 0.043))
        lines = _wrap(d, text, f, int(pw * 0.78))
        lh = int(pw * 0.058)
        ph = int(pw * 0.2) + lh * len(lines) + int(pw * 0.16)
        py = y + (h - ph) // 2
        _round(d, (px, py, px + pw, py + ph), 34, (18, 18, 22, int(235 * a)))
        d.text((px + 28, py + 22), "Message from", font=_font(int(pw * 0.035)), fill=(170, 170, 180, int(255 * a)))
        d.text((px + 28, py + 22 + int(pw * 0.045)), handles.get(k, "@" + cast[k]["name"]),
               font=_font(int(pw * 0.045), True), fill=(255, 255, 255, int(255 * a)))
        bx0, by0 = px + 24, py + int(pw * 0.17)
        _round(d, (bx0, by0, px + pw - 24, by0 + lh * len(lines) + 30), 26,
               (124, 58, 237, int(240 * a)) if k == "S" else (40, 120, 220, int(240 * a)))
        for n, line in enumerate(lines):
            d.text((bx0 + 20, by0 + 14 + n * lh), line, font=f, fill=(255, 255, 255, int(255 * a)))
        d.text((px + pw - 150, py + ph - int(pw * 0.08)), "Sent \u2713", font=_font(int(pw * 0.035)),
               fill=(170, 170, 180, int(255 * a)))
    elif isinstance(ov, (list, tuple)) and ov[0] == "status":
        text = _plain(ov[1])
        f = _font(int(w * 0.05) if portrait else int(min(w, h * 1.6) * 0.03), True)
        lines = _wrap(d, text, f, int(w * 0.84))
        tw = max(d.textlength(ln, font=f) for ln in lines)
        bw, bh = int(tw + 60), int(f.size * (0.8 + 1.3 * len(lines)))
        bx = x + (w - bw) // 2
        by = y + (h - bh) // 2 if portrait else y + int(h * 0.07)          # top: the subtitles are at the bottom
        _round(d, (bx, by, bx + bw, by + bh), min(bh // 2, 40), (15, 15, 20, int(220 * a)))
        for n, ln in enumerate(lines):
            d.text((x + w // 2, by + f.size * (0.4 + 1.3 * n)), ln, font=f, fill=(255, 255, 255, int(255 * a)), anchor="mt")
    elif isinstance(ov, (list, tuple)) and ov[0] == "live":
        f = _font(int(min(w, h * 1.6) * 0.028), True)
        _round(d, (x + 40, y + 40, x + 40 + int(f.size * 4.2), y + 40 + int(f.size * 1.8)), 12, (230, 30, 60, int(240 * a)))
        d.text((x + 40 + f.size * 0.5, y + 40 + f.size * 0.9), "\u25CF LIVE", font=f, fill=(255, 255, 255, int(255 * a)), anchor="lm")
        d.text((x + 40 + int(f.size * 4.6), y + 40 + f.size * 0.9), ov[1] if len(ov) > 1 else "12.4K watching",
               font=_font(int(f.size * 0.85), True), fill=(255, 255, 255, int(255 * a)), anchor="lm")
    canvas.alpha_composite(layer)


def _title(canvas, story, a, area, end=False):
    from PIL import Image, ImageDraw
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y, w, h = area
    big = _font(int(min(w, h * 1.7) * 0.065), script="serif")
    small = _font(int(min(w, h * 1.7) * 0.03), True)
    if end:
        rows = [(story.get("end_title", "TO BE CONTINUED..."), big), (story.get("end_subtitle", ""), small)]
    else:
        rows = [(story.get("title", ""), big), (story.get("subtitle", ""), small), (story.get("part", ""), small)]
    rows = [r for r in rows if r[0]]
    total = sum(f.size * 1.6 for _, f in rows)
    cy = y + h / 2 - total / 2
    for text, f in rows:
        lines = _wrap(d, text, f, int(w * 0.9))
        for line in lines:
            d.text((x + w / 2 + 3, cy + 3), line, font=f, fill=(0, 0, 0, int(160 * a)), anchor="mt")
            d.text((x + w / 2, cy), line, font=f, fill=(255, 236, 200, int(255 * a)), anchor="mt")
            cy += f.size * 1.4
        cy += f.size * 0.2
    canvas.alpha_composite(layer)


_SHAPERS = {}


def _needs_shaper(text):
    """Hindi needs real text shaping (matras, half letters). Pillow does it only with libraqm, which the usual
    Windows install lacks; then uharfbuzz + freetype-py (both in requirements.txt) do it instead."""
    if not any("\u0900" <= ch <= "\u097F" for ch in text):
        return False
    from PIL import features
    return os.environ.get("DTC_FORCE_SHAPER") == "1" or not features.check("raqm")


def _shaped_line(text, font, fill, stroke=0, stroke_fill=(0, 0, 0, 255)):
    """One line of text shaped with HarfBuzz and drawn with FreeType: an RGBA image whose top edge is the text's
    top (like anchor "mt"), plus the padding around it."""
    import freetype
    import uharfbuzz as hb
    from PIL import Image, ImageChops, ImageFilter
    key = (font.path, font.size)
    if key not in _SHAPERS:
        hf = hb.Font(hb.Face(hb.Blob.from_file_path(font.path)))
        hf.scale = (font.size * 64, font.size * 64)
        ft = freetype.Face(font.path)
        ft.set_char_size(font.size * 64)
        _SHAPERS[key] = (hf, ft)
    hf, ft = _SHAPERS[key]
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hf, buf, {})
    asc, desc = ft.size.ascender / 64, -ft.size.descender / 64
    pad = stroke + 2
    width = sum(p.x_advance for p in buf.glyph_positions) / 64
    mask = Image.new("L", (int(width + 2 * pad) + 1, int(asc + desc + 2 * pad) + 1), 0)
    x, base = float(pad), pad + asc
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        ft.load_glyph(info.codepoint, freetype.FT_LOAD_RENDER)
        bm = ft.glyph.bitmap
        if bm.width and bm.rows:
            g = Image.frombytes("L", (bm.width, bm.rows), bytes(bm.buffer), "raw", "L", bm.pitch)
            gx = int(round(x + pos.x_offset / 64 + ft.glyph.bitmap_left))
            gy = int(round(base - pos.y_offset / 64 - ft.glyph.bitmap_top))
            box = (gx, gy, gx + g.width, gy + g.height)
            if box[0] >= 0 and box[1] >= 0 and box[2] <= mask.width and box[3] <= mask.height:
                mask.paste(ImageChops.lighter(mask.crop(box), g), box[:2])
        x += pos.x_advance / 64
    out = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    if stroke:
        out.paste(Image.new("RGBA", mask.size, stroke_fill), (0, 0), mask.filter(ImageFilter.MaxFilter(2 * stroke + 1)))
    out.paste(Image.new("RGBA", mask.size, fill), (0, 0), mask)
    return out, pad


def _subtitle(canvas, text, area, a=1.0, portrait=False):
    from PIL import Image, ImageDraw
    if not text:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y, w, h = area
    f = _font(int(w * 0.05) if portrait else int(min(w, h * 1.7) * 0.036), True, "deva")
    lines = _wrap(d, text, f, int(w * 0.86))[-2:]
    cy = (y + int(f.size * 0.6)) if portrait else (y + h - int(h * 0.05) - len(lines) * f.size * 1.35)
    widest = max(d.textlength(ln, font=f) for ln in lines)          # a soft dark band behind the words
    bx = int(widest / 2 + f.size * 0.7)
    _round(d, (int(x + w / 2 - bx), int(cy - f.size * 0.35), int(x + w / 2 + bx),
               int(cy + len(lines) * f.size * 1.35 + f.size * 0.05)), int(f.size * 0.4), (0, 0, 0, int(105 * a)))
    shaper = _needs_shaper(text)
    for line in lines:
        if shaper:
            img, pad = _shaped_line(line, f, (255, 255, 255, int(255 * a)), max(2, f.size // 14), (0, 0, 0, int(220 * a)))
            layer.paste(img, (int(x + w / 2 - img.width / 2), int(cy - pad)), img)
        else:
            d.text((x + w / 2, cy), line, font=f, fill=(255, 255, 255, int(255 * a)), anchor="mt",
                   stroke_width=max(2, f.size // 14), stroke_fill=(0, 0, 0, int(220 * a)))
        cy += f.size * 1.35
    canvas.alpha_composite(layer)


class _Preview:
    """A quick low-resolution draft: half size, 12 frames a second, fast encoding."""

    def __enter__(self):
        global W, H, VW, VH, FPS
        self.saved = (W, H, VW, VH, FPS)
        W, H, VW, VH, FPS = 960, 540, 540, 960, 12

    def __exit__(self, *a):
        global W, H, VW, VH, FPS
        W, H, VW, VH, FPS = self.saved


def render(fid, story, plan, total, audio, vertical=False, progress=lambda f, m: None, cancelled=lambda: False,
           subtitles=None, preview=False):
    """Draw every frame (camera move, overlays, titles, subtitles, grain) and encode with the mixed audio."""
    if preview:
        with _Preview():
            return render(fid, story, plan, total, audio, vertical, progress, cancelled, subtitles, preview=None)
    from PIL import Image
    from .ffmpeg_utils import ffmpeg_bin
    if subtitles is None:
        subtitles = (story.get("mix") or {}).get("subtitles", True)
    d = folder(fid)
    out = (d / "preview.mp4") if preview is None else \
        tools._dir("videos") / f"film_{fid}_{'9x16' if vertical else '16x9'}.mp4"
    tmp = out.with_suffix(".part.mp4")
    size = (VW, VH) if vertical else (W, H)
    cmd = [ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
           "-r", str(FPS), "-i", "-", "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset",
           "ultrafast" if preview is None else "medium", "-crf", "28" if preview is None else "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-movflags", "+faststart", str(tmp)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    shots = [Clip(_clip(fid, p["shot"]["id"]), p["len"]) if _clip(fid, p["shot"]["id"]).exists() else
             Shot(d / "shots" / f"{p['shot']['id']}.png", p["shot"].get("move", "push"), k,
                  f"Shot {k + 1} · {p['shot'].get('who') or 'scene'} — not drawn yet. {p['shot'].get('pic', '')}")
             for k, p in enumerate(plan)]
    grain, vig = _grain(), _vignette()
    black = Image.new("RGB", (W, H), (0, 0, 0))
    n = int(total * FPS)
    t0 = time.time()
    try:
        for f in range(n):
            if cancelled():
                break
            t = f / FPS
            i = next((k for k, p in enumerate(plan) if p["start"] <= t < p["start"] + p["len"]), len(plan) - 1)
            p = plan[i]
            s = p["shot"]
            u = (t - p["start"]) / p["len"]
            img = shots[i].frame(u, t)
            # dissolve into the next shot when asked (montages, time passing)
            if i + 1 < len(plan) and plan[i + 1]["shot"].get("cut") == "dissolve":
                left = p["start"] + p["len"] - t
                if left < DISSOLVE:
                    nxt = shots[i + 1].frame(0, t)
                    img = Image.blend(nxt, img, left / DISSOLVE)
            if s.get("end"):                             # fade to black, then the end card
                img = Image.blend(img, black, min(1, (t - p["start"]) / 2.5))
            elif i == 0:                                 # fade in from black
                img = Image.blend(black, img, min(1, t / 1.5))
            img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, vig)
            img = Image.blend(img, grain[f % 4].convert("RGB"), 0.035)
            if vertical:
                canvas = Image.new("RGBA", size, (0, 0, 0, 255))
                bg = img.resize((int(VH * W / H), VH), Image.BILINEAR).crop((0, 0, VW, VH))
                from PIL import ImageFilter
                bg = bg.resize((VW // 8, VH // 8)).filter(ImageFilter.GaussianBlur(3)).resize((VW, VH))
                canvas.paste(Image.blend(bg, Image.new("RGB", (VW, VH), (0, 0, 0)), 0.45))
                fh = int(VW * 0.75)                      # the middle 4:3 of the shot, as large as the width allows
                fy = int(VH * 0.2)
                crop = img.crop((W // 8, 0, W - W // 8, H))
                canvas.paste(crop.resize((VW, fh), Image.BILINEAR), (0, fy))
                pic_area = (0, fy, VW, fh)
                sub_area = (0, fy + fh, VW, int(VH * 0.14))
                ov_area = (0, fy + fh + int(VH * 0.13), VW, VH - fy - fh - int(VH * 0.15))
                title_area = (0, int(VH * 0.03), VW, fy - int(VH * 0.04))
            else:
                canvas = img.convert("RGBA")
                pic_area = ov_area = title_area = sub_area = (0, 0, W, H)
            local = t - p["start"]
            ov = s.get("overlay")
            if ov:
                a = min(1, max(0, (local - 0.4) / 0.35)) * min(1, max(0, (p["len"] - local) / 0.3))
                _overlay(canvas, ov, story, a, ov_area if vertical and ov != "live" else pic_area, portrait=vertical and ov != "live")
            if s.get("title"):
                a = min(1, max(0, (local - 1.0) / 0.8)) * min(1, max(0, (p["len"] - 0.6 - local) / 0.8))
                _title(canvas, story, a, title_area if vertical else pic_area)
            if s.get("end"):
                a = min(1, max(0, (local - 2.6) / 1.0))
                _title(canvas, story, a, (0, 0) + size, end=True)
            if subtitles:
                line = next((ln for ln in p["lines"] if ln["at"] <= t < ln["at"] + ln["dur"] + 0.2), None)
                if line:
                    _subtitle(canvas, line["text"], sub_area, portrait=vertical)
            proc.stdin.write(canvas.convert("RGB").tobytes())
            if f % 48 == 0:
                el = time.time() - t0
                left = el / max(1, f) * (n - f)
                progress(f / n, f"{'Reel 9:16' if vertical else 'Film 16:9'} · {f // FPS}s of {int(total)}s · about "
                                f"{int(left // 60)} min left")
    finally:
        proc.stdin.close()
        proc.wait()
        for sh in shots:
            if isinstance(sh, Clip):
                sh.close()
    if cancelled():
        tmp.unlink(missing_ok=True)
        return None
    tmp.replace(out)
    return out


def write_srt(plan, path):
    def ts(x):
        h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
        return f"{h:02d}:{m:02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    rows = [ln for p in plan for ln in p["lines"]]
    path.write_text("\n".join(f"{k + 1}\n{ts(ln['at'])} --> {ts(ln['at'] + ln['dur'])}\n{ln['text']}\n"
                              for k, ln in enumerate(rows)), encoding="utf-8")


# ---------- all together ----------
def make(fid, progress=lambda stage, f, m: None, cancelled=lambda: False, formats=("16:9", "9:16"),
         picture_size="full"):
    from .video import Cancelled
    story = load(fid)
    d = folder(fid)
    make_characters(fid, story, lambda f, m: progress("1/4 Pictures", f * 0.05, m), cancelled, size=picture_size)
    if cancelled():
        raise Cancelled()
    make_pictures(fid, story, lambda f, m: progress("1/4 Pictures", 0.05 + f * 0.55, m), cancelled, size=picture_size)
    if cancelled():
        raise Cancelled()
    voices = make_voices(fid, story, lambda f, m: progress("2/4 Hindi voices", 0.6 + f * 0.05, m), cancelled)
    if cancelled():
        raise Cancelled()
    plan, total = timeline(story, voices)
    progress("3/4 Sound", 0.66, "Mixing voices, ambience, effects and music")
    audio = d / "mix.wav"
    mix(plan, total, audio, story.get("mix"))
    write_srt(plan, d / "subtitles_hi.srt")
    out = {"seconds": round(total, 1)}
    share = 0.33 / max(1, len(formats))
    for k, fmt in enumerate(formats):
        v = render(fid, story, plan, total, audio, vertical=fmt == "9:16",
                   progress=lambda f, m, k=k: progress("4/4 Editing the film", 0.67 + (k + f) * share, m),
                   cancelled=cancelled)
        if v is None:
            raise Cancelled()
        out["9x16" if fmt == "9:16" else "16x9"] = f"/media/videos/{v.name}"
    (d / "result.json").write_text(json.dumps(out), encoding="utf-8")
    return out


def preview(fid, progress=lambda stage, f, m: None, cancelled=lambda: False):
    """A quick draft of the edit (half size, 12 fps) with the shots drawn so far — the others show as grey cards.
    Voices are made if needed. Takes a few minutes instead of the full render's half hour."""
    from .video import Cancelled
    story = load(fid)
    d = folder(fid)
    voices = make_voices(fid, story, lambda f, m: progress("Hindi voices", f * 0.3, m), cancelled)
    if cancelled():
        raise Cancelled()
    plan, total = timeline(story, voices)
    progress("Sound", 0.32, "Mixing")
    mix(plan, total, d / "mix_preview.wav", story.get("mix"))
    v = render(fid, story, plan, total, d / "mix_preview.wav", preview=True,
               progress=lambda f, m: progress("Quick preview", 0.35 + f * 0.65, m), cancelled=cancelled)
    if v is None:
        raise Cancelled()
    return {"preview": f"/media/films/{fid}/preview.mp4", "seconds": round(total, 1)}


def set_shot_picture(fid, sid, file_storage):
    """Use your own picture (or a frame from elsewhere) for a shot; it is fitted to 16:9."""
    from PIL import Image
    if not re.fullmatch(r"[\w-]{1,60}", sid or ""):
        raise ValueError("bad shot id")
    im = Image.open(file_storage.stream).convert("RGB")
    tw, th = 1024, 576
    scale = max(tw / im.width, th / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    x, y = (im.width - tw) // 2, (im.height - th) // 2
    out = folder(fid) / "shots"
    out.mkdir(parents=True, exist_ok=True)
    im.crop((x, y, x + tw, y + th)).save(out / f"{sid}.png")


# ---------- talking clips (real lip-sync made on a free cloud GPU, e.g. Kaggle) ----------
TALK_FPS = 25                                  # the frame rate of the talking-video models (InfiniteTalk, LongCat)
TALK_PROMPT = ("A person speaking naturally in Hindi, clear lip movements, expressive face and eyes, natural blinking, "
               "small natural head and hand movements, steady cinematic framing, consistent lighting. ")
NOTEBOOK = ROOT / "scripts" / "kaggle_talking_video.ipynb"


def _clip(fid, sid):
    return folder(fid) / "clips" / f"{sid}.mp4"


def talking_shots(story):
    """Shots where a character speaks on screen: a 'who' and at least one line that is not the narrator's."""
    cast = _cast(story)
    out = []
    for s in story.get("shots", []):
        who = s.get("who")
        if not who or s.get("end") or s.get("overlay") == ["live"]:
            continue
        mine = [n for n, it in enumerate(s.get("lines") or []) if _line(it)[0] != "N"
                and (cast.get(_line(it)[0], {}).get("name", "").lower() in ("", who.lower()))]
        if mine:
            out.append((s, mine))
    return out


def export_talking(fid, progress=lambda stage, f, m: None, cancelled=lambda: False, only=None):
    """A zip for the talking-video notebook: per speaking shot its picture, a voice track exactly as long as the shot
    (the character's lines at their places, silence elsewhere) and a manifest with the frames and prompt."""
    import zipfile
    from .video import Cancelled
    story = load(fid)
    d = folder(fid)
    voices = make_voices(fid, story, lambda f, m: progress("Hindi voices", f * 0.7, m), cancelled)
    if cancelled():
        raise Cancelled()
    plan, total = timeline(story, voices)
    by_id = {p["shot"]["id"]: p for p in plan}
    rows = []
    out = d / "talking_export.zip"
    tmp = out.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for s, mine in talking_shots(story):
            sid = s["id"]
            pic = d / "shots" / f"{sid}.png"
            if (only and sid not in only) or not pic.exists() or sid not in by_id:
                continue
            p = by_id[sid]
            track = np.zeros(int(p["len"] * SR) + 1, np.float32)
            for k, ln in enumerate(p["lines"]):
                if k not in mine:
                    continue
                x = _read(ln["wav"])
                a = int((ln["at"] - p["start"]) * SR)
                x = x[:max(0, len(track) - a)]
                track[a:a + len(x)] += x
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes((np.clip(track, -1, 1) * 32767).astype("<i2").tobytes())
            frames = round(p["len"] * TALK_FPS)
            frames = 4 * math.ceil(max(0, frames - 1) / 4) + 1          # the models want 4n+1 frames
            z.write(pic, f"shots/{sid}.png")
            z.writestr(f"audio/{sid}.wav", buf.getvalue())
            rows.append({"id": sid, "who": s.get("who"), "seconds": round(p["len"], 2), "frames": frames,
                         "image": f"shots/{sid}.png", "audio": f"audio/{sid}.wav",
                         "prompt": TALK_PROMPT + _plain(s.get("pic", ""))[:400]})
            progress("Export", 0.7 + 0.3 * len(rows) / max(1, len(story["shots"])), f"Shot {sid}")
        if not rows:
            raise ValueError("No speaking shot with a picture yet. Make the pictures first.")
        z.writestr("manifest.json", json.dumps({"kind": "talking", "film": fid, "title": story.get("title", fid),
                                                "fps": TALK_FPS,
                                                "shots": rows}, ensure_ascii=False, indent=1))
        if NOTEBOOK.exists():
            z.write(NOTEBOOK, NOTEBOOK.name)
    tmp.replace(out)
    return {"zip": f"/media/films/{fid}/talking_export.zip", "shots": len(rows),
            "minutes": round(sum(r["seconds"] for r in rows) / 60, 1)}


def import_clips(fid, file_storage):
    """Talking clips back from the notebook: a zip of <shot id>.mp4 files, or one <shot id>.mp4. Returns the ids."""
    import shutil
    import tempfile
    import zipfile
    ids = {s["id"] for s in load(fid)["shots"]}
    dest = folder(fid) / "clips"
    dest.mkdir(parents=True, exist_ok=True)
    name = Path(file_storage.filename or "").name
    got = []
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "upload"
        file_storage.save(src)
        if zipfile.is_zipfile(src):
            with zipfile.ZipFile(src) as z:
                for info in z.infolist():
                    stem = Path(info.filename).stem
                    if info.filename.lower().endswith(".mp4") and stem in ids and info.file_size < 2_000_000_000:
                        with z.open(info) as fi, open(dest / f"{stem}.mp4", "wb") as fo:
                            shutil.copyfileobj(fi, fo)
                        got.append(stem)
        elif Path(name).stem in ids and name.lower().endswith(".mp4"):
            shutil.copyfile(src, dest / name)
            got.append(Path(name).stem)
    if not got:
        raise ValueError("No clip matched a shot. Name each clip after its shot, e.g. 05_dm.mp4.")
    return sorted(set(got))


# ---------- action clips (real body and animal movement, Wan 2.2 image-to-video on a free cloud GPU) ----------
ACTION_NOTEBOOK = ROOT / "scripts" / "action_video.ipynb"
ACTION_PROMPT = "3D animated feature film. "
ACTION_KEEP = ("same face, same costume and same colours as in the picture throughout, smooth natural motion, "
               "cinematic lighting")
# (words in the shot's picture text, the movement to ask for) - the first match wins
ACTION_MOVES = [
    (r"\b(throw|throwing|hurl)", "she throws the javelin with full force, her whole body twists, the javelin flies "
                                 "out of the frame, her hair and clothes whip with the motion"),
    (r"\b(fall|falling|falls|collaps)", "falls heavily to the ground, dust and leaves fly up, the camera shakes"),
    (r"\b(leap|leaping|charge|charging|pounce|jump)", "leaps forward powerfully with real muscle movement, paws "
                                                     "stretching, the jungle rushes past, fast dynamic camera"),
    (r"\b(run|runs|running|chase|chasing|sprint)", "runs fast, real running steps, arms swinging, hair and clothes "
                                                   "flowing with every step, the camera tracks beside her"),
    (r"\b(aerial|wide shot|landscape|panorama)", "slow drone flight forward over the scene, leaves and branches sway "
                                                "in the wind, birds fly across, mist drifts, sunlight flickers"),
    (r"\b(tiger|lion|leopard|beast)", "the animal breathes, slowly turns its head and stares at the camera, its tail "
                                      "swings, whiskers twitch, grass moves in the wind"),
    (r"\b(stand|standing|pose|posing|smile)", "she breathes and moves naturally, a slight turn of the head, blinks, "
                                              "her hair and clothes move in the wind, the camera slowly moves in"),
]


def action_line(shot):
    """The movement asked for one shot: its own 'motion' text if it has one, else made from its picture text."""
    if shot.get("motion"):
        return ACTION_PROMPT + str(shot["motion"]).strip() + ", " + ACTION_KEEP
    pic = _plain(str(shot.get("pic", "")))
    move = next((m for pat, m in ACTION_MOVES if re.search(pat, pic.lower())),
                "gentle natural movement, wind in the leaves, the camera slowly moves in")
    return f"{ACTION_PROMPT}{move}. {pic[:300]}. {ACTION_KEEP}"


def action_shots(story, fid=None, redo=False):
    """Shots that get a moving clip from the action notebook: every shot that is not a talking shot (those get
    lip-sync from the talking notebook). Shots that already have a clip are left out unless redo."""
    talk = {s["id"] for s, _ in talking_shots(story)}
    return [s for s in story.get("shots", []) if s["id"] not in talk
            and (redo or fid is None or not _clip(fid, s["id"]).exists())]


def export_action(fid, progress=lambda stage, f, m: None, cancelled=lambda: False, only=None, redo=False):
    """A zip for the action notebook: per action shot its picture, its length and the movement line, plus the
    notebook itself. The clips come back with Import clips (a zip of <shot id>.mp4)."""
    import zipfile
    from .video import Cancelled
    story = load(fid)
    d = folder(fid)
    voices = make_voices(fid, story, lambda f, m: progress("Hindi voices", f * 0.6, m), cancelled)
    if cancelled():
        raise Cancelled()
    plan, _ = timeline(story, voices)
    length = {p["shot"]["id"]: p["len"] for p in plan}
    rows = []
    out = d / "action_export.zip"
    tmp = out.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        todo = action_shots(story, fid, redo=redo or bool(only))
        for k, s in enumerate(todo):
            sid = s["id"]
            pic = d / "shots" / f"{sid}.png"
            if (only and sid not in only) or not pic.exists():
                continue
            z.write(pic, f"shots/{sid}.png")
            rows.append({"id": sid, "seconds": round(length.get(sid, float(s.get("secs", 4))), 2),
                         "image": f"shots/{sid}.png", "prompt": action_line(s)})
            progress("Export", 0.6 + 0.4 * (k + 1) / max(1, len(todo)), f"Shot {sid}")
        if not rows:
            raise ValueError("No action shot without a clip and with a picture. Make the pictures first "
                             "(shots that already have a clip are left out).")
        z.writestr("manifest.json", json.dumps({"kind": "action", "film": fid, "title": story.get("title", fid),
                                                "shots": rows}, ensure_ascii=False, indent=1))
        if ACTION_NOTEBOOK.exists():
            z.write(ACTION_NOTEBOOK, ACTION_NOTEBOOK.name)
    tmp.replace(out)
    return {"zip": f"/media/films/{fid}/action_export.zip", "shots": len(rows), "ids": [r["id"] for r in rows],
            "minutes": round(sum(r["seconds"] for r in rows) / 60, 1)}


def remove_clip(fid, sid):
    if not re.fullmatch(r"[\w-]{1,60}", sid or ""):
        raise ValueError("bad shot id")
    _clip(fid, sid).unlink(missing_ok=True)


class Clip:
    """A talking clip used instead of the still picture: frames read in order from ffmpeg (no camera move, the clip
    has its own life). Before it starts and after it ends, its first/last frame is held."""

    def __init__(self, path, length):
        self.path, self.length = Path(path), length
        self.proc, self.idx, self.last = None, -1, None

    def _open(self):
        from .ffmpeg_utils import ffmpeg_bin
        vf = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
        self.proc = subprocess.Popen([ffmpeg_bin(), "-loglevel", "error", "-i", str(self.path), "-vf", vf, "-f",
                                      "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)

    def frame(self, u, t):
        from PIL import Image
        want = int(max(0.0, u) * self.length * FPS)
        if self.proc is None:
            self._open()
        while self.idx < want:
            raw = self.proc.stdout.read(W * H * 3)
            if len(raw) < W * H * 3:
                break
            self.last = raw
            self.idx += 1
        if self.last is None:
            return Image.new("RGB", (W, H), (0, 0, 0))
        return Image.frombytes("RGB", (W, H), self.last)

    def close(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()

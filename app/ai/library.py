"""Music beds and sound effects composed by the app itself (numpy synthesis), so they are free of
copyright and licence questions — safe for monetised YouTube. Files are made once and cached in
models/library/. Every bed loops seamlessly; the video mixer lowers it under the voice."""
import wave

import numpy as np

from ..config import MODELS_DIR, ROOT

SR = 48000
DIR = MODELS_DIR / "library"
OWN = ROOT / "my_media" / "sounds"   # your own recorded sounds/music: put e.g. roar.mp3 or action.mp3 here
OWN_TYPES = (".wav", ".mp3", ".ogg", ".m4a", ".flac")
VERSION = 2   # bump when the sound design changes, to rebuild cached files

MOODS = {
    "corporate": {"label": "Corporate — bright and positive", "bpm": 100, "templates": ["product", "explainer"]},
    "calm": {"label": "Calm — warm piano and pads", "bpm": 72, "templates": ["inspiration"]},
    "cinematic": {"label": "Cinematic — drums and big strings", "bpm": 84, "templates": ["trailer"]},
    "documentary": {"label": "Documentary — soft strings", "bpm": 64, "templates": ["documentary"]},
    "tech": {"label": "Tech — modern pulsing synth", "bpm": 118, "templates": []},
    "comedy": {"label": "Comedy — playful plucked strings", "bpm": 112, "templates": []},
    "suspense": {"label": "Suspense — dark drums and low strings (cliffhanger)", "bpm": 70, "templates": []},
    "desi_comedy": {"label": "Desi comedy — tabla and playful sitar (Bollywood)", "bpm": 104, "templates": []},
    "desi_calm": {"label": "Desi calm — tanpura drone and bansuri flute", "bpm": 66, "templates": []},
    "desi_epic": {"label": "Desi epic — dhol, low strings and shehnai (cliffhanger)", "bpm": 76, "templates": []},
    "thriller": {"label": "Hard suspense — pounding low hits, ticking pulse, tense high strings (danger)", "bpm": 120,
                 "templates": []},
    "action": {"label": "Action — fast war drums, driving strings and brass hits (chase, fight)", "bpm": 140,
               "templates": []},
}
SFX = {
    "whoosh": "Whoosh (slide change)",
    "rise": "Rising swell (before a reveal)",
    "impact": "Deep impact (title hit)",
    "chime": "Soft chime (new point)",
    "click": "Click (UI)",
    "forest": "Forest ambience — wind and birds (20 s, loops)",
    "birds": "Birds chirping",
    "river": "River flowing (20 s, loops)",
    "notify": "Phone notification",
    "send": "Message sent",
    "buzz": "Phone vibrating",
    "typing": "Typing on a phone",
    "sting": "Dramatic orchestral sting",
    "pop": "Comedy pop (reaction)",
    "jungle": "Dangerous jungle — deep wind, insects, distant calls (20 s, loops)",
    "wind": "Strong wind gusts (20 s, loops)",
    "roar": "Tiger roar",
    "growl": "Low tiger growl",
    "heartbeat": "Heartbeat (tension)",
}

# chord progressions as MIDI notes (root position triads / sevenths)
PROGRESSIONS = {
    "corporate": [[48, 52, 55, 60], [43, 50, 55, 59], [45, 52, 57, 60], [41, 48, 53, 57]],      # C G Am F
    "calm": [[41, 48, 52, 57], [45, 52, 55, 60], [38, 50, 53, 57], [46, 50, 53, 57]],           # Fmaj7 Am7 Dm7 Bbmaj7
    "cinematic": [[38, 50, 53, 57], [34, 46, 50, 53], [41, 48, 53, 57], [36, 48, 52, 55]],      # Dm Bb F C
    "documentary": [[45, 52, 57, 60], [41, 48, 53, 57], [36, 48, 52, 55], [43, 50, 55, 59]],    # Am F C G
    "tech": [[40, 52, 55, 59], [36, 48, 52, 55], [43, 50, 55, 59], [38, 50, 54, 57]],           # Em C G D
    "comedy": [[48, 52, 55, 60], [45, 48, 52, 57], [41, 45, 48, 53], [43, 47, 50, 55]],         # C Am F G
    "suspense": [[38, 50, 53, 56], [37, 49, 53, 56], [35, 47, 50, 53], [36, 48, 51, 55]],       # dark, chromatic
    "thriller": [[38, 50, 53, 56], [38, 50, 53, 56], [37, 49, 52, 56], [36, 48, 51, 55]],      # dark, falling
    "action": [[38, 50, 53, 57], [38, 50, 53, 57], [34, 46, 50, 53], [36, 48, 52, 55]],         # Dm Dm Bb C
}


def _hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _t(dur):
    return np.arange(int(dur * SR)) / SR


def _adsr(n, a=0.01, d=0.1, s=0.7, r=0.2):
    env = np.full(n, s, dtype=np.float32)
    a, d, r = int(a * SR), int(d * SR), int(r * SR)
    a, d = min(a, n), min(d, max(0, n - a))
    env[:a] = np.linspace(0, 1, a, endpoint=False)
    env[a:a + d] = np.linspace(1, s, d, endpoint=False)
    if r:
        env[-min(r, n):] *= np.linspace(1, 0, min(r, n))
    return env


def _pad(m, dur):
    t = _t(dur)
    f = _hz(m)
    x = sum(np.sin(2 * np.pi * f * k * (1 + dt) * t) / k ** 1.3
            for k in (1, 2, 3, 4) for dt in (-0.003, 0.003))
    return (x * _adsr(len(t), a=min(1.2, dur / 3), d=0.3, s=0.8, r=min(1.5, dur / 3)) * 0.12).astype(np.float32)


def _piano(m, dur, vel=1.0):
    t = _t(dur)
    f = _hz(m)
    x = sum(np.sin(2 * np.pi * f * k * t) * (0.6 ** (k - 1)) * np.exp(-t * (1.2 + k * 0.8)) for k in range(1, 7))
    return (x * _adsr(len(t), a=0.004, d=0.05, s=1.0, r=0.15) * 0.22 * vel).astype(np.float32)


def _pluck(m, dur, vel=1.0):
    t = _t(dur)
    f = _hz(m)
    x = sum(np.sign(np.sin(2 * np.pi * f * k * t)) * (0.5 ** k) for k in (1, 2)) * np.exp(-t * 9)
    return (x * 0.10 * vel).astype(np.float32)


def _bass(m, dur):
    t = _t(dur)
    f = _hz(m - 12)
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
    return (x * _adsr(len(t), a=0.01, d=0.2, s=0.6, r=0.1) * 0.22).astype(np.float32)


def _kick(level=0.5):
    t = _t(0.35)
    f = 45 + 80 * np.exp(-t * 18)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * level).astype(np.float32)


def _hat(rng, level=0.06):
    n = rng.standard_normal(int(0.05 * SR)).astype(np.float32)
    n = np.diff(n, prepend=0)          # crude high-pass
    return n * np.exp(-_t(0.05) * 70) * level


def _timpani(level=0.45):
    t = _t(1.6)
    x = np.sin(2 * np.pi * 73 * t) + 0.4 * np.sin(2 * np.pi * 110 * t)
    return (x * np.exp(-t * 3) * level).astype(np.float32)


def _add(buf, x, at):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    buf[i:j] += x[: j - i]


def _reverb(x, mix=0.25):
    out = x.copy()
    for ms, g in ((47, 0.35), (83, 0.28), (131, 0.22), (197, 0.16), (271, 0.11)):
        d = int(ms / 1000 * SR)
        out[d:] += x[:-d] * g * mix * 3
    return out


# ---------- Indian instruments (synthesised): sitar, tabla, tanpura, bansuri, dhol ----------
SA = 50                                                    # Sa = D3 (MIDI) — a comfortable tonic
KHAMAJ = [0, 2, 4, 5, 7, 9, 10, 12]                       # playful (Khamaj thaat)
YAMAN = [0, 2, 4, 6, 7, 9, 11, 12]                        # calm, devotional (Yaman)
BHAIRAVI = [0, 1, 3, 5, 7, 8, 10, 12]                     # dark, dramatic


def _ks(freq, dur, bright=0.5, rng=None):
    """Karplus-Strong plucked string, with a little 'jawari' buzz: sitar-like."""
    rng = rng or np.random.default_rng(1)
    n = int(dur * SR)
    p = max(2, int(SR / freq))
    buf = rng.uniform(-1, 1, p).astype(np.float32)
    out = np.empty(n, dtype=np.float32)
    for i in range(n):
        j = i % p
        out[i] = buf[j]
        buf[j] = 0.5 * (buf[j] + buf[(j + 1) % p]) * (0.996 + 0.003 * bright)
    out = np.tanh(out * 2.2) * 0.6 + out * 0.4               # buzz of the curved bridge
    return out * np.exp(-_t(dur) * 1.2)


def _sitar(m, dur, vel=1.0, rng=None):
    x = _ks(_hz(m), dur, rng=rng)
    x += 0.25 * _ks(_hz(m + 12), dur, bright=0.9, rng=rng)   # sympathetic strings
    return (x * 0.22 * vel).astype(np.float32)


def _tabla(bol, rng):
    """One stroke: 'na' / 'tin' (right drum), 'ge' (left drum, pitch bends up), 'dha' (both), 'ka' (slap)."""
    out = np.zeros(int(0.6 * SR), dtype=np.float32)
    t = _t(0.6)
    if bol in ("na", "tin", "dha", "ti"):
        f = 560 if bol != "tin" else 620
        x = sum(np.sin(2 * np.pi * f * h * t) * a for h, a in ((1, 1), (2.0, 0.5), (3.0, 0.3), (4.1, 0.15)))
        x *= np.exp(-t * (14 if bol == "ti" else 7))
        x[:200] += rng.standard_normal(200) * 0.3 * np.linspace(1, 0, 200)
        out += (x * 0.35).astype(np.float32)
    if bol in ("ge", "dha"):
        f = 85 + 40 * (1 - np.exp(-t * 6))                     # the bayan's famous rising "ge"
        out += (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4) * 0.6).astype(np.float32)
    if bol == "ka":
        n = int(0.05 * SR)
        out[:n] += rng.standard_normal(n).astype(np.float32) * np.exp(-_t(0.05) * 90) * 0.4
    return out


KEHERWA = ["dha", "ge", "na", "ti", "na", "ka", "dhin", "na"]   # the 8-beat rhythm of countless film songs


def _tanpura(dur):
    """Tanpura drone: Pa, Sa', Sa', Sa plucked in a slow cycle, rich and shimmering."""
    x = np.zeros(int(dur * SR), dtype=np.float32)
    notes = [SA - 5, SA + 12, SA + 12, SA]
    step = 1.1
    k = 0
    while k * step < dur:
        m = notes[k % 4]
        t = _t(min(4.5, dur - k * step))
        f = _hz(m)
        tone = sum(np.sin(2 * np.pi * f * h * t * (1 + 0.0007 * np.sin(2 * np.pi * 0.3 * t))) * 0.7 ** h
                   for h in range(1, 9))
        _add(x, (tone * np.exp(-t * 0.5) * 0.05).astype(np.float32), k * step)
        k += 1
    return x


def _bansuri(m, dur, vel=1.0):
    t = _t(dur)
    f = _hz(m) * (1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t * 2))   # vibrato grows in
    breath = np.random.default_rng(int(m)).standard_normal(len(t)).astype(np.float32) * 0.04
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.18 * np.sin(4 * np.pi * np.cumsum(f) / SR) + breath
    return (x * _adsr(len(t), a=0.12, d=0.1, s=0.85, r=0.3) * 0.16 * vel).astype(np.float32)


def _dhol(level=0.6):
    t = _t(0.8)
    f = 60 + 40 * np.exp(-t * 20)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5) * level).astype(np.float32)


def _compose_desi(mood, bars, seed):
    spec = MOODS[mood]
    beat = 60 / spec["bpm"]
    bar = beat * 4
    length = bars * bar
    tail = 3.0
    L = np.zeros(int((length + tail) * SR), dtype=np.float32)
    R = np.zeros_like(L)
    rng = np.random.default_rng(seed)
    drone = _tanpura(length + tail)
    _add(L, drone * (1.0 if mood != "desi_epic" else 0.6), 0)
    _add(R, drone * (1.0 if mood != "desi_epic" else 0.6), 0.015)
    if mood == "desi_comedy":
        for b in range(bars):
            t0 = b * bar
            for k, bol in enumerate(KEHERWA):              # 8 strokes per bar (8th notes)
                x = _tabla("dha" if bol == "dhin" else bol, rng) * (1.0 if k in (0, 6) else 0.8)
                _add(L, x, t0 + k * beat / 2)
                _add(R, x * 0.9, t0 + k * beat / 2 + 0.003)
            phrase = [[0, 2, 4, 5, 7, 5, 4, 2], [4, 5, 7, 9, 10, 9, 7, 5], [7, 9, 10, 12, 10, 9, 7, 4],
                      [5, 4, 2, 0, 2, 4, 0, 0]][b % 4]
            for k, deg in enumerate(phrase):              # sitar melody, skipping and cheeky
                if k % 2 == 1 and b % 2 == 0:
                    continue
                x = _sitar(SA + 12 + deg, beat * 0.9, 0.9, rng)
                _add(L, x * 0.9, t0 + k * beat / 2)
                _add(R, x, t0 + k * beat / 2 + 0.008)
    elif mood == "desi_calm":
        line = [0, 2, 4, 6, 7, 6, 4, 2, 4, 7, 9, 7, 6, 4, 2, 0]
        for b in range(bars):
            t0 = b * bar
            if b % 2 == 0:
                deg = YAMAN[line[(b // 2) % len(line)] % 8] if line[(b // 2) % len(line)] < 8 else line[(b // 2)]
                for k, d in enumerate((deg, YAMAN[(YAMAN.index(deg) + 1) % 8] if deg in YAMAN else deg)):
                    x = _bansuri(SA + 12 + d, bar * 0.9, 0.9)
                    _add(L, x, t0 + k * bar)
                    _add(R, x * 0.85, t0 + k * bar + 0.01)
            if b % 4 == 0:
                x = _sitar(SA + 12, bar * 1.5, 0.6, rng)
                _add(L, x, t0)
                _add(R, x, t0 + 0.006)
    else:                                                   # desi_epic: dhol heartbeat, low strings, shehnai-like call
        for b in range(bars):
            t0 = b * bar
            for k in (0, 0.5, 2, 2.75, 3.25):
                _add(L, _dhol(0.55 if k in (0, 2) else 0.35), t0 + k * beat)
                _add(R, _dhol(0.55 if k in (0, 2) else 0.35), t0 + k * beat)
            low = _pad(SA - 12 + (0 if b % 4 < 2 else 1), bar + 0.6) * 2.2
            _add(L, low, t0)
            _add(R, low, t0 + 0.01)
            if b % 4 == 2:
                for k, d in enumerate((7, 8, 7, 5, 3, 1, 0)):
                    x = _bansuri(SA + 12 + d, beat * 0.7, 1.1)
                    x = np.tanh(x * 3) * 0.12                   # reedy, shehnai-like
                    _add(L, x, t0 + k * beat * 0.5)
                    _add(R, x, t0 + k * beat * 0.5)
    L, R = _reverb(L, 0.35), _reverb(R, 0.35)
    n = int(length * SR)
    t = int(tail * SR)
    L[:t] += L[n:n + t]
    R[:t] += R[n:n + t]
    out = np.stack([L[:n], R[:n]], axis=1)
    return out / (np.max(np.abs(out)) + 1e-9) * 0.7


def compose(mood, bars=16, seed=7):
    """Return a seamless stereo loop (float32 array, shape (n, 2)) for `mood`."""
    if mood.startswith("desi_"):
        return _compose_desi(mood, bars, seed)
    spec = MOODS[mood]
    beat = 60 / spec["bpm"]
    bar = beat * 4
    length = bars * bar
    tail = 3.0
    L = np.zeros(int((length + tail) * SR), dtype=np.float32)
    R = np.zeros_like(L)
    rng = np.random.default_rng(seed)
    prog = PROGRESSIONS[mood]
    for b in range(bars):
        chord = prog[b % len(prog)]
        t0 = b * bar
        pad = sum(_pad(m, bar + 0.6) for m in chord[1:])
        _add(L, pad, t0)
        _add(R, pad, t0 + 0.012)                    # small offset = width
        if mood in ("corporate", "tech", "cinematic", "calm"):
            bs = _bass(chord[0], bar if mood != "tech" else beat * 2)
            _add(L, bs, t0)
            _add(R, bs, t0)
            if mood == "tech":
                _add(L, bs, t0 + 2 * beat)
                _add(R, bs, t0 + 2 * beat)
        if mood == "corporate":
            for k in range(8):                       # 8th-note arpeggio
                m = chord[1:][k % 3] + 12
                x = _pluck(m, beat, 0.8 + 0.2 * (k % 2 == 0))
                _add(L if k % 2 else R, x, t0 + k * beat / 2)
            for k in range(4):
                _add(L, _kick(0.35), t0 + k * beat)
                _add(R, _kick(0.35), t0 + k * beat)
                h = _hat(rng)
                _add(L, h, t0 + k * beat + beat / 2)
                _add(R, h * 0.8, t0 + k * beat + beat / 2)
        elif mood == "tech":
            for k in range(16):                      # 16th-note arpeggio
                m = chord[1:][k % 3] + 12 + (12 if k % 8 == 7 else 0)
                x = _pluck(m, beat / 2, 0.7)
                _add(L if k % 2 else R, x, t0 + k * beat / 4)
            for k in range(4):
                _add(L, _kick(0.4), t0 + k * beat)
                _add(R, _kick(0.4), t0 + k * beat)
            for k in range(8):
                h = _hat(rng, 0.05)
                _add(L, h, t0 + k * beat / 2 + beat / 4)
                _add(R, h, t0 + k * beat / 2 + beat / 4)
        elif mood == "calm":
            for k, m in enumerate([chord[1], chord[2], chord[3], chord[2]]):
                x = _piano(m + 12, beat * 2.5, 0.9 if k == 0 else 0.7)
                _add(L, x, t0 + k * beat)
                _add(R, x * 0.9, t0 + k * beat + 0.006)
        elif mood == "documentary":
            if b % 2 == 0:
                x = _piano(chord[3] + 12, bar * 1.5, 0.6)
                _add(L, x, t0 + beat)
                _add(R, x, t0 + beat + 0.008)
        elif mood == "comedy":                       # bouncy pizzicato: bass on 1 and 3, chord stabs off-beat
            for k in range(4):
                _add(L, _bass(chord[0] + (7 if k % 2 else 0), beat * 0.6), t0 + k * beat)
                _add(R, _bass(chord[0] + (7 if k % 2 else 0), beat * 0.6), t0 + k * beat)
                for m in chord[1:]:
                    x = _pluck(m + 12, beat * 0.5, 0.6)
                    _add(L, x, t0 + k * beat + beat / 2)
                    _add(R, x * 0.8, t0 + k * beat + beat / 2 + 0.004)
            if b % 2 == 1:                           # a little skipping melody
                for k, m in enumerate((chord[3] + 12, chord[2] + 12, chord[3] + 14, chord[3] + 12)):
                    _add(L, _pluck(m, beat * 0.4, 0.9), t0 + k * beat * 0.5)
                    _add(R, _pluck(m, beat * 0.4, 0.9), t0 + k * beat * 0.5)
        elif mood == "suspense":                     # low drone, slow heartbeat drums, rising strings
            drone = _pad(chord[0] - 12, bar + 0.6) * 1.8
            _add(L, drone, t0)
            _add(R, drone, t0 + 0.01)
            for k in (0, 0.35):
                _add(L, _timpani(0.35), t0 + k * beat)
                _add(R, _timpani(0.35), t0 + k * beat)
            if b % 4 == 3:
                for k in range(8):
                    _add(L, _timpani(0.2 + 0.03 * k), t0 + 2 * beat + k * beat / 4)
                    _add(R, _timpani(0.2 + 0.03 * k), t0 + 2 * beat + k * beat / 4)
        elif mood == "thriller":                     # braam hits, ticking 16ths, 8th-note low pulse, tremolo strings
            if b % 2 == 0:
                t = _t(bar * 2)
                f = _hz(chord[0] - 12)
                braam = sum(np.sin(2 * np.pi * f * k * (1 + dt) * t) / k for k in range(1, 9) for dt in (-0.004, 0.004))
                braam *= np.exp(-t * 0.9) * np.minimum(1, t * 30) * 0.16
                _add(L, braam.astype(np.float32), t0)
                _add(R, braam.astype(np.float32), t0 + 0.008)
                _add(L, _timpani(0.6), t0)
                _add(R, _timpani(0.6), t0)
            for k in range(8):
                x = _bass(chord[0], beat * 0.45) * (1.6 if k % 2 == 0 else 1.1)
                _add(L, x, t0 + k * beat / 2)
                _add(R, x, t0 + k * beat / 2)
            for k in range(16):
                h = _hat(rng, 0.07 if k % 4 == 0 else 0.035)
                _add(L if k % 2 else R, h, t0 + k * beat / 4)
            for k in (0, 1):
                _add(L, _kick(0.55), t0 + k * beat * 2)
                _add(L, _kick(0.4), t0 + k * beat * 2 + beat * 0.3)
                _add(R, _kick(0.55), t0 + k * beat * 2)
                _add(R, _kick(0.4), t0 + k * beat * 2 + beat * 0.3)
            t = _t(bar)
            trem = (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 12 * t))) * 0.5
            hi = sum(_pad(m + 24, bar) for m in chord[2:]) * trem.astype(np.float32) * 1.4
            _add(L, hi, t0)
            _add(R, hi, t0 + 0.006)
            if b % 4 == 3:                           # rising sweep into the next phrase
                t = _t(bar)
                sw = np.sin(2 * np.pi * np.cumsum(200 * 2 ** (t / bar * 2)) / SR) * (t / bar) ** 2 * 0.12
                _add(L, sw.astype(np.float32), t0)
                _add(R, sw.astype(np.float32), t0)
        elif mood == "action":                       # war drums on every beat, 16th-note string ostinato, brass hits
            for k in range(4):
                _add(L, _dhol(0.7), t0 + k * beat)
                _add(R, _dhol(0.7), t0 + k * beat + 0.004)
                _add(L, _kick(0.5), t0 + k * beat + beat * 0.75)
                _add(R, _kick(0.5), t0 + k * beat + beat * 0.75)
            for k in range(8):
                h = _hat(rng, 0.09)
                _add(L if k % 2 else R, h, t0 + k * beat / 2 + beat / 4)
            for k in range(16):
                m = chord[0] + 12 + (0, 0, 7, 0, 12, 0, 7, 3)[k % 8]
                x = _pluck(m, beat / 3, 0.9 if k % 4 == 0 else 0.65)
                _add(L if k % 2 else R, x, t0 + k * beat / 4)
            brass = sum(_pad(m, beat * 1.2) for m in chord[1:]) * 1.6
            _add(L, brass, t0)
            _add(R, brass, t0 + 0.01)
            if b % 4 == 3:                           # timpani roll into the next phrase
                for k in range(8):
                    _add(L, _timpani(0.25 + 0.04 * k), t0 + 2 * beat + k * beat / 4)
                    _add(R, _timpani(0.25 + 0.04 * k), t0 + 2 * beat + k * beat / 4)
        elif mood == "cinematic":
            _add(L, _timpani(), t0)
            _add(R, _timpani(), t0)
            if b % 4 == 3:
                for k in range(4):
                    _add(L, _timpani(0.25), t0 + 2 * beat + k * beat / 2)
                    _add(R, _timpani(0.25), t0 + 2 * beat + k * beat / 2)
            drone = _pad(chord[0] - 12, bar + 0.6) * 1.4
            _add(L, drone, t0)
            _add(R, drone, t0)
    L, R = _reverb(L), _reverb(R)
    n = int(length * SR)
    t = int(tail * SR)
    L[:t] += L[n:n + t]                              # wrap the tail: seamless loop
    R[:t] += R[n:n + t]
    out = np.stack([L[:n], R[:n]], axis=1)
    return out / (np.max(np.abs(out)) + 1e-9) * 0.7


def _bird(rng):
    """One short bird call: a few fast up-down chirps."""
    out = []
    base = rng.uniform(2800, 4200)
    for _ in range(int(rng.integers(2, 5))):
        d = rng.uniform(0.05, 0.11)
        t = _t(d)
        f = base * (1 + 0.25 * np.sin(np.pi * t / d)) * rng.uniform(0.9, 1.1)
        out.append(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) ** 2)
        out.append(np.zeros(int(rng.uniform(0.02, 0.06) * SR)))
    return (np.concatenate(out) * 0.6).astype(np.float32)


def _lowpass(x, k):
    """One-pole low-pass; k may be a number or an array (a moving cut-off)."""
    k = np.broadcast_to(np.asarray(k, dtype=np.float32), x.shape)
    y = np.zeros_like(x)
    a = 0.0
    for i in range(len(x)):
        a += k[i] * (x[i] - a)
        y[i] = a
    return y


def _looped(y):
    """Cross-fade the end into the start so a long ambience loops without a click."""
    fade = int(0.5 * SR)
    y = y.copy()
    y[:fade] = y[:fade] * np.linspace(0, 1, fade) + y[-fade:] * np.linspace(1, 0, fade)
    return y[: len(y) - fade]


def _formants(x, curve, frame=1024, hop=256):
    """Shape a sound through a moving mouth: curve(time) gives [(centre Hz, width Hz, gain), ...] per frame."""
    win = np.hanning(frame).astype(np.float32)
    f = np.fft.rfftfreq(frame, 1 / SR)
    pad = np.concatenate([np.zeros(frame, np.float32), x, np.zeros(frame, np.float32)])
    out = np.zeros(len(pad), np.float32)
    norm = np.zeros(len(pad), np.float32)
    for i in range(0, len(pad) - frame, hop):
        env = 0.04 + sum(g * np.exp(-((f - c) / w) ** 2) for c, w, g in curve(max(0, i - frame) / SR))
        out[i:i + frame] += np.fft.irfft(np.fft.rfft(pad[i:i + frame] * win) * env, frame) * win
        norm[i:i + frame] += win ** 2
    return (out / np.maximum(norm, 1e-3))[frame:frame + len(x)]


def _roar(rng, d, f0, f1, rough):
    """A big-cat roar: a rough, chaotic throat voice (with a lower 'growl' undertone) through a wide-open mouth
    that opens, holds and closes ('a-aaa-uungh'), driven hard for grit, with a jungle echo. Most of its energy is
    in the 150 Hz - 3 kHz range, so it is heard on laptop speakers too."""
    t = _t(d)
    up = np.clip(t / (d * 0.28), 0, 1)
    shape = (np.sin(np.pi * up / 2) ** 1.5 * np.exp(-np.maximum(t - d * 0.45, 0) * 3.2 / d)).astype(np.float32)
    wob = np.cumsum(rng.standard_normal(len(t))) / np.sqrt(SR) * 18                # slow pitch wander
    f = f0 + (f1 - f0) * np.sin(np.pi * np.clip(t / (d * 0.8), 0, 1)) ** 0.6 + wob
    f *= 1 + 0.04 * _lowpass(rng.standard_normal(len(t)).astype(np.float32), 0.02)    # jitter: the throat is rough
    ph = 2 * np.pi * np.cumsum(f) / SR
    top = int(4000 / max(f1, 1))
    voice = sum(np.sin(k * ph + rng.uniform(0, 6)) / k ** 0.7 for k in range(1, top))
    voice += rough * 0.8 * sum(np.sin((k - 0.5) * ph) / k for k in range(1, top // 2))   # sub-harmonics: growl
    flutter = _lowpass(rng.standard_normal(len(t)).astype(np.float32), 0.004)
    voice *= 1 + rough * 1.5 * flutter / (np.max(np.abs(flutter)) + 1e-9)               # shaky, rattling amplitude
    breath = rng.standard_normal(len(t)).astype(np.float32) * (0.35 + 0.65 * shape)
    src = (voice / (np.max(np.abs(voice)) + 1e-9) + 0.45 * breath / 4).astype(np.float32)

    def mouth(at):
        o = float(np.interp(at, t[::480], shape[::480])) if len(t) else 0.0           # mouth opens with the roar
        return [(260 + 420 * o, 160, 1.0), (750 + 550 * o, 260, 0.9), (1600 + 600 * o, 420, 0.45), (2800, 600, 0.2)]
    x = _formants(src, mouth) * shape
    x = x / (np.max(np.abs(x)) + 1e-9)
    x = np.tanh(x * 3.0)                                                           # driven hard: grit and power
    chest = np.sin(2 * np.pi * np.cumsum(f * 0.5) / SR) * shape * 0.25               # body under it (headphones)
    return _reverb((x + chest).astype(np.float32), 0.35)


def sfx(name):
    """Return a mono float32 sound effect."""
    rng = np.random.default_rng(3)
    if name == "whoosh":
        d = 0.7
        t = _t(d)
        noise = rng.standard_normal(len(t)).astype(np.float32)
        # moving band-pass by mixing two crude low-pass states driven by a sweep
        y = np.zeros_like(noise)
        a = 0.0
        cutoff = 0.02 + 0.25 * np.sin(np.pi * t / d) ** 2
        for i in range(len(noise)):
            a += cutoff[i] * (noise[i] - a)
            y[i] = a
        env = np.sin(np.pi * t / d) ** 1.5
        x = y * env
    elif name == "rise":
        d = 2.0
        t = _t(d)
        f = 180 * 2 ** (t / d * 2)
        x = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.3 * rng.standard_normal(len(t))) * (t / d) ** 2
    elif name == "impact":
        d = 1.8
        t = _t(d)
        f = 40 + 60 * np.exp(-t * 10)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.5) + 0.4 * rng.standard_normal(len(t)) * np.exp(-t * 25)
    elif name == "chime":
        d = 1.6
        t = _t(d)
        x = sum(np.sin(2 * np.pi * 1046.5 * k * t) * np.exp(-t * (2 + k)) / k for k in (1, 2.76, 5.4))
    elif name == "click":
        d = 0.06
        t = _t(d)
        x = np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 120)
    elif name in ("forest", "river"):
        d = 20.0
        n = int(d * SR)
        w = rng.standard_normal(n).astype(np.float32)
        k = 0.004 if name == "forest" else 0.08          # wind: very low; river: brighter rush
        y = np.zeros(n, dtype=np.float32)
        a = 0.0
        for i in range(n):
            a += k * (w[i] - a)
            y[i] = a
        y /= np.max(np.abs(y)) + 1e-9
        t = _t(d)
        y *= 0.55 + 0.45 * np.sin(2 * np.pi * t / d * (2 if name == "forest" else 5)) ** 2
        if name == "river":                              # bubbling: short random bright bursts
            for at in rng.uniform(0, d - 0.1, 140):
                b = np.sin(2 * np.pi * rng.uniform(700, 1400) * _t(0.05)) * np.exp(-_t(0.05) * 80)
                _add(y, (b * 0.25).astype(np.float32), at)
        else:
            for at in rng.uniform(0, d - 1, 26):         # birds over the wind
                _add(y, _bird(rng) * 0.5, at)
        fade = int(0.5 * SR)                             # seamless loop
        y[:fade] = y[:fade] * np.linspace(0, 1, fade) + y[-fade:] * np.linspace(1, 0, fade)
        x = y[: n - fade]
    elif name == "birds":
        d = 4.0
        x = np.zeros(int(d * SR), dtype=np.float32)
        for at in (0.1, 0.5, 0.75, 1.6, 2.2, 2.45, 3.1):
            _add(x, _bird(rng), at)
    elif name == "notify":
        d = 0.6
        x = np.zeros(int(d * SR), dtype=np.float32)
        for at, f in ((0, 1318.5), (0.12, 1760.0)):
            tt = _t(0.4)
            _add(x, (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 9), at)
    elif name == "send":
        d = 0.35
        t = _t(d)
        f = 600 * 2 ** (t / d * 1.6)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) ** 2
    elif name == "buzz":
        d = 1.0
        t = _t(d)
        x = np.sign(np.sin(2 * np.pi * 160 * t)) * 0.5 * ((t % 0.5) < 0.32) * (np.sin(2 * np.pi * 3 * t) ** 2 + 0.3)
    elif name == "typing":
        d = 2.0
        x = np.zeros(int(d * SR), dtype=np.float32)
        tt = _t(0.03)
        for at in np.cumsum(rng.uniform(0.09, 0.2, 14)):
            if at < d - 0.05:
                _add(x, (np.sin(2 * np.pi * rng.uniform(2500, 3500) * tt) * np.exp(-tt * 200)).astype(np.float32), at)
    elif name == "sting":
        d = 3.0
        t = _t(d)
        x = np.zeros(len(t), dtype=np.float32)
        for m in (38, 50, 53, 57, 62):                    # loud minor chord hit, brass-like
            f = _hz(m)
            x += sum(np.sin(2 * np.pi * f * k * t) * 0.6 ** k for k in range(1, 6)) * np.exp(-t * 1.2)
        x = x * np.minimum(1, t * 40) + np.concatenate([_timpani(1.0), np.zeros(len(t) - len(_timpani()))])
    elif name == "roar":
        x = _roar(rng, 2.8, 120, 260, 0.55)
        x = np.concatenate([x, np.zeros(int(0.9 * SR), np.float32)])
        x = x + 0.3 * np.concatenate([np.zeros(int(0.16 * SR), np.float32), x[: -int(0.16 * SR)]])    # jungle echo
    elif name == "growl":
        x = _roar(rng, 1.8, 75, 110, 0.9)
    elif name == "heartbeat":
        d = 2.4
        x = np.zeros(int(d * SR), dtype=np.float32)
        tt = _t(0.25)
        beat = (np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 18)).astype(np.float32)
        for at in (0.0, 0.22, 1.2, 1.42):
            _add(x, beat * (1 if at in (0.0, 1.2) else 0.7), at)
    elif name == "wind":
        d = 20.0
        n = int(d * SR)
        t = _t(d)
        gust = 0.35 + 0.65 * np.clip(np.sin(2 * np.pi * t / 7) * 0.6 + np.sin(2 * np.pi * t / 2.9 + 1) * 0.4, 0, 1) ** 1.5
        y = _lowpass(rng.standard_normal(n).astype(np.float32), 0.006 + 0.03 * gust)    # brighter when it gusts
        y /= np.max(np.abs(y)) + 1e-9
        whistle = np.sin(2 * np.pi * np.cumsum(520 + 160 * gust) / SR) * 0.06 * gust ** 2
        x = _looped((y * gust + whistle).astype(np.float32))
    elif name == "jungle":
        d = 20.0
        n = int(d * SR)
        t = _t(d)
        wind = _lowpass(rng.standard_normal(n).astype(np.float32), 0.003)
        wind /= np.max(np.abs(wind)) + 1e-9
        y = wind * (0.6 + 0.4 * np.sin(2 * np.pi * t / 10) ** 2)
        y += 0.10 * np.sin(2 * np.pi * 49 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 5))   # low danger drone
        cic = np.sin(2 * np.pi * 4700 * t) * (np.sin(2 * np.pi * 38 * t) > 0.3)            # cicadas, in waves
        y += 0.05 * cic * np.clip(np.sin(2 * np.pi * t / 6.5), 0, 1)
        for at in rng.uniform(0, d - 0.5, 60):                                           # crickets
            tt = _t(0.12)
            _add(y, (np.sin(2 * np.pi * 4200 * tt) * (np.sin(2 * np.pi * 60 * tt) > 0) * 0.05).astype(np.float32), at)
        for at in rng.uniform(0, d - 1.5, 7):                                            # distant calls
            tt = _t(rng.uniform(0.6, 1.1))
            f = rng.uniform(380, 650) * (1 + 0.3 * np.sin(np.pi * tt / tt[-1]))
            call = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / tt[-1]) ** 2
            _add(y, (call * 0.12).astype(np.float32), at)
        for at in rng.uniform(0, d - 1, 8):
            _add(y, _bird(rng) * 0.15, at)
        x = _looped(y.astype(np.float32))
    elif name == "pop":
        d = 0.25
        t = _t(d)
        f = 300 + 900 * np.exp(-t * 30)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 18)
    else:
        raise KeyError(name)
    x = x.astype(np.float32)
    return x / (np.max(np.abs(x)) + 1e-9) * 0.8


def _write(path, data):
    data = np.clip(data, -1, 1)
    pcm = (data * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if data.ndim == 1 else data.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def own_folder():
    """Make my_media/sounds with a short guide: a file named like a sound or a music mood replaces the app's own."""
    OWN.mkdir(parents=True, exist_ok=True)
    guide = OWN / "README.txt"
    if not guide.exists():
        guide.write_text(
            "Put your own sound files here to replace the app's own sounds and music in films.\n"
            "Name the file exactly like the sound or the music mood, e.g. roar.mp3, jungle.mp3, wind.mp3,\n"
            "growl.mp3, heartbeat.wav, impact.wav, thriller.mp3, action.mp3, desi_epic.mp3.\n"
            "Types: " + ", ".join(OWN_TYPES) + "\n"
            "Use only sounds you are allowed to use (e.g. free-licence sound sites), so your video stays safe.\n\n"
            "Sounds: " + ", ".join(SFX) + "\nMusic moods: " + ", ".join(MOODS) + "\n", encoding="utf-8")
    return OWN


def _own(name, channels):
    """Your own file for this sound or mood (converted once to a 48 kHz WAV), or None."""
    src = next((OWN / f"{name}{e}" for e in OWN_TYPES if (OWN / f"{name}{e}").is_file()), None)
    if src is None:
        return None
    import subprocess
    from ..ffmpeg_utils import ffmpeg_bin
    DIR.mkdir(parents=True, exist_ok=True)
    out = DIR / f"own_{name}_{int(src.stat().st_mtime)}_{src.stat().st_size}.wav"
    if not out.exists():
        tmp = out.with_suffix(".part.wav")
        subprocess.run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(src), "-ac", str(channels), "-ar", str(SR),
                        "-c:a", "pcm_s16le", str(tmp)], check=True)
        tmp.replace(out)
    return out


def music_file(mood):
    if mood not in MOODS:
        raise KeyError(mood)
    own = _own(mood, 2)
    if own:
        return own
    DIR.mkdir(parents=True, exist_ok=True)
    path = DIR / f"music_{mood}_v{VERSION}.wav"
    if not path.exists():
        tmp = path.with_suffix(".part")
        _write(tmp, np.concatenate([compose(mood)] * 2))        # about 1–1.5 minutes, loops on
        tmp.replace(path)
    return path


def sfx_file(name):
    if name not in SFX:
        raise KeyError(name)
    own = _own(name, 1)
    if own:
        return own
    DIR.mkdir(parents=True, exist_ok=True)
    path = DIR / f"sfx_{name}_v{VERSION}.wav"
    if not path.exists():
        tmp = path.with_suffix(".part")
        _write(tmp, sfx(name))
        tmp.replace(path)
    return path


def catalogue():
    return {"music": [{"id": k, **v} for k, v in MOODS.items()],
            "sfx": [{"id": k, "label": v} for k, v in SFX.items()]}

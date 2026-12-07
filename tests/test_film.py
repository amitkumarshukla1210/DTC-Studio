"""Film maker: story → timeline → sound mix → edit; the Film API (examples, editing, own pictures, preview)."""
import io
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402

from app import film, tools  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "MEDIA", tmp_path / "my_media")
    monkeypatch.setattr(film, "FILMS", tmp_path / "my_media" / "films")
    return tmp_path


def _wav(path, secs, freq=220):
    t = np.arange(int(secs * 48000)) / 48000
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes((np.sin(2 * np.pi * freq * t) * 12000).astype("<i2").tobytes())
    return path


def test_example_story_is_complete():
    story = film.examples()["panchavati_part1"]
    assert len(story["shots"]) == 38 and story["language"] == "hi"
    ids = [s["id"] for s in story["shots"]]
    assert len(set(ids)) == len(ids)
    for s in story["shots"]:
        for spk, text, *feel in s.get("lines", []):
            assert spk in story["cast"] and text.strip()
            assert any("ऀ" <= ch <= "ॿ" for ch in text), text      # Hindi (Devanagari)


def test_timeline_keeps_lines_apart_and_shots_long_enough(tmp_path):
    story = {"shots": [{"id": "a", "secs": 2}, {"id": "b", "secs": 3}, {"id": "c", "secs": 4, "end": True}]}
    voices = {"a": [(_wav(tmp_path / "1.wav", 1.5), 1.5, "S", "हैलो?"), (_wav(tmp_path / "2.wav", 2.0), 2.0, "S", "ठीक है")]}
    plan, total = film.timeline(story, voices)
    a = plan[0]
    assert a["len"] >= 1.5 + 2.0 + film.LEAD                          # longer than its lines, not its 2 s
    first, second = a["lines"]
    assert second["at"] >= first["at"] + first["dur"] + 0.5             # a pause after a question
    assert plan[1]["start"] == pytest.approx(a["len"])
    assert plan[2]["len"] >= 9.0 and total == pytest.approx(sum(p["len"] for p in plan))


def test_mix_ducks_the_music_under_the_voice(tmp_path, monkeypatch):
    from app.ai import library
    monkeypatch.setattr(library, "DIR", tmp_path / "lib")
    story = {"shots": [{"id": "a", "secs": 6, "music": "calm", "sfx": [[0.2, "notify"]]}]}
    voices = {"a": [(_wav(tmp_path / "v.wav", 2.0, 300), 2.0, "N", "नमस्ते")]}
    plan, total = film.timeline(story, voices)
    out = tmp_path / "mix.wav"
    film.mix(plan, total, out, {"music": 1.0})
    with wave.open(str(out)) as w:
        assert w.getnchannels() == 2 and w.getframerate() == 48000
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32)
    assert np.abs(x).max() > 1000                                        # not silent
    silent = tmp_path / "mix0.wav"
    film.mix(plan, total, silent, {"music": 0.0, "ambience": 0.0, "effects": 0.0})
    with wave.open(str(silent)) as w:
        y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32).reshape(-1, 2)
    late = y[int(4.5 * 48000):int(5.5 * 48000)]                          # after the voice: everything muted
    assert np.abs(late).max() < 50


def test_render_draws_overlays_titles_and_grey_cards_for_missing_shots(isolated, tmp_path, monkeypatch):
    story = {"title": "TEST FILM", "end_title": "THE END", "cast": {"S": {"name": "S"}},
             "shots": [{"id": "a", "secs": 1.5, "title": True, "overlay": ["status", "READ ✓✓"]},
                       {"id": "b", "secs": 1.0, "overlay": ["dm", "S", "Hello there"], "cut": "dissolve"},
                       {"id": "c", "secs": 1.0, "end": True}]}
    fid = film.save(story, "t")
    (film.folder(fid) / "shots").mkdir(parents=True)
    Image.new("RGB", (1024, 576), "orange").save(film.folder(fid) / "shots" / "a.png")   # b, c not drawn yet
    plan, total = film.timeline(story, {})
    audio = _wav(tmp_path / "a.wav", total + 1)
    out = film.render(fid, story, plan, total, audio, preview=True)
    assert out == film.folder(fid) / "preview.mp4" and out.stat().st_size > 1000
    assert film._plain("Hi ✨ there \U0001F525 ✓") == "Hi there ✓"     # emoji out, tick kept


def test_film_api_examples_editing_and_own_pictures(isolated):
    c = app.test_client()
    r = c.get("/api/films").get_json()
    assert "panchavati_part1" in r["examples"]
    fid = c.post("/api/films", json={"example": "panchavati_part1"}).get_json()["id"]
    assert fid == "the-incident-at-panchavati"
    assert c.post("/api/films", json={"example": "panchavati_part1"}).get_json()["existing"] is True
    got = c.get(f"/api/films/{fid}").get_json()
    assert len(got["shots"]) == 38 and not any(s["made"] for s in got["shots"])
    story = got["story"]
    story["shots"] = story["shots"][:3][::-1]                            # edit: keep 3 shots, reversed
    story["shots"][0]["secs"] = 7
    assert c.put(f"/api/films/{fid}", json={"story": story}).status_code == 200
    again = c.get(f"/api/films/{fid}").get_json()
    assert [s["id"] for s in again["shots"]] == [s["id"] for s in story["shots"]] and again["story"]["shots"][0]["secs"] == 7
    assert c.put(f"/api/films/{fid}", json={"story": {"shots": []}}).status_code == 400
    buf = io.BytesIO()
    Image.new("RGB", (800, 800), "blue").save(buf, "PNG")
    buf.seek(0)
    sid = story["shots"][0]["id"]
    r = c.post(f"/api/films/{fid}/shots/{sid}/picture", data={"file": (buf, "mine.png")}, content_type="multipart/form-data")
    assert r.status_code == 200
    assert Image.open(film.folder(fid) / "shots" / f"{sid}.png").size == (1024, 576)      # fitted to 16:9
    assert c.get(f"/media/films/{fid}/{sid}.png").status_code == 200
    assert c.post(f"/api/films/{fid}/shots/{sid}/redo").status_code == 200
    assert not (film.folder(fid) / "shots" / f"{sid}.png").exists()
    assert c.get("/api/films/nope/../x").status_code in (404, 400)


def test_talking_export_import_and_edit_with_a_clip(isolated, tmp_path, monkeypatch):
    import json as _json
    import subprocess
    import zipfile
    from werkzeug.datastructures import FileStorage
    from app.ffmpeg_utils import ffmpeg_bin
    story = {"title": "Talk", "cast": {"N": {"name": "Narrator"}, "S": {"name": "Shurpanakha"}},
             "shots": [{"id": "a", "who": None, "secs": 2, "lines": [["N", "कहानी"]]},
                       {"id": "b", "who": "Shurpanakha", "secs": 2, "lines": [["N", "देखो"], ["S", "हैलो!"]]},
                       {"id": "c", "secs": 1, "end": True}]}
    assert [s["id"] for s, _ in film.talking_shots(story)] == ["b"]
    fid = film.save(story, "talk")
    (film.folder(fid) / "shots").mkdir(parents=True)
    Image.new("RGB", (1024, 576), "orange").save(film.folder(fid) / "shots" / "b.png")
    fake = {"a": [(_wav(tmp_path / "1.wav", 1.0), 1.0, "N", "कहानी")],
            "b": [(_wav(tmp_path / "2.wav", 1.0), 1.0, "N", "देखो"), (_wav(tmp_path / "3.wav", 1.2, 330), 1.2, "S", "हैलो!")]}
    monkeypatch.setattr(film, "make_voices", lambda *a, **k: fake)
    res = film.export_talking(fid)
    assert res["shots"] == 1
    with zipfile.ZipFile(film.folder(fid) / "talking_export.zip") as z:
        man = _json.loads(z.read("manifest.json"))
        assert {"shots/b.png", "audio/b.wav", "kaggle_talking_video.ipynb"} <= set(z.namelist())
        row = man["shots"][0]
        assert row["id"] == "b" and (row["frames"] - 1) % 4 == 0
        z.extract("audio/b.wav", tmp_path)
    with wave.open(str(tmp_path / "audio" / "b.wav")) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32)
        plan, _ = film.timeline(story, fake)
        assert w.getnframes() / w.getframerate() == pytest.approx(plan[1]["len"], abs=0.01)
    assert np.abs(x[:int(1.2 * 48000)]).max() < 10          # the narrator's line is silence: only her lips move
    assert np.abs(x).max() > 1000
    clip = tmp_path / "b.mp4"
    subprocess.run([ffmpeg_bin(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=832x480:rate=25",
                    "-t", "1", "-pix_fmt", "yuv420p", str(clip)], check=True)
    zp = tmp_path / "talking_clips.zip"
    with zipfile.ZipFile(zp, "w") as z:
        z.write(clip, "b.mp4")
        z.write(clip, "zz_unknown.mp4")
    with open(zp, "rb") as fh:
        assert film.import_clips(fid, FileStorage(fh, "talking_clips.zip")) == ["b"]
    assert (film.folder(fid) / "clips" / "b.mp4").exists()
    c = app.test_client()
    got = c.get(f"/api/films/{fid}").get_json()
    assert got["talking"] == ["b"] and [s["clip"] for s in got["shots"]] == [False, True, False]
    plan, total = film.timeline(story, fake)
    out = film.render(fid, story, plan, total, _wav(tmp_path / "mix.wav", total + 1), preview=True)
    assert out.stat().st_size > 1000
    assert c.delete(f"/api/films/{fid}/shots/b/clip").status_code == 200
    assert not (film.folder(fid) / "clips" / "b.mp4").exists()


def test_hindi_subtitles_are_shaped_without_libraqm(monkeypatch):
    """Windows Pillow usually has no libraqm: then HarfBuzz shapes the Hindi (क्या, श्री must join, not break)."""
    pytest.importorskip("uharfbuzz")
    pytest.importorskip("freetype")
    from PIL import features
    monkeypatch.setenv("DTC_FORCE_SHAPER", "1")
    assert film._needs_shaper("क्या बात है") and not film._needs_shaper("READ ✓✓")
    f = film._font(40, True, "deva")
    img, pad = film._shaped_line("क्या श्रीराम", f, (255, 255, 255, 255), 2)
    assert img.mode == "RGBA" and img.getbbox() is not None
    if features.check("raqm"):                  # same width as Pillow's own correct shaping (a broken one is wider)
        from PIL import ImageDraw
        ref = ImageDraw.Draw(img).textlength("क्या श्रीराम", font=f)
        assert abs((img.width - 2 * pad) - ref) < ref * 0.05
    canvas = Image.new("RGBA", (960, 540), (40, 60, 40, 255))
    film._subtitle(canvas, "क्या बात है! मैं ज़रूर आऊँगी।", (0, 0, 960, 540))
    assert canvas.crop((0, 400, 960, 540)).getextrema()[0][1] > 200        # white letters at the bottom


def test_3d_animation_copy_reuses_voices_and_draws_from_3d_characters(isolated, monkeypatch):
    from app.ai import images
    story = {"title": "Toon", "cast": {"N": {"name": "Narrator"}},
             "shots": [{"id": "a", "who": "Sita", "pic": "smiling in the forest", "lines": [["N", "कहानी"]]},
                       {"id": "b", "who": None, "pic": "a hut by the river"}]}
    fid = film.save(story, "toon")
    (film.folder(fid) / "voice").mkdir(parents=True)
    (film.folder(fid) / "voice" / "a_0_abc.wav").write_bytes(b"RIFF")
    (film.folder(fid) / "shots").mkdir()
    Image.new("RGB", (64, 36)).save(film.folder(fid) / "shots" / "a.png")
    tools._dir("images")
    Image.new("RGB", (64, 64), "brown").save(tools.MEDIA / "images" / "sita_real.png")
    monkeypatch.setattr(tools, "refs", lambda kind: [{"name": "Sita", "description": "a young woman", "image": "sita_real.png"}])
    calls = []
    monkeypatch.setattr(images, "edit", lambda src, text, **k: calls.append((Path(src).name, text)) or b"PNG")
    monkeypatch.setattr(images, "generate", lambda prompts, *a, **k: [b"PNG" for _ in prompts])

    c = app.test_client()
    new = c.post(f"/api/films/{fid}/copy3d").get_json()["id"]
    assert new == "toon-3d"
    s3 = film.load(new)
    assert s3["style"] == "3d" and s3["look"] == film.LOOK_3D and s3["shots"] == story["shots"]
    assert (film.folder(new) / "voice" / "a_0_abc.wav").exists()          # the voices are reused
    assert not (film.folder(new) / "shots").exists()                       # the pictures are drawn again
    assert c.post(f"/api/films/{fid}/copy3d").get_json()["id"] == new      # a second click opens the same copy
    assert any(f["title"] == "Toon (3D animation)" for f in c.get("/api/films").get_json()["films"])

    film.make_characters(new, s3)
    film.make_pictures(new, s3)
    assert calls[0] == ("sita_real.png", film.CHAR_3D)                          # 3D portrait from the real character
    assert "animated character" in calls[1][1]   # the shot uses the 3D portrait
    assert calls[1][0] == film._char_file(new, "Sita").name
    assert film._char_file(new, "Sita").exists() and (film.folder(new) / "shots" / "b.png").exists()
    film.make_characters(new, s3)
    assert len(calls) == 2                                                 # made once


def test_3d_jungle_hunt_example_is_complete():
    story = film.examples()["shurpanakha_jungle_hunt"]
    assert film.is_3d(story) and story["look"] == film.LOOK_3D
    assert 50 <= sum(s["secs"] for s in story["shots"]) <= 75                  # about one minute
    assert story["shots"][0].get("title") and story["shots"][-1].get("end")
    for s in story["shots"]:
        assert s.get("who") in (None, "Shurpanakha") and s["pic"]
        for spk, text, *feel in s.get("lines", []):
            assert spk in story["cast"] and any("ऀ" <= ch <= "ॿ" for ch in text), text
        for _, name in s.get("sfx", []):
            assert name in __import__("app.ai.library", fromlist=["SFX"]).SFX, name


def test_voices_fall_back_to_kokoro_when_the_emotional_engine_is_not_installed(isolated, tmp_path, monkeypatch):
    from app import tts
    made = []
    monkeypatch.setattr(tts.ENGINES["parler"], "available", lambda: (False, "not installed"))
    monkeypatch.setattr(tts.ENGINES["kokoro"], "available", lambda: (True, "ok"))
    monkeypatch.setattr(tts, "synthesize", lambda eng, text, voice, lang, speed, out, ref=None:
                        made.append((eng, voice)) or _wav(Path(out), 0.5))
    monkeypatch.setattr(film, "_post", lambda *a, **k: None)
    story = film.examples()["shurpanakha_jungle_hunt"]
    fid = film.save(story, "fallback")
    out = film.make_voices(fid, story)
    assert made and {e for e, _ in made} == {"kokoro"}
    assert {v for _, v in made} <= {"hf_beta", "hf_alpha"}
    assert sum(len(v) for v in out.values()) == sum(len(s.get("lines") or []) for s in story["shots"])


def test_action_sounds_and_action_music_are_made_and_loud(tmp_path, monkeypatch):
    from app.ai import library
    monkeypatch.setattr(library, "DIR", tmp_path / "lib")
    for name in ("jungle", "wind", "roar", "growl", "heartbeat"):
        x = film._read(library.sfx_file(name))
        assert len(x) > 48000 and np.abs(x).max() > 0.5, name
    bed = library.compose("action", bars=4)
    assert library.compose("thriller", bars=4).shape[1] == 2
    assert bed.shape[1] == 2 and np.abs(bed).max() > 0.5


def test_action_sound_adds_jungle_roars_and_action_music_without_touching_pictures():
    story = {"title": "My own film", "shots": [
        {"id": "a", "pic": "She runs through the jungle with a javelin", "music": "desi_comedy",
         "sfx": [[0.3, "forest"]]},
        {"id": "b", "pic": "A huge tiger on a rock in the forest", "music": "desi_epic"},
        {"id": "c", "pic": "She takes aim, crouching in the grass"},
        {"id": "z", "pic": "dusk", "end": True}]}
    out = film.action_sound(story)
    a, b, c, z = out["shots"]
    assert a["music"] == "action" and {"jungle", "wind", "whoosh"} <= {n for _, n in a["sfx"]}
    assert "forest" not in {n for _, n in a["sfx"]}
    assert "roar" in {n for _, n in b["sfx"]} and b["music"] == "desi_epic"
    assert c["music"] == "thriller" and "heartbeat" in {n for _, n in c["sfx"]}
    assert not z.get("sfx")
    assert out["mix"]["music"] >= 1.3 and out["mix"]["effects"] >= 1.3
    from app.ai import library
    assert all(n in library.SFX for s in out["shots"] for _, n in s.get("sfx", []))


def test_action_sound_uses_the_examples_own_plan_for_a_film_made_from_it():
    ex = film.examples()["shurpanakha_jungle_hunt"]
    old = __import__("copy").deepcopy(ex)
    for s in old["shots"]:
        s["music"], s["sfx"] = "desi_comedy", []
    old.pop("mix", None)
    out = film.action_sound(old)
    assert [s["sfx"] for s in out["shots"]] == [s.get("sfx", []) for s in ex["shots"]]
    assert next(s for s in out["shots"] if s["id"] == "05_tiger")["sfx"][-1][1] == "roar"


def test_your_own_sound_file_replaces_the_apps_sound(tmp_path, monkeypatch):
    from app.ai import library
    monkeypatch.setattr(library, "DIR", tmp_path / "lib")
    monkeypatch.setattr(library, "OWN", tmp_path / "sounds")
    library.own_folder()
    assert (tmp_path / "sounds" / "README.txt").exists()
    _wav(tmp_path / "sounds" / "roar.wav", 1.0, 440)
    p = library.sfx_file("roar")
    assert p.name.startswith("own_roar_")
    assert abs(len(film._read(p)) - 48000) < 100
    assert not library.sfx_file("growl").name.startswith("own_")


def test_roar_is_heard_on_laptop_speakers_and_waits_for_the_voice(tmp_path, monkeypatch):
    from app.ai import library
    monkeypatch.setattr(library, "DIR", tmp_path / "lib")
    x = film._read(library.sfx_file("roar"))
    spec = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / 48000)
    assert spec[(f >= 150) & (f < 3000)].sum() / spec.sum() > 0.7       # not a low hum small speakers cannot play
    lines = [{"at": 10.45, "dur": 2.0}]
    assert film._after_lines(0.9, 6.0, lines, 10.0) == pytest.approx(2.6)  # moved to just after the line
    assert film._after_lines(0.9, 2.0, lines, 10.0) == 0.9                 # shot too short: stays
    assert film._after_lines(4.0, 8.0, lines, 10.0) == 4.0                 # not on a line: stays


def test_music_is_as_loud_on_small_speakers_as_its_bass_suggests(tmp_path, monkeypatch):
    from app.ai import library
    monkeypatch.setattr(library, "DIR", tmp_path / "lib")
    story = {"shots": [{"id": "a", "secs": 6, "music": "desi_epic"}]}
    plan, total = film.timeline(story, {})
    out = tmp_path / "mix.wav"
    film.mix(plan, total, out, {"ambience": 0.0, "effects": 0.0})
    with wave.open(str(out)) as w:
        y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32).reshape(-1, 2) / 32768
    assert film._heard(y[48000:5 * 48000]) > 0.1                       # clearly heard, not just deep rumble

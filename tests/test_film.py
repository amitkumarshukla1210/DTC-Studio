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

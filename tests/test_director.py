"""The prompt director: the thinking step before a picture is drawn."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from app import director, tools  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "MEDIA", tmp_path / "my_media")
    from app.ai import llm
    monkeypatch.setattr(llm, "status", lambda: {"available": False})      # no local AI in tests
    return app.test_client()

RAM = ("Create an ultra-photorealistic frame featuring Lord Rama in Panchavati forest, wearing elegant saffron "
       "traditional clothing, bow and arrow, beside the Godavari river at golden hour. No cartoon, no text, no watermark.")


def test_negatives_and_instructions_are_removed():
    p = director.plan(RAM, use_ai=False)[0][0]
    low = p.lower()
    assert "no cartoon" not in low and "no text" not in low and "watermark" not in low
    assert "create" not in low and "ultra-photorealistic" not in low
    assert director.strip_negatives("A man by a river. No text, no watermark.") == "A man by a river."
    assert director.strip_negatives("a man, no hat, smiling") == "a man, smiling"


def test_ram_gets_the_traditional_look_instead_of_a_shirt():
    prompts, plan = director.plan(RAM, use_ai=False)
    p = prompts[0].lower()
    assert plan["costume"] and "bare-chested" in p and "angavastram" in p
    assert "traditional clothing" not in p                     # the vague word that made the model add a kurta
    # the user's own description of clothes always wins
    own = director.plan("Ram in a white kurta reading a book", use_ai=False)
    assert not own[1]["costume"] and "bare-chested" not in own[0][0].lower()


def test_shot_follows_the_request_and_varies_for_several_pictures():
    assert director.choose_shot("Ram by the river") == "medium"           # faces large: the default
    assert director.choose_shot("close-up portrait of Sita") == "closeup"
    assert director.choose_shot("an army on the battlefield") == "wide"
    assert director.choose_shot("movie poster of Ram") == "poster"
    assert director.choose_shot("Ram by the river", "hero") == "hero"
    prompts, plan = director.plan("Ram by the river", n=4, use_ai=False)
    assert len(prompts) == 4 and len(set(plan["shots"])) >= 3           # a real choice, like a film's coverage


def test_light_comes_from_the_time_of_day():
    assert "moonlight" in director.light_for("campfire at night")
    assert "golden-hour" in director.light_for("Ram at sunset")
    assert director.light_for("a room") == director.DEFAULT_LIGHT


def test_short_models_get_a_short_prompt():
    p = director.plan(RAM, long=False, use_ai=False)[0][0]
    assert len(p.split()) < 70


def test_local_ai_reading_is_used_when_available(monkeypatch):
    from app.ai import llm
    seen = {}
    monkeypatch.setattr(llm, "status", lambda: {"available": True})

    def gen(prompt, system="", **kw):
        seen.update(kw)
        return {"subject": "Lord Rama, bare-chested prince", "action": "drawing his bow, calm expression",
                "setting": "banyan trees, thatched cottage, misty river", "mood": "divine, serene"}
    monkeypatch.setattr(llm, "generate_json", gen)
    prompts, plan = director.plan(RAM + " " + "word " * 10)
    assert plan["ai"] and "drawing his bow" in prompts[0] and "Divine, serene mood" in prompts[0]
    assert seen["keep_alive"] == 0                                       # frees memory for the picture model


def test_thinking_never_blocks_the_picture(monkeypatch):
    from app.ai import llm
    monkeypatch.setattr(llm, "status", lambda: {"available": True})
    monkeypatch.setattr(llm, "generate_json", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    prompts, plan = director.plan(RAM + " word" * 20)
    assert prompts and not plan["ai"]


def test_plan_api_shows_the_plan(client):
    r = client.post("/api/tools/image/plan", json={"prompt": RAM, "n": 2, "shot": "auto"})
    assert r.status_code == 200 and len(r.get_json()["prompts"]) == 2
    assert client.post("/api/tools/image/plan", json={}).status_code == 400

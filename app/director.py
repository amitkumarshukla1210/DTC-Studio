"""Prompt director: the "thinking" before a picture is drawn.

Picture models draw what the words say, literally. Chat assistants first turn a request into a shot plan: how far the
camera is, where the face is, what the people wear, where the light comes from. This module does that, offline:

1. Built-in film knowledge (always, instant):
   - shot: the camera distance and angle (a medium shot keeps faces large and sharp; a wide shot makes them small),
   - costume: the traditional look of well-known figures (Ram is bare-chested with a dhoti and an angavastram, ...)
     when the prompt does not describe clothes itself,
   - light: from the time of day in the prompt (golden hour, night, rain, ...), always with light on the face,
   - camera and quality words, and "no ..." phrases removed (picture models read "no text" almost like "text").
2. The local AI writer (Ollama, when installed): reads a long or loose request and pulls out the subject, action,
   setting and mood, which the built-in knowledge then turns into the final prompt. If it is missing or slow, step 1
   alone is used.
"""
import re

SHOTS = {
    "closeup": "Close-up portrait from the chest up, the face large in the frame, eyes in sharp focus",
    "medium": "Medium shot from the waist up, three-quarter view, the subject on the right third of the frame, "
              "face large and in sharp focus",
    "hero": "Low-angle heroic medium shot from the knees up, the subject towering against the sky, confident pose",
    "wide": "Wide establishing shot showing the whole scene, the people small in a grand landscape",
    "poster": "Movie poster composition, the subject centred and facing the camera, face large and in sharp focus, "
              "dramatic symmetry",
}
SHOT_NAMES = {"auto": "Auto (the app chooses)", "closeup": "Close-up (face)", "medium": "Medium (waist up)",
              "hero": "Hero (low angle)", "wide": "Wide (whole scene)", "poster": "Poster"}
# several pictures of one prompt: different shots, so there is a real choice (like a film's coverage)
VARY = ("medium", "closeup", "hero", "medium")
LENS = {"closeup": "85mm lens at f/1.8", "medium": "85mm anamorphic lens at f/2", "hero": "35mm lens, low angle",
        "wide": "24mm lens, deep focus", "poster": "50mm lens at f/2.8"}

# Traditional looks: used only when the prompt does not describe the clothes itself.
COSTUMES = [
    (r"\b(sri |shri |lord )?ram(a|ji)?\b", "bare-chested with an athletic build, saffron silk dhoti with a gold border, "
     "a thin saffron angavastram draped diagonally over the left shoulder, rudraksha mala on the bare chest, gold "
     "armbands and wristbands, long dark hair, tilak on the forehead, a wooden bow, a quiver of arrows on his back"),
    (r"\blaxman(a)?\b|\blakshman(a)?\b", "bare-chested warrior, deep green and saffron dhoti, angavastram over one "
     "shoulder, hair tied in a top knot, leather arm guards, a bow and a quiver of arrows"),
    (r"\bsita\b|\bjanaki\b", "simple ochre and cream cotton sari draped in the traditional style, long black braided hair "
     "with white jasmine flowers, small red bindi, gold earrings, glass bangles"),
    (r"\bhanuman\b", "powerful vanara with a gentle face, reddish-gold fur, a golden mace (gada) on his shoulder, "
     "saffron dhoti, gold crown and armbands"),
    (r"\bravan(a)?\b", "imposing demon king, ornate gold crown, heavy gold and ruby jewellery, dark silk royal robes, "
     "proud fierce face, palace of Lanka"),
    (r"\bshurpanakha\b", "striking forest woman, dark red and black silk garments, heavy silver tribal jewellery, long "
     "wild black hair with red flowers, kohl-lined fierce eyes"),
    (r"\bkrishna\b", "dark blue-skinned youth with a gentle smile, yellow silk dhoti (pitambar), peacock feather in the "
     "hair, a bamboo flute, gold jewellery, garland of flowers"),
    (r"\bshiva\b|\bmahadev\b", "ash-smeared ascetic, matted hair in a bun with the crescent moon, a serpent around the "
     "neck, tiger-skin cloth at the waist, rudraksha beads, trident (trishul)"),
    (r"\barjun(a)?\b", "warrior prince in bronze and leather armour over a silk dhoti, gold crown, the great bow "
     "Gandiva"),
    (r"\b(rishi|sage|sadhu|muni|yogi)\b", "elderly sage with a long white beard, saffron robes, rudraksha beads, "
     "sandalwood marks on the forehead, wooden staff"),
    (r"\b(king|raja|maharaja|emperor)\b", "royal silk garments in deep colours, ornate gold crown, pearl and gold "
     "necklaces, embroidered shawl"),
    (r"\b(queen|rani|maharani|princess)\b", "rich silk sari with gold zari border, gold temple jewellery, maang tikka, "
     "jasmine in the hair"),
]
CLOTHES = re.compile(r"\b(dhoti|sari|saree|kurta|shirt|jacket|suit|robe|armou?r|dress|gown|lehenga|angavastram|"
                     r"bare[- ]chested|shirtless|uniform|coat|t-shirt|jeans)\b", re.I)

LIGHT = [
    (r"sunrise|dawn|morning", "soft golden sunrise light from the side, mist in the air, warm key light on the face"),
    (r"golden[- ]hour|sunset|dusk|evening", "golden-hour sunlight from behind, warm rim light on the hair and "
     "shoulders, soft bounce light on the face"),
    (r"night|moon|stars|campfire|lamp|diya|torch", "moonlight and warm firelight, deep shadows, the face lit by a warm "
     "glow"),
    (r"rain|storm|monsoon|thunder", "dramatic storm light, wet skin and cloth glistening, cool tones with warm "
     "highlights on the face"),
    (r"noon|midday|desert|bright", "bright natural daylight, crisp shadows, soft fill light on the face"),
    (r"palace|temple|indoor|inside|court|hall", "warm interior light from oil lamps and windows, light rays through "
     "the air, soft light on the face"),
]
DEFAULT_LIGHT = "cinematic natural light, a soft warm key light on the face, gentle rim light"
QUALITY = ("photorealistic film still, real human skin with natural pores, intricate fabric texture, natural colour "
           "grading, shot on ARRI Alexa, high detail")
WIDE_WORDS = re.compile(r"\b(landscape|wide|panorama|aerial|army|crowd|battlefield|city|kingdom|establishing)\b", re.I)
CLOSE_WORDS = re.compile(r"\b(portrait|close[- ]?up|headshot)\b", re.I)   # not "face"/"eyes": every description has them
POSTER_WORDS = re.compile(r"\b(poster|thumbnail|cover)\b", re.I)


def strip_negatives(text):
    """Remove "No cartoon, no text." style phrases: picture models cannot read "no" and draw the thing instead."""
    out = re.sub(r"(?i)(^|[.!?]\s*)(no|without|avoid|don't|do not|never)\b[^.!?]*[.!?]?", r"\1", text)
    out = re.sub(r"(?i),\s*(no|without|not)\s+[^,.]*", "", out)
    return re.sub(r"\s{2,}", " ", out).strip(" ,")


def choose_shot(text, shot="auto", k=0, n=1):
    if shot in SHOTS:
        return shot
    if POSTER_WORDS.search(text):
        base = "poster"
    elif CLOSE_WORDS.search(text):
        base = "closeup"
    elif WIDE_WORDS.search(text):
        base = "wide"
    else:
        base = "medium"                          # faces large and sharp: the single biggest quality gain
    if n > 1 and base in ("medium", "closeup"):
        order = [base] + [v for v in dict.fromkeys(VARY) if v != base]
        return order[k % len(order)]
    return base


def costume_for(text):
    """Traditional looks for the figures named in the text, unless the clothes are already described."""
    if CLOTHES.search(text):
        return []
    found = []
    for pattern, look in COSTUMES:
        if re.search(pattern, text, re.I) and look not in found:
            found.append(look)
    return found[:2]


def light_for(text):
    for pattern, light in LIGHT:
        if re.search(pattern, text, re.I):
            return light
    return DEFAULT_LIGHT


def _clean(text):
    text = strip_negatives(text)
    # instructions to the AI, not picture content
    text = re.sub(r"(?i)\b(create|generate|make|draw|render|give me)\s+(an?|the)?\s*", "", text)
    text = re.sub(r"(?i)\b(ultra[- ]?photorealistic|hollywood[- ]level|8k|4k|hdr|imax[^,.]*|movie quality|"
                  r"photorealism)\b,?\s*", "", text)
    return re.sub(r"\s{2,}", " ", text).strip(" ,.")


def ai_scene(text, timeout=120):
    """Ask the local AI writer to read the request; None when it is not installed or fails."""
    try:
        from .ai import llm
        if not llm.status().get("available"):
            return None
        sysmsg = ("You are a film director planning one still frame for a photorealistic picture model. Read the "
                  "request and answer ONLY with JSON: {\"subject\": who is in the frame with their full look (copy any "
                  "description in brackets exactly), \"action\": what they do and their pose and expression, "
                  "\"setting\": the place with 3-5 concrete visual details, \"mood\": 2-4 words}. Use plain visual "
                  "words. Never write negatives such as 'no' or 'without'. Keep names as written.")
        out = llm.generate_json(text, sysmsg, temperature=0.2, timeout=timeout, keep_alive=0)
        if not isinstance(out, dict) or not str(out.get("subject") or "").strip():
            return None
        return {k: strip_negatives(str(out.get(k) or "").strip()) for k in ("subject", "action", "setting", "mood")}
    except Exception:                                # noqa: BLE001 — thinking is a bonus; never block the picture
        return None


def plan(text, n=1, shot="auto", long=True, use_ai=True):
    """The finished prompts (one per picture) and a short, readable plan of what will be drawn."""
    clean = _clean(text)
    scene = ai_scene(clean) if use_ai and len(clean.split()) > 12 else None
    body = ". ".join(x for x in ((scene["subject"] + (", " + scene["action"] if scene["action"] else "")) if scene
                                 else clean, scene and scene["setting"]) if x)
    looks = costume_for(clean)
    if looks:                                    # vague clothes words make the model add a shirt or kurta
        body = re.sub(r"(?i),?\s*(wearing|dressed in|in)\s+[^,.]*?\b(clothing|clothes|outfit|attire|costume|garments)\b",
                      "", body)
    light = light_for(clean)
    prompts, shots = [], []
    for k in range(max(1, n)):
        s = choose_shot(clean, shot, k, n)
        shots.append(s)
        parts = [SHOTS[s], body] + looks + [light, f"{LENS[s]}, shallow depth of field", QUALITY]
        if scene and scene.get("mood"):
            parts.insert(-1, f"{scene['mood']} mood")
        p = ". ".join(x.strip(" .")[:1].upper() + x.strip(" .")[1:] for x in parts if x and x.strip(" ."))
        if not long:                             # the 77-token models: shot, subject and light only
            p = ", ".join([SHOTS[s].split(",")[0].lower(), " ".join(body.split()[:40]), light.split(",")[0],
                           "photorealistic film still"])
        prompts.append(p)
    summary = {"shots": [SHOT_NAMES[s] for s in shots], "costume": bool(looks), "light": light.split(",")[0],
               "ai": scene is not None}
    return prompts, summary

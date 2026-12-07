# Changelog — Design to Cost · Presentation & Video Studio

The version number is in the file `VERSION` and is shown in the app header, the studio footer and
the black start-up window. Numbering: **MAJOR.MINOR.PATCH**
- **PATCH** (1.2.**1**): small fixes, nothing new to learn.
- **MINOR** (1.**3**.0): new features; your projects keep working.
- **MAJOR** (**2**.0.0): a big change that may need a fresh setup or changes to old projects.

## 1.19.0 — 2026-12-07

- Film: **real movement for every shot**. New button **⬇ Export action shots** (in *🎬 Real movement*): a zip with
  every shot where nobody speaks on screen (the jungle, running, the tiger leaping, the throw, the fall, the end),
  made from the film's **own pictures**, with a movement line for each shot (e.g. "leaps forward powerfully, the
  jungle rushes past") and the new free notebook **action_video.ipynb**. A shot can have its own movement line:
  add `"motion": "…"` to it in *Edit the story*.
- **action_video.ipynb** (Kaggle or Google Colab, free GPU, Wan 2.2 image-to-video via WanGP) makes all action
  clips in one run, each as long as its shot (up to 6 s); `ONLY` / `SHOTS` make a few at a time. On Colab it asks
  for the zip with an upload button and downloads `action_clips.zip` at the end.
- **⬆ Import clips** (was *Import talking clips*) takes action and talking clips alike. Shots show 🎬 when they have
  a moving clip, 🏃? when they can get an action clip and 🗣? when they can get a talking clip.
- Shots that already have a clip are left out of the export (so 03_run is not made again).
- The talking notebook ignores an action export uploaded next to it.

## 1.18.2 — 2026-12-06

- Film sound: **the music is clearly heard on laptop and phone speakers**. Most of its sound was deep bass that small
  speakers cannot play, so it measured loud but sounded soft. Now the deep rumble is cut, the mid range is lifted,
  the drums get a little drive, and every music mood and the whole film are made loud by what small speakers
  really play. The music still dips under the voices.
- **A bigger, rougher tiger roar** (and growl): a shaky, gritty throat sound through a wide-open mouth, with a
  jungle echo — most of it now in the range speakers play. Your own `roar.mp3` in `my_media/sounds/` still
  replaces it, at the same level as the app's sounds.
- A roar or growl that would land on a spoken line now waits until the line ends, and the music and ambience
  dip under roars and big hits so they stand out.

## 1.18.1 — 2026-12-06

- Film sound: the music was still too soft — the whole film was scaled down to its single loudest roar. Now the
  film is brought to one even loudness with a soft limiter, every music mood is equally loud, and the music plays
  fuller between the lines (it still dips under the voices).
- New music mood **Hard suspense** (thriller): pounding low hits, a ticking pulse and tense high strings. Used for
  tracking and aiming in *Shurpanakha's Jungle Hunt* and by **💥 Action-movie sound** for danger shots.
- **Your own sounds**: put a file named like a sound or mood (e.g. `roar.mp3`, `jungle.mp3`, `thriller.mp3`) in
  `my_media/sounds/` and films use it instead of the app's own sound. A README there lists all names.

## 1.18.0 — 2026-12-06

- Film: **💥 Action-movie sound** button — louder music, a dangerous-jungle ambience, wind gusts, tiger roars and
  growls, a heartbeat while aiming or tracking, and new fast **Action** music (war drums, driving strings, brass
  hits) for chases and fights. Pictures and voices are not made again. A film made from an example takes the
  example's own sound plan.
- New sounds in the library (made by the app itself, copyright-free): jungle, wind, roar, growl, heartbeat.
- Music now plays louder and dips less under the voices.
- The example *Shurpanakha's Jungle Hunt* now has the full action-movie sound.

## 1.17.1 — 2026-12-06

- Film: fixed "expected str, bytes or os.PathLike object, not NoneType" when making a film whose voices use the
  emotional Parler engine on a laptop where it is not installed (e.g. the example *Shurpanakha's Jungle Hunt*). Those
  lines now use the standard Kokoro Hindi voices automatically.

## 1.17.0 — 2026-12-06

- Film: **🧸 Make a 3D animation version** — a new film with the same story, edit and Hindi voices (reused, not made
  again), drawn as a 3D animated movie on the laptop. First one 3D portrait is made per character from your saved
  character picture, then every shot is drawn from that portrait so the cartoon faces stay the same. The original
  film is not changed.
- New example film (3D animation, about 1 minute): **Shurpanakha's Jungle Hunt** — she runs through the Panchavati
  jungle live-streaming with a phone in one hand and a javelin in the other, hunts a tiger and posts it as a story.
  Includes full-body shots of Shurpanakha and the tiger (for body-movement tests).

## 1.16.2 — 2026-12-05

- Kaggle talking-video notebook: long shots are made in parts, so the collect step now takes the newest
  (complete) file of each shot instead of the first part only. Updated time estimate (about 4 GPU minutes
  per second of video), also in the Film page help text.

## 1.16.1 — 2026-12-05
- **Hindi subtitles readable on every Windows laptop.** The letters now join correctly (matras, half letters such
  as क्या, श्री), also where Windows lacked the text-shaping part. Run `update_windows.bat` once to get it.
- Subtitles are a little larger, with a soft dark band behind them, so they stay readable over bright pictures.
- Kaggle notebook: finds your upload wherever Kaggle puts it, and saves the clips in Kaggle's Output folder.

## 1.16.0 — 2026-12-04
- **🎬 6 · Film: make a short film from a story, and edit it.** Every shot is drawn with Best quality; each character
  keeps the face, hair and costume of their main picture in 1 Character. Then Hindi voices, forest and river sounds,
  phone sounds and desi music are mixed, and the film is edited with camera moves, cuts and dissolves, film grain,
  phone screens (profile, message, status, live), titles and Hindi subtitles: a 16:9 YouTube film and a 9:16 Reel.
  - **Video editing:** change the order of shots (↑ ↓), duplicate (⧉), cut (✂), the length, camera, cut or
    dissolve, music, phone screen, the Hindi lines and who speaks them, add sounds, use your own picture (⬆) or draw
    a shot again (↻). Sliders for music, forest sounds and effects; subtitles on or off. **▶ Quick preview** shows
    the edit in a few minutes.
  - Example included: *The Incident at Panchavati — Part 1* (38 shots, about 5 minutes).
- **🗣 Emotional Hindi voices** (Indic Parler-TTS, Apache 2.0, offline): each character has a voice description
  and each line can carry a feeling (angry, shy, dramatic…), plus speed and loudness per character.
  Install once with **install_once.bat voices** (about 4 GB).
- **Real talking faces (lip-sync), free on a cloud GPU:** Film › 🗣 *Export for talking video* makes a zip of the
  speaking shots and a Kaggle notebook (WanGP with InfiniteTalk / LongCat Avatar). After it runs on Kaggle's free
  GPU, *Import talking clips* puts the moving, speaking clips into the film.
- **Desi music and sounds:** desi comedy, calm and epic music (tabla, sitar, tanpura, flute, dhol), and forest,
  birds, river, message, typing and sting sounds.
- Picture edits keep the whole picture when the shape changes (blurred sides instead of cutting it off).

## 1.15.1 — 2026-11-29
- **✏️ Quick edit, about 2× faster** (the new default under **Speed**): the edit is drawn at 768 px and enlarged
  to 1024 px. Measured: 92 seconds instead of 164 for the same edit. **Full detail** stays available.
- The first edit after starting the app also prepares the model once (a few minutes); the progress line now says
  so. Later edits skip that step.
- Closing the edit panel (or the browser) while it works: a message confirms that the edit continues in the
  background, and the result appears in My pictures.

## 1.15.0 — 2026-11-29
- **✏️ Edit a picture with words.** Under every picture (and in the full-screen view) click **✏️ Edit**, then write
  what should change: the dress, background, jewellery, crown, hair, expression, time of day, colours. The face,
  pose and the rest stay the same.
  - Quick ideas: 👘 Dress, 🏞 Background, 💎 Jewellery, 👑 Crown, 💇 Hair, 🌙 Night, 😊 Smile, 🎨 Colours.
  - The original is kept. Each edit is saved as a new picture in My pictures with the same @Name, so you can use
    it in videos. **✏️ Keep editing this one** chains edits (first the dress, then the crown, …).
  - Uses the Best quality model (FLUX.2), offline: about 2–3 minutes per version. Change one or two things at a
    time for the best result. Big changes to the body (height, build) work less well than clothes and background.
  - ⏹ Stop works here too.

## 1.14.0 — 2026-11-29
- **New name: Design Studio** (was "Design to Cost") in the header, sidebar, page titles, footers and messages.
  Your sample texts about Design to Cost (voice test, example scripts) are unchanged.
- **⏹ Stop button** on every progress bar: pictures, clips, voice-over, music, model downloads, and in "Make a video"
  (script, pictures, video). The picture creator stops at once, in the middle of a picture; pictures that were
  already finished are kept.
- **Keeps working in the background.**
  - `start_windows.bat` starts Design Studio without a black window to close by mistake, then opens the browser.
  - Closing the browser or that window does not stop the work.
  - Opening a page again shows the work still running, with its progress, or the finished result (Tools, and a
    project in "Make a video"). Running `start_windows.bat` again only opens the browser.
  - **`stop_windows.bat`** quits Design Studio completely. `update_windows.bat` stops it first by itself.
  - Messages that used to show in the black window are written to `models\logs\app.log`.
  - Shutting down or sleeping the laptop still stops the work.

## 1.13.0 — 2026-11-29
- **🧠 Think first: a prompt director before every picture** (on by default; Tools › 2 Image). Like a film director,
  the app plans each picture before drawing:
  - **Camera distance:** a medium shot (waist up) by default, so faces are large and sharp. Ask for a close-up,
    portrait, poster or wide scene in your words, or choose it under **Shot**. Several pictures of one prompt get
    different shots (medium, close-up, low-angle hero), so you have a real choice.
  - **Traditional costume:** Ram, Sita, Lakshmana, Hanuman, Ravana, Shurpanakha, Krishna, Shiva, Arjuna, sages, kings
    and queens get their traditional look when your prompt does not describe the clothes. For example, Ram is
    bare-chested with a dhoti and an angavastram, instead of wearing a shirt. Your own clothes description always wins.
  - **Light on the face** from the time of day (sunrise, golden hour, night, rain, palace…).
  - **"No …" phrases are removed** (no cartoon, no text…): picture models read them almost as the thing itself.
  - **The local AI writer** (when installed) first reads long requests. It unloads right after, so the picture model
    has the memory.
  - **🧠 Show plan** shows what will be drawn before drawing; after drawing, the plan is shown under the prompt.
- "Make a video" also thinks first for every scene picture.

## 1.12.1 — 2026-11-28
- **Best quality uses 2 GB less memory** (8.5 → 6.5 GB while drawing). The part that reads the prompt and the part
  that draws are no longer in memory at the same time. On a 16 GB laptop with memory at 94%, Windows was swapping to
  disk and a picture took about 10 minutes; with this change it should be about 1½–3 minutes.
  Tip: close Chrome, Edge, Teams and Outlook while making Best pictures, and make 1 picture at a time.

## 1.12.0 — 2026-11-28
- **⭐ Best quality pictures: FLUX.2 klein**, the closest to ChatGPT that runs on your own laptop, offline and free
  (Apache 2.0 licence: commercial use allowed). Real faces, skin, hands, clothes and sunlight; it draws what you ask
  for (bow, quiver, deer, hut, river…).
  - It reads **long prompts** (about 300 words; Film and Fast read only the first 60–70).
  - One-time download of about 4.6 GB: click **⬇ Download best quality** in Tools › 2 Image, or run
    `install_once.bat best`. Needs 16 GB of memory; about 1 minute a picture. Close other big programs while it draws.
  - **Quality** now offers *Best · FLUX.2*, *Film quality* and *Fast draft*. The best downloaded one is the default,
    also for "Make a video".
- The compiled-model cache (models/ov_cache) is kept under 12 GB; the oldest entries are removed automatically.

## 1.11.2 — 2026-11-28
- **Fixed: film-quality pictures came out completely black on the graphics card.** The last step of the film-quality
  model (the decoder that turns the drawing into a picture) overflows at the reduced precision graphics cards use.
  That one step now runs in full precision; the rest stays fast.
- **Safety net:** if a picture still comes out black on the graphics card, it is redrawn on the processor (CPU)
  automatically, so you never get a black picture.
- Delete the black pictures made with 1.11.0 / 1.11.1 with 🗑 under each picture.

## 1.11.1 — 2026-11-28
- **Film quality: much less strain on the laptop.** The film-quality model now runs at a fixed picture size, like the
  fast one. On a graphics card it had been drawing at "any size", which is slow and can use so much memory that the
  app stops answering ("Failed to fetch").
- **Each picture is saved as soon as it is drawn.** If something goes wrong at picture 3 of 4, pictures 1 and 2 are
  already in My pictures.
- **The app waits instead of failing** when it is busy for a while (up to 3 minutes). If it really stopped, the
  message tells you what to do.

## 1.11.0 — 2026-11-27
- **🎬 Film-quality pictures.** A second, bigger picture model (Stable Diffusion XL Lightning, OpenVINO, free for
  commercial use under OpenRAIL++) draws sharp, cinematic 1024-pixel pictures with real light, skin and detail. It is
  a one-time download of about 4.8 GB: click **⬇ Download film quality** in Tools › 2 Image, or run
  `install_once.bat hd`. It works offline after that. A picture takes about 8–30 seconds.
  - New **Quality** choice: *Film quality · 1024 px* (the default once downloaded) or *Fast draft · 768 px*.
  - Videos made with "Make a video" also use film quality when it is there.
- **Better prompts for both models.** The models read only about the first 70 words of a prompt. Your subject now
  comes first and is kept short enough that the quality words (cinematic film still, photorealistic, detailed face,
  sharp focus) always fit. Repeated words are removed.
- **Photo finish:** every picture gets a light contrast and sharpness touch-up, which removes the soft, hazy look.

## 1.10.0 — 2026-11-27
- **Pictures remember who and where they show.**
  - A picture made with @Shurpanakha in the prompt is saved as `Shurpanakha_….png` and tagged **@Shurpanakha**. A
    picture with two characters gets both names, for example `Ram-Sita_….png`. Character portraits and world views are
    named the same way.
  - Under every picture you can **add** characters or places (＋ who / where) or **remove** them (✕), which also
    names pictures made earlier.
  - Buttons above My pictures (All · @Shurpanakha · @Ram · … · No name yet) show one character's pictures.
  - **⭐ @Name** makes a picture that character's main picture.
  - Renaming a character updates the tags on its pictures.
  - Each character card shows "🖼 N pictures of @Name"; click it to see them.
- **⬆ Upload pictures** on every character and world card: add your own photos (several at once, up to 20). They are
  saved in My pictures, tagged with @Name, and the first one becomes the main picture if the character has none yet.
- **Full-screen view:** click any picture (and character portraits) to see it full screen. Use ‹ › or the arrow keys to
  flip through, Esc or ✕ to close, and ⬇ to download.
- **Use your pictures in a video:** in Make a video, step 2, every scene has **🖼 My pictures**. Pick a saved picture,
  filtered by character, and it becomes that scene's picture.
- Tools › Video: the picture list can be filtered by character too.

## 1.9.5 — 2026-11-27
**The picture creator was tested for real this time.** I downloaded the real model and the same packages your
laptop uses, and made pictures end to end. That testing found and fixed four more problems:
- **Wrong pipeline type.** This model is a plain Stable Diffusion model with an LCM scheduler and has no
  "guidance" input. The app had loaded it as an LCM pipeline, which newer libraries reject ("NoneType // int",
  then "Port for tensor name timestep_cond was not found"). The picture creator now looks at the model and picks the
  matching pipeline.
- **Guidance was set to 8**, which burns the colours with this model. It now uses 1.5, checked on real pictures:
  1.5 is clean, 2.5 is already over-saturated.
- **With `transformers` 5, the CLIPFeatureExtractor fix did not take effect**, because `transformers` replaces its own
  module while loading. The fix now patches the module that is current, and runs again just before loading.
- **The model is opened straight from its folder** in `models\hf`, so no internet lookup happens, whatever version
  of the download helper is installed.
- **Privacy:** OpenVINO tried to send usage statistics to Google Analytics. This is now switched off, with
  Hugging Face's statistics too, for the offline app.

Measured on a 4-core processor, without a graphics card: the first picture after starting takes about 30 s, and each
picture after that about 7–9 s. Changing the shape takes about 25 s once.

## 1.9.4 — 2026-11-27
- Fix: clicking Create (or Check, Create portrait, Make the clip) while an earlier picture job was still running
  showed raw web code ("409 Conflict"). Now the page shows the running job's progress, waits for it to finish, then
  starts your request automatically.
- If you reload the Tools page while a job is running, it shows that job's progress.
- All "busy" and "not allowed" answers are plain messages now, never web code.

## 1.9.3 — 2026-11-27
- **The picture creator is much faster after the first picture.**
  - It used to load and prepare the model for the graphics card on every click (1–2 minutes each time).
  - Now the prepared model is saved in `models\ov_cache`, so later starts take seconds.
  - The picture creator also stays running after the first picture, so later pictures only draw, which takes a few
    seconds each. It closes itself after 15 minutes of not being used, to free memory.
- The progress text now says whether the picture creator is starting or already drawing.
- **Fix: drawing failed with "unsupported operand type(s) for //: 'NoneType' and 'int'".** The picture model was
  exported with an older tool and lacks one setting (`time_cond_proj_dim`). The picture creator now reads it from
  the model itself (256) before drawing.

## 1.9.2 — 2026-11-27
- **Fix: the picture creator failed with "Shape inference … Concat … [2,1280,28,48] [2,640,27,48]".** Pictures were
  drawn at 768×432, but this model only works with sizes in multiples of 64. They are now drawn at 768×448 (and
  448×768 for 9:16), then trimmed to the exact 16:9 / 9:16 shape. This affects Tools › Image, character portraits,
  world views, pictures in Make a video and the Studio's picture creator.
- If the graphics card cannot run the model, or fails while drawing, the picture creator now switches to the
  processor (CPU) instead of failing.
- New **🔍 Check picture creator** button in Tools › Image. It tests the versions, the graphics card, model loading
  and one small picture, and shows a report you can copy. Errors are now short and readable; the full log is kept in
  `models\logs\picture_creator.log`.

## 1.9.1 — 2026-11-27
- Fix: the picture creator failed with "module transformers has no attribute CLIPFeatureExtractor". Version 5
  of the `transformers` package removed that name, but the picture model still uses it.
  - The app now maps it to its replacement, `CLIPImageProcessor`.
  - The picture creator's install now keeps `transformers` below 5. `update_windows.bat` does this for you.
- Tools are now in the order a film is made: **1 Character → 2 Image → 3 World → 4 Audio → 5 Video**, in the
  tabs and in the left menu. Tools opens on Character.
- Pictures are no longer pushed towards "corporate photography". Your prompt and the chosen style decide the look
  (film characters, mythology, anime…).

## 1.9.0 — 2026-11-26
- **Inspirations now has 100 examples in 9 categories:** 11 each in Trending Templates, Short Film, Music Video,
  UGC Ads, Product Ads, Film Trailer, Social Content and Explainer, plus **12 Viral presets**.
- **New: Viral presets** — your photo + a camera effect + words + music, made for Reels and Shorts.
  The 12 effects are: zoom punch on the beat, pull-back reveal, spin-in, glitch, camera shake, polaroid
  drop, split reveal, VHS retro, flash cuts, duotone poster, 3·2·1 countdown and dreamy drift.
  **Use with my photo** opens Tools › Video with the preset filled in; pick your photo and make the clip.
  Every preset can be previewed on a sample photo.
- Tools › Video: new **Effect** list and **Start from a viral preset**.
- A corporate scene with only a title (no points, no narration) now shows as a big statement.

## 1.8.0 — 2026-11-26
- **New: Tools** in the left menu, under ❖ Inspirations. They work like the tool sections of online AI suites,
  but all offline:
  - **🎬 Video** — a picture becomes an animated clip: camera push-in, your words rising over it, music
    (4–15 s, any look). Shortcuts to Make a video, Inspirations and the Studio.
  - **🖼 Image** — pictures from a prompt, with 9 styles, 3 shapes (16:9, 9:16, 1:1) and 1–4 at once, kept in
    My pictures. Each picture has a "Clip" button.
  - **🎙 Audio** — voice-over from text in any installed voice (also your cloned voice, and "speak as" a
    character), music by mood and length, and sound effects. Play, download or save each one.
  - **🧑 Character** — save a person once (name, look, optional portrait and voice). Type **@Name** in picture
    prompts and in Make a video ideas, and the description is filled in, so the person looks the same in
    every scene.
  - **🌍 World** — save a place once and reuse it as **@Place**. A walkable 3D world is not possible offline;
    scenes use camera moves instead.
- Everything you make is kept in the app folder under `my_media\`. Updates keep it, and backups include it.

## 1.7.1 — 2026-11-26
- **Inspirations: ▶ Preview.** Every example can now be played. Click the picture or **▶ Preview** to watch about
  10 seconds of its opening and first scenes, with its music. It is made on your laptop the first time
  (about 10–20 seconds), then it starts instantly.
- Fix: videos played in a dialog were shown mirrored. Only the webcam preview is mirrored now.
- Fix: in charts, "hrs" (hours) was read as "Rs" (rupees), so the wrong bar was highlighted.

## 1.7.0 — 2026-11-25
- **New: Inspirations** (`/inspirations`, first item in the left menu): **32 example videos in 8 categories**, each
  with its category label. The categories are Trending Templates, Short Film, Music Video, UGC Ads, Product Ads,
  Film Trailer, Social Content and Explainer. They are made for film studios, YouTube, Instagram and Facebook,
  not only for business.
  Each example is complete: scenes, on-screen text, narration, picture prompts, format, look and music.
  **Use this example** opens it in Make a video. Type your topic and the local AI rewrites it for you, keeping its shape.
- **Looks** for motion graphics:
  - **Corporate** — Design to Cost colours
  - **Cinematic** — dark, gold, cinema bars
  - **Bold social** — black, yellow, pink
  - **Warm** — cream, terracotta

  Choose one in Make a video step 4.
- New scenes:
  - **statement** — one big centred line, word by word, for trailers, music videos and social clips
  - **film shot** — your picture fills the screen with a slow camera push and the words over it
- Music videos run without a voice: the words land on the beat and the music is louder.
- The Design to Cost logo and page numbers appear only in the Corporate look, or when you upload your own logo.
- Formats now name every platform: YouTube / Facebook video 16:9, Reel (Instagram · Facebook · YouTube Shorts) 9:16,
  and Square post 1:1 (Instagram · Facebook · LinkedIn).
- Rupee amounts use Indian grouping (₹9,00,000).

## 1.6.0 — 2026-11-25
- **New: Motion graphics.** In Make a video step 4 (and in Presentation › Video), choose
  **Animation: Motion graphics**. Each scene's animation is chosen from its own content:
  - title and closing: the words rise in one by one, the orange bar draws, the logo pops
  - one number (e.g. "Steel up 8%"): a big counter that counts up
  - several numbers (e.g. supplier quotes): a bar chart that grows. For costs and prices, the **lowest**
    value (the best quote) is in orange.
  - a picture or screenshot: shown whole on a card, revealed, then a slow camera push-in
  - points: each one appears **when the voice says it**
  - every scene ends with a short push-out, and a thin line runs across the top so the picture never freezes
  - with library music, every cut lands **on the beat**
- Ideas follow huashu-motion (MIT, github.com/alchaincyf/huashu-motion): pick the motion from the content,
  anchor reveals to the narration, cut on the beat. The code is our own and runs offline, with no AI agent.
- Classic slides are still available; existing projects keep their look until you switch.

## 1.5.2 — 2026-11-14
- Back to **port 8000** (http://localhost:8000), so Design to Cost and other software on port 8080 can run
  at the same time. Version 1.5.1 used port 8080; update your bookmarks back to :8000.

## 1.5.1 — 2026-11-14
- The app used port 8080 (changed back in 1.5.2).

## 1.5.0 — 2026-11-14
- **New: Make a video** (`/make`), a guided page in four steps:
  1. **Source:** a PowerPoint, pictures, a document (PDF, Word, text, HTML), a web link, pasted text or just an idea.
  2. **Script, scene by scene:** the local AI writes it (or an offline first draft); edit, remove scenes,
     rewrite with AI, add AI pictures.
  3. **Voice-over:** any installed voice, including your cloned voice; hear it first.
  4. **Video type:** YouTube 16:9, Instagram Reel / YouTube Shorts 9:16, corporate video (logo intro and outro,
     corporate music, captions) or LinkedIn square 1:1.
- **New: My projects** (`/projects`): every project with its videos, PowerPoint and subtitles. Play, download,
  continue, or delete. Each finished video is kept with its type and date, so older versions are not lost.
- The Video & Voice Studio now opens in light (white) mode, even when Windows is in dark mode.
  The ◐ button still switches to dark if you want it.
- Fix: pages no longer run off the right edge of the screen.
- New package: `pypdfium2` (reads PDF pages). `update_windows.bat` installs it automatically.

## 1.4.3 — 2026-11-14
- Fix: `update_windows.bat` said "Update FAILED" after a successful update when the old
  `setup_windows.bat` was already gone. The files were updated; only the final message was wrong.

## 1.4.2 — 2026-11-14
- Local AI: if `llama3.2:3b` is not downloaded, the app now uses a suitable model you already have in
  Ollama (for example `qwen3.5:4b` or `qwen3:8b`). Qwen 3 models answer directly (no "thinking" text).
- Updater: a broken or half-downloaded update ZIP is deleted, so the next run downloads a fresh copy.

## 1.4.1 — 2026-11-14
- Clearer file names: **`setup_windows.bat` is now `install_once.bat`** (run it once, or again to
  add an option such as `ai`, `images`, `clone`). Every day you open the app with
  **`start_windows.bat`**, as before. `update_windows.bat` removes the old `setup_windows.bat`.

## 1.4.0 — 2026-11-13
Local AI, all on your laptop, with no API key:
- **PPT → corporate video:** the AI writes the narration from every slide (title, points, PPT
  speaker notes), in 28 languages. It uses Ollama with Llama 3.2 3B (commercial use allowed).
- **Dubbing:** one click makes a translated copy of a project, voiced in your cloned voice (or a
  stock voice of that language). You check it, then render.
- **Your recordings:** background-noise cleanup, and exact captions from what you actually said (Whisper).
- **Music library:** music beds composed by the app in 5 moods, free of copyright, plus sound
  effects and an optional "whoosh" at each slide change.
- **Studio, write scenes from an idea:** from a short clip up to **long cinematic videos (about 8 minutes,
  55 scenes)**. The AI plans the story first, then writes it in parts.
- **Studio, picture creator:** a picture for every scene from a prompt, using Stable Diffusion LCM on
  OpenVINO with your Intel graphics.
- New install options: `setup_windows.bat ai` and `setup_windows.bat images`.
- Fix: scene thumbnails refresh when a picture changes.

## 1.3.0 — 2026-11-04
- Refresh both workspaces with a branded home prompt, sidebar navigation, and task-specific entry points while preserving the Design to Cost logo and product name.
- Add an original ready-to-try sample picture and narrated-video workflow in the main app and Video & Voice Studio.
- Make the Studio offline-first: remove hosted voice services, API-key fields, and configurable remote TTS endpoints. Only the local app voice server can generate exportable narration; built-in browser voices remain preview-only.
- **My cloned voice in the Studio:** the local voice server now offers your own cloned voice (23 languages incl. Hindi), using the voice sample recorded once in the Presentation app. No API key, no internet.
- Ask before downloading the optional MP4/MP3 converter; WebM, WAV, and subtitles remain available without it.
- Document unavailable offline categories and update the end-to-end coverage for the sample voice-over export.

## 1.2.0 — 2026-11-01
- **New: Video & Voice Studio** web page (`/studio/`, also hostable on GitHub Pages):
  - 5 templates; script → scenes.
  - Voices: browser preview or the local voice server.
  - Exports: WebM, MP4, WAV, MP3 and SRT; 10-minute limit.
- New: OpenAI-compatible speech endpoint `/v1/audio/speech` in the local app.
- New: software version shown in the app, plus `backup_windows.bat` and `update_windows.bat`.
- New: automatic tests on GitHub (CI), and GitHub Pages hosting.

## 1.1.1 — 2026-10-25
- Setup copes with slow or unstable internet (longer timeouts, automatic retries).

## 1.1.0 — 2026-10-24
- Design to Cost theme and DC logo everywhere.
- Video length limit of 15 minutes.
- Voice clone (Chatterbox, 23 languages incl. Hindi) and a gender filter for voices.
- Presenter in the corner: your own webcam or phone recording per slide, or your photo.
- Logo intro/outro; Reels 9:16, square 1:1 and short-clip exports.

## 1.0.0 — 2026-10-18
- First release:
  - Screenshots + notes → branded PowerPoint, with an editable narration script.
  - Offline voice-over (Kokoro / Piper / eSpeak / Windows voices).
  - MP4 with subtitles and music.
  - Local web page, which also works from a phone.

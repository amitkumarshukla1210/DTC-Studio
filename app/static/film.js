// 6 · Film: a story → a finished short film, with video editing (order, length, camera, cuts, music, lines,
// overlays, own pictures, quick preview). Uses helpers from tools.js (api, $, esc, toast, startJob, waitJob).
let filmId = null;
let film = null;            // the story being edited
let filmShotsMade = {};
let filmClips = {};
let filmTalking = [];
let filmAction = [];
let filmDirty = false;
const MOVES = { push: "Push in", slowzoom: "Slow zoom", hold: "Hold (almost still)", pan: "Pan", track: "Tracking",
  aerial: "Aerial glide", orbit: "Orbit", pullback: "Pull back" };
const MOODS = { "": "No music (silence)", desi_comedy: "Desi comedy (tabla, sitar)", desi_calm: "Desi calm (tanpura, flute)",
  desi_epic: "Desi epic (dhol, cliffhanger)", action: "Action (war drums, chase, fight)", thriller: "Hard suspense (danger)", comedy: "Comedy", suspense: "Suspense", cinematic: "Cinematic",
  calm: "Calm", documentary: "Documentary", corporate: "Corporate", tech: "Tech" };
const SFX = ["notify", "send", "buzz", "typing", "pop", "sting", "chime", "whoosh", "rise", "impact", "click", "birds", "river", "jungle", "wind", "roar", "growl", "heartbeat"];

const opt = (obj, sel) => Object.entries(obj).map(([k, v]) => `<option value="${esc(k)}"${k === (sel ?? "") ? " selected" : ""}>${esc(v)}</option>`).join("");
const speakers = () => Object.fromEntries(Object.entries(film.cast || { N: { name: "Narrator" } }).map(([k, v]) => [k, v.name || k]));

async function filmLoadList() {
  const r = await api("/api/films");
  $("#filmStart").innerHTML = Object.entries(r.examples).map(([k, t]) =>
    `<button class="btn btn-outline" data-filmex="${esc(k)}">✨ Start from the example: ${esc(t)}</button>`).join("");
  $("#filmList").innerHTML = r.films.map((f) => `<div class="film-item"><span><b>${esc(f.title)}</b>
      <span class="muted"> · ${f.pictures} of ${f.shots} shots drawn${f.videos.length ? " · " + f.videos.length + " video(s)" : ""}</span></span>
      <button class="btn btn-primary small" data-filmopen="${esc(f.id)}">Open</button></div>`).join("")
    || '<p class="muted">No films yet — start from the example above.</p>';
}

async function filmOpen(id) {
  filmId = id;
  const r = await api(`/api/films/${id}`);
  film = r.story;
  film.mix = { music: 1, ambience: 1, effects: 1, subtitles: true, ...(film.mix || {}) };
  filmShotsMade = Object.fromEntries(r.shots.map((s) => [s.id, s.made]));
  filmClips = Object.fromEntries(r.shots.map((s) => [s.id, s.clip]));
  filmTalking = r.talking || [];
  filmAction = r.action || [];
  const nc = Object.values(filmClips).filter(Boolean).length;
  $("#filmTalkInfo").textContent = `${filmAction.length} action shots · ${filmTalking.length} speaking shots · ` +
    `${nc} of ${r.shots.length} shots have a moving clip`;
  filmDirty = false;
  $("#filmBox").classList.remove("hidden");
  $("#filmTitle").textContent = film.title + (film.part ? " — " + film.part : "");
  $("#filmCopy3d").classList.toggle("hidden", film.style === "3d");
  filmRender();
  filmShowResult(r.result);
}

function filmInfo() {
  const made = film.shots.filter((s) => filmShotsMade[s.id]).length;
  const secs = film.shots.reduce((n, s) => n + (+s.secs || 4), 0);
  $("#filmInfo").textContent = `${film.shots.length} shots · ${made} drawn · ${film.shots.reduce((n, s) => n + (s.lines || []).length, 0)} spoken lines` +
    ` · at least ${Math.floor(secs / 60)}:${String(Math.round(secs % 60)).padStart(2, "0")} long` + (filmDirty ? " · ✱ unsaved changes" : "");
}

function overlayText(ov) {
  if (!ov) return "";
  if (ov === "profile") return "profile card";
  return Array.isArray(ov) ? (ov[0] === "dm" ? ov[2] : ov[1] || "") : "";
}

function filmRender() {
  const sp = speakers();
  $("#filmMix").innerHTML = `
    <label>Music <input type="range" min="0" max="2" step="0.1" value="${film.mix.music}" data-mix="music"></label>
    <label>Jungle & wind <input type="range" min="0" max="2" step="0.1" value="${film.mix.ambience}" data-mix="ambience"></label>
    <label>Effects <input type="range" min="0" max="2" step="0.1" value="${film.mix.effects}" data-mix="effects"></label>
    <label class="check"><input type="checkbox" data-mix="subtitles" ${film.mix.subtitles ? "checked" : ""}> Hindi subtitles</label>`;
  $("#filmShots").innerHTML = film.shots.map((s, i) => {
    const made = filmShotsMade[s.id];
    const ovKind = !s.overlay ? "" : s.overlay === "profile" ? "profile" : s.overlay[0];
    return `<div class="film-shot" data-i="${i}">
      ${filmClips[s.id] ? `<video src="/media/films/${filmId}/clips/${esc(s.id)}.mp4" controls muted preload="metadata"></video>`
        : made ? `<img src="/media/films/${filmId}/${esc(s.id)}.png?v=${Date.now()}" alt="" loading="lazy">` : `<div class="ph">Shot ${i + 1} — not drawn yet</div>`}
      <div class="meta">
        <div class="row wrap"><b>${i + 1}.</b>
          <button class="btn btn-outline small" data-fe="up" title="Move earlier">↑</button>
          <button class="btn btn-outline small" data-fe="down" title="Move later">↓</button>
          <button class="btn btn-outline small" data-fe="dup" title="Duplicate">⧉</button>
          <button class="btn btn-outline small danger" data-fe="del" title="Delete this shot">✂</button></div>
        <label>Who <input data-f="who" value="${esc(s.who || "")}" placeholder="Character name, or empty for a scene"></label>
        <label>What happens (picture) <textarea data-f="pic" rows="3">${esc(s.pic || "")}</textarea></label>
        <div class="grid-2">
          <label>Seconds (at least) <input type="number" min="1" max="60" step="0.5" data-f="secs" value="${s.secs || 4}"></label>
          <label>Camera <select data-f="move">${opt(MOVES, s.move || "push")}</select></label>
          <label>Into this shot <select data-f="cut">${opt({ cut: "Cut", dissolve: "Dissolve" }, s.cut || "cut")}</select></label>
          <label>Music <select data-f="music">${opt(MOODS, s.music || "")}</select></label>
        </div>
        <label>Phone screen <select data-f="ovkind">${opt({ "": "None", status: "Status text", dm: "Message", profile: "Profile card" }, ovKind)}</select></label>
        ${ovKind && ovKind !== "profile" ? `<textarea data-f="ovtext" rows="2">${esc(overlayText(s.overlay))}</textarea>` : ""}
        <div class="lines">${(s.lines || []).map(([k, t], n) => `<div class="line-edit">
            <select data-line="${n}" data-lf="spk">${opt(sp, k)}</select>
            <textarea data-line="${n}" data-lf="text" rows="2">${esc(t)}</textarea>
            <button class="btn btn-outline small danger" data-delline="${n}" title="Remove this line">✕</button></div>`).join("")}
          <button class="btn btn-outline small" data-addline>＋ Line</button></div>
        <div class="muted small">Sounds: ${(s.sfx || []).map(([t, n]) => `${esc(n)} @${t}s`).join(", ") || "none"}
          <select data-addsfx><option value="">＋ sound</option>${SFX.map((x) => `<option>${x}</option>`).join("")}</select></div>
        <div class="row wrap">
          ${made ? `<button class="btn btn-outline small" data-filmredo="${esc(s.id)}" title="Draw this shot again next time">↻ Draw again</button>` : ""}
          ${filmClips[s.id] ? `<span class="muted small">🎬 moving clip</span><button class="btn btn-outline small danger" data-clipdel="${esc(s.id)}" title="Use the still picture again">✕ Clip</button>`
            : filmTalking.includes(s.id) ? `<span class="muted small" title="Can get a talking clip (Export for talking video)">🗣?</span>`
            : filmAction.includes(s.id) ? `<span class="muted small" title="Can get an action clip (Export action shots)">🏃?</span>` : ""}
          <label class="btn btn-outline small">⬆ My own picture<input type="file" accept="image/*" class="visually-hidden" data-shotpic="${esc(s.id)}"></label>
        </div>
      </div></div>`;
  }).join("") + `<button class="btn btn-outline" data-fe="add">＋ Add a shot at the end</button>`;
  $("#filmJson").value = JSON.stringify(film, null, 1);
  filmInfo();
}

function filmChanged() { filmDirty = true; filmInfo(); $("#filmJson").value = JSON.stringify(film, null, 1); }

async function filmSave() {
  await api(`/api/films/${filmId}`, { method: "PUT", json: { story: film } });
  filmDirty = false; filmInfo();
}

function filmShowResult(res) {
  if (!res) { $("#filmResult").innerHTML = ""; return; }
  $("#filmResult").innerHTML = res.preview
    ? `<h3 class="sub">▶ Quick preview (${Math.round(res.seconds)} s, half size)</h3><video controls src="${res.preview}?v=${Date.now()}"></video>`
    : `<h3 class="sub">✅ Your film (${Math.round(res.seconds)} seconds)</h3>
    ${res["16x9"] ? `<video controls src="${res["16x9"]}?v=${Date.now()}"></video><p><a class="btn btn-primary small" href="${res["16x9"]}?dl=1">⬇ Download 16:9 (YouTube)</a></p>` : ""}
    ${res["9x16"] ? `<video controls class="vertical" src="${res["9x16"]}?v=${Date.now()}"></video><p><a class="btn btn-outline small" href="${res["9x16"]}?dl=1">⬇ Download 9:16 (Reels / Shorts)</a></p>` : ""}`;
}

async function filmRun(path, json, done) {
  if (filmDirty) await filmSave();
  $("#filmGo").disabled = $("#filmPreview").disabled = true;
  try {
    await startJob(path, { method: "POST", json }, $("#filmProg"));
    const r = await waitJob($("#filmProg"));
    filmShowResult(r);
    toast(done);
    await filmOpen(filmId);
    filmShowResult(r);
  } catch (e) { toast(e.message, !/stopped/i.test(e.message)); }
  finally { $("#filmGo").disabled = $("#filmPreview").disabled = false; }
}

document.addEventListener("click", async (e) => {
  const ex = e.target.closest("[data-filmex]");
  if (ex) {
    const r = await api("/api/films", { method: "POST", json: { example: ex.dataset.filmex } });
    await filmLoadList(); return filmOpen(r.id);
  }
  const op = e.target.closest("[data-filmopen]"); if (op) return filmOpen(op.dataset.filmopen);
  const redo = e.target.closest("[data-filmredo]");
  if (redo) { await api(`/api/films/${filmId}/shots/${redo.dataset.filmredo}/redo`, { method: "POST" });
    filmShotsMade[redo.dataset.filmredo] = false; filmRender();
    return toast("This shot will be drawn again when you click Make the film"); }
  const cd = e.target.closest("[data-clipdel]");
  if (cd) { await api(`/api/films/${filmId}/shots/${cd.dataset.clipdel}/clip`, { method: "DELETE" });
    return filmOpen(filmId); }
  const card = e.target.closest(".film-shot");
  const fe = e.target.closest("[data-fe]");
  if (fe && film) {
    const i = card ? +card.dataset.i : -1, sh = film.shots;
    if (fe.dataset.fe === "up" && i > 0) [sh[i - 1], sh[i]] = [sh[i], sh[i - 1]];
    else if (fe.dataset.fe === "down" && i < sh.length - 1) [sh[i + 1], sh[i]] = [sh[i], sh[i + 1]];
    else if (fe.dataset.fe === "dup") sh.splice(i + 1, 0, { ...JSON.parse(JSON.stringify(sh[i])), id: sh[i].id + "_b" + Date.now() % 1000 });
    else if (fe.dataset.fe === "del") { if (!confirm("Delete this shot from the film?")) return; sh.splice(i, 1); }
    else if (fe.dataset.fe === "add") sh.push({ id: "shot_" + Date.now() % 100000, who: "", pic: "Describe what happens in this shot",
      lines: [], secs: 4, move: "push", music: sh.length ? sh[sh.length - 1].music : "desi_comedy" });
    filmChanged(); return filmRender();
  }
  if (e.target.closest("[data-addline]") && card) {
    const s = film.shots[+card.dataset.i]; (s.lines = s.lines || []).push([Object.keys(speakers())[0] || "N", ""]);
    filmChanged(); return filmRender();
  }
  const dl = e.target.closest("[data-delline]");
  if (dl && card) { film.shots[+card.dataset.i].lines.splice(+dl.dataset.delline, 1); filmChanged(); return filmRender(); }
});

document.addEventListener("change", async (e) => {
  if (!film) return;
  const t = e.target, card = t.closest(".film-shot");
  if (t.dataset.mix) {
    film.mix[t.dataset.mix] = t.type === "checkbox" ? t.checked : +t.value; return filmChanged();
  }
  if (t.id === "filmTalkImport" && t.files[0]) {
    const fd = new FormData(); fd.append("file", t.files[0]);
    try { const r = await api(`/api/films/${filmId}/talking/import`, { method: "POST", body: fd });
      toast(`${r.imported.length} clip(s) added (${r.imported.join(", ")}) — click Quick preview or Make the film`); await filmOpen(filmId); }
    catch (err) { toast(err.message, true); }
    t.value = ""; return;
  }
  if (t.dataset.shotpic) {
    const fd = new FormData(); fd.append("file", t.files[0]);
    try { await api(`/api/films/${filmId}/shots/${t.dataset.shotpic}/picture`, { method: "POST", body: fd });
      filmShotsMade[t.dataset.shotpic] = true; filmRender(); toast("Your picture is used for this shot"); }
    catch (err) { toast(err.message, true); }
    return;
  }
  if (!card) return;
  const s = film.shots[+card.dataset.i];
  if (t.dataset.addsfx !== undefined && t.value) { (s.sfx = s.sfx || []).push([0.3, t.value]); filmChanged(); return filmRender(); }
  if (t.dataset.lf) {
    const n = +t.dataset.line;
    s.lines[n][t.dataset.lf === "spk" ? 0 : 1] = t.value; return filmChanged();
  }
  const f = t.dataset.f; if (!f) return;
  if (f === "secs") s.secs = +t.value;
  else if (f === "ovkind") {
    const text = overlayText(s.overlay);
    s.overlay = !t.value ? null : t.value === "profile" ? "profile" : t.value === "dm" ? ["dm", "S", text] : ["status", text];
    filmChanged(); return filmRender();
  } else if (f === "ovtext") {
    if (Array.isArray(s.overlay)) s.overlay[s.overlay[0] === "dm" ? 2 : 1] = t.value;
  } else if (f === "music") s.music = t.value || null;
  else s[f] = t.value;
  filmChanged();
});

if (document.body.dataset.tool === "film") {
  $("#filmGo").onclick = () => {
    const f = $("#filmFormats").value;
    filmRun(`/api/films/${filmId}/make`, { pictures: $("#filmPics").value, formats: f === "both" ? ["16:9", "9:16"] : [f] },
      "Your film is ready — it is also in My media");
  };
  $("#filmPreview").onclick = () => filmRun(`/api/films/${filmId}/preview`, {}, "Preview ready — shots not drawn yet show as grey cards");
  $("#filmTalkExport").onclick = async () => {
    if (filmDirty) await filmSave();
    try {
      await startJob(`/api/films/${filmId}/talking/export`, { method: "POST", json: {} }, $("#filmProg"));
      const r = await waitJob($("#filmProg"));
      toast(`${r.shots} speaking shots (${r.minutes} min) ready`);
      location.href = r.zip;
    } catch (err) { toast(err.message, !/stopped/i.test(err.message)); }
  };
  $("#filmActionExport").onclick = async () => {
    if (filmDirty) await filmSave();
    try {
      await startJob(`/api/films/${filmId}/action/export`, { method: "POST", json: {} }, $("#filmProg"));
      const r = await waitJob($("#filmProg"));
      toast(`${r.shots} action shots (${r.ids.join(", ")}) ready — run action_video.ipynb on Kaggle or Colab`);
      location.href = r.zip;
    } catch (err) { toast(err.message, !/stopped/i.test(err.message)); }
  };
  $("#filmActionSound").onclick = async () => {
    try {
      if (filmDirty) await filmSave();
      await api(`/api/films/${filmId}/action-sound`, { method: "POST", json: {} });
      await filmOpen(filmId);
      toast("Action-movie sound added — click 🎬 Make the film (pictures are not drawn again)");
    } catch (err) { toast(err.message, true); }
  };
  $("#filmCopy3d").onclick = async () => {
    if (!confirm("Make a new film with the same story and voices, drawn again in 3D animation style?\n\n" +
      "First 3D characters are made from your saved characters, then all pictures are drawn on this laptop " +
      "(several hours — use Pictures: Quick for about half the time). This film stays as it is.")) return;
    try {
      if (filmDirty) await filmSave();
      const r = await api(`/api/films/${filmId}/copy3d`, { method: "POST", json: {} });
      await filmLoadList();
      await filmOpen(r.id);
      toast("3D animation version created — click 🎬 Make the film to draw it");
    } catch (err) { toast(err.message, true); }
  };
  $("#filmSaveEdits").onclick = async () => { try { await filmSave(); toast("Changes saved"); } catch (err) { toast(err.message, true); } };
  $("#filmSave").onclick = async () => {
    try { film = JSON.parse($("#filmJson").value); } catch (err) { return toast("The story text has a mistake: " + err.message, true); }
    try { await filmSave(); toast("Story saved"); filmRender(); } catch (err) { toast(err.message, true); }
  };
  window.addEventListener("beforeunload", (e) => { if (filmDirty) { e.preventDefault(); e.returnValue = ""; } });
  filmLoadList().then(async () => {
    const first = document.querySelector("[data-filmopen]");
    if (first) await filmOpen(first.dataset.filmopen);
  }).catch((e) => toast(e.message, true));
}

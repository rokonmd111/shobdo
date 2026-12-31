"use strict";
const $ = (s) => document.querySelector(s);
const clamp = (v, a, z) => Math.min(z, Math.max(a, v));
const pad = (n) => String(n).padStart(2, "0");
const base = (p) => p.split(/[\\/]/).pop();
const gb = (n) => (n / 1e9).toFixed(2) + " GB";
const clock = (t) => { const c = Math.round(t * 100); return `${pad(Math.floor(c / 6000))}:${pad(Math.floor(c / 100) % 60)}.${pad(c % 100)}`; };
const long = (t) => { const s = Math.round(t); return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${pad(s % 60)} s`; };

async function api(name, data = {}) {
  let r;
  try { r = await fetch("api/" + name, { method: "POST", body: JSON.stringify(data) }); }
  catch { throw new Error("Shobdo stopped working. Close it and open it again."); }
  const d = await r.json();
  if (!r.ok) throw new Error(d.error);
  return d;
}

let toastTimer;
function toast(text, label, action) {
  const t = $("#toast"), b = t.querySelector("button");
  t.querySelector("span").textContent = text;
  b.hidden = !label; b.textContent = label || ""; b.onclick = action || null;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), label ? 9000 : 5500);
}
const fail = (e) => toast(e.message);
function ask(text, yes) {
  const d = $("#ask"), [no, ok] = d.querySelectorAll("button");
  d.querySelector("p").textContent = text; ok.textContent = yes;
  return new Promise((done) => {
    no.onclick = () => d.close("no"); ok.onclick = () => d.close("yes");
    d.returnValue = "no";
    d.onclose = () => done(d.returnValue === "yes");
    d.showModal();
  });
}

/* ---------- moving between screens ---------- */
let S = null, view = "home", P = null, seenJob = null;
function go(v) {
  view = v;
  if (v !== "home") player.pause();
  $("#home").hidden = v !== "home" || !!P;
  $("#studio").hidden = v !== "home" || !P;
  $("#history").hidden = v !== "history";
  $("#settings").hidden = v !== "settings";
  document.querySelectorAll("nav button").forEach((b) => (b.dataset.go === v ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")));
  if (v === "history") history();
  if (v === "home" && P) resize();
}
document.querySelectorAll("[data-go]").forEach((b) => (b.onclick = () => go(b.dataset.go)));

/* ---------- state from the app, asked for again and again ---------- */
let fast = 0;
async function poll() {
  try { S = await api("state"); paint(); } catch (e) { fail(e); }
  const busy = S && (["download", "check", "copy", "test"].includes(S.model.state) || (S.job && S.job.state === "run"));
  setTimeout(poll, busy || Date.now() < fast ? 300 : 1200);
}
function paint() {
  const m = S.model, ready = m.state === "ready", j = S.job;
  $("#dot").hidden = ready;
  $("#need").hidden = ready;
  const going = ["download", "check", "copy", "test"].includes(m.state);
  $("#need-title").textContent = going ? "The speech model is being set up" : m.found ? "The speech model is not set up" : "The speech model is not on this PC yet";
  $("#need-text").textContent = going ? "You can choose your files while you wait." : m.found ? "It is already on this PC. Open Settings to use it." : "Download it once in Settings. It is 1.26 GB.";
  S.dropped.forEach(place);
  /* making subtitles */
  const run = j && j.state === "run";
  $(".start").hidden = run; $(".work").hidden = !run;
  if (run) {
    const order = ["read", "load", "listen", "align"], at = order.indexOf(j.stage);
    document.querySelectorAll("#stages li").forEach((li, i) => (li.className = i < at ? "ok" : i === at ? "now" : ""));
    const part = Math.round([3, 8, 12, 92][at] + j.part * [5, 0, 80, 8][at]);
    $("#work-name").textContent = j.name;
    $("#work-bar").style.width = part + "%";
    $("#work-bar").parentNode.setAttribute("aria-valuenow", part);
    $("#work-info").textContent = `${part}%, on the ${j.device === "gpu" ? "graphics card" : "processor"}`;
    seenJob = j.id;
  } else if (j && seenJob === j.id) {
    seenJob = null;
    if (j.state === "done") { files.audio = files.script = ""; slots(); open(j.id, true).catch(fail); }
    if (j.state === "error") { $("#start-error").textContent = j.error; if (j.detail) console.error(j.detail); }
  }
  settings(m, ready, going);
}

/* ---------- home ---------- */
const files = { audio: "", script: "" };
const kinds = { audio: /\.(wav|mp3|m4a|aac|flac|ogg|opus|wma|mp4|mkv|mov|webm)$/i, script: /\.(txt|docx)$/i };
function slots() {
  for (const k of ["audio", "script"]) {
    const el = $("#slot-" + k), [name, hint] = [el.querySelector("b"), el.querySelector("span")];
    el.classList.toggle("full", !!files[k]);
    name.textContent = files[k] ? base(files[k]) : k === "audio" ? "Voice file" : "Script file";
    hint.textContent = files[k] ? "Click to choose another" : "Drop it here, or click to choose";
    el.querySelector("small").hidden = !!files[k];
  }
  $("#start-error").textContent = "";
}
function place(path) {
  const k = Object.keys(kinds).find((k) => kinds[k].test(path));
  if (!k) return toast(`${base(path)} is not a voice or script file that Shobdo can read.`);
  if (P || view !== "home") { close(); go("home"); }
  files[k] = path; slots();
}
for (const k of ["audio", "script"]) $("#slot-" + k).onclick = () => pick(k, (p) => { files[k] = p; slots(); });
$("#make").onclick = async () => {
  const err = $("#start-error");
  err.textContent = !files.audio && !files.script ? "Choose a voice file and a script file first." : !files.audio ? "Choose the voice file first." : !files.script ? "Choose the script file first." : "";
  if (err.textContent) return;
  try { const j = await api("start", files); seenJob = j.id; S.job = j; paint(); fast = Date.now() + 3000; } catch (e) { err.textContent = e.message; }
};
$("#cancel").onclick = () => api("cancel").catch(fail);
let leave;
addEventListener("dragover", (e) => { e.preventDefault(); document.body.classList.add("dragging"); clearTimeout(leave); leave = setTimeout(() => document.body.classList.remove("dragging"), 250); });
addEventListener("drop", (e) => {
  e.preventDefault(); document.body.classList.remove("dragging"); fast = Date.now() + 4000;
  [150, 500, 1000].forEach((t) => setTimeout(async () => { try { S = await api("state"); paint(); } catch {} }, t));
});

/* ---------- settings ---------- */
function settings(m, ready, going) {
  const label = { missing: "Not on this PC", download: "Downloading", paused: "Download paused", check: "Checking the file", copy: "Copying", test: "Testing this PC", ready: "Ready" }[m.state];
  const st = $("#m-state"), pct = Math.floor((m.done / m.size) * 100);
  st.textContent = ["download", "paused", "check", "copy"].includes(m.state) ? `${label}, ${pct}%` : label;
  st.classList.toggle("good", ready);
  $("#m-barbox").hidden = ready || m.state === "missing";
  $("#m-bar").style.width = (m.state === "test" ? 100 : pct) + "%";
  $("#m-barbox").setAttribute("aria-valuenow", pct);
  let info = "";
  if (m.state === "missing") info = m.found ? "The model is already on this PC. Shobdo can use it, with no download." : "One download of 1.26 GB. Shobdo then checks it and sets everything up by itself.";
  if (m.local && ["copy", "check"].includes(m.state)) info = "The model was already on this PC, so nothing is downloaded.";
  if (m.state === "download") {
    info = `${gb(m.done)} of ${gb(m.size)}`;
    if (m.speed > 1000) { const s = (m.size - m.done) / m.speed; info += `, ${(m.speed / 1e6).toFixed(1)} MB/s, ${s < 50 ? "less than a minute" : s < 90 ? "about a minute" : "about " + Math.ceil(s / 60) + " min"} left`; }
    else info += ", waiting for the connection";
  }
  if (m.state === "paused") info = `${gb(m.done)} of ${gb(m.size)} is saved. It continues from there.`;
  if (m.state === "test") info = "Finding out whether the graphics card or the processor is faster.";
  if (ready) info = `${gb(m.size)}, runs on the ${S.device === "gpu" ? "graphics card" : "processor"}`;
  $("#m-info").textContent = info;
  $("#m-error").textContent = m.error;
  const b = $("#m-main");
  b.hidden = ready || ["check", "copy", "test"].includes(m.state);
  b.textContent = m.found && !going ? "Use the model on this PC" : { missing: "Download model", download: "Pause", paused: "Resume" }[m.state] || "";
  b.classList.toggle("main", m.state !== "download");
  b.onclick = () => model(m.state === "download" ? "pause" : "start");
  $("#m-file").hidden = ready || going;
  $("#m-delete").hidden = !(ready || m.state === "paused");
  $("#m-delete").textContent = ready ? "Delete model" : "Delete download";
  $("#m-folder").textContent = m.folder;
  $("#gpu").textContent = !S.gpu ? "No graphics card found." : !ready ? `Found: ${S.gpu}` : S.gpu_ok ? S.gpu : `${S.gpu} cannot run the model, so the processor does it.`;
  document.querySelectorAll("#run button").forEach((x) => {
    x.setAttribute("aria-pressed", x.dataset.v === S.run_on);
    x.hidden = x.dataset.v === "gpu" && ready && !S.gpu_ok;
  });
  $("#srt").textContent = S.srt_folder || "Next to the voice file";
  $("#srt-near").hidden = !S.srt_folder;
  $("#ver").textContent = "Shobdo " + S.version;
}
async function model(act, path) { try { S = await api("model", { do: act, path }); paint(); fast = Date.now() + 3000; } catch (e) { fail(e); } }
const pick = async (kind, then) => { try { const { path } = await api("pick", { kind }); if (path) then(path); } catch (e) { fail(e); } };
$("#m-file").onclick = () => pick("model", (p) => model("file", p));
$("#m-move").onclick = () => pick("folder", (p) => model("folder", p));
$("#m-delete").onclick = async () => { if (await ask("Delete the speech model from this PC? You need to set it up again before you can make more subtitles.", "Delete")) model("delete"); };
const setting = async (d) => { try { S = await api("settings", d); paint(); } catch (e) { fail(e); } };
document.querySelectorAll("#run button").forEach((b) => (b.onclick = () => setting({ run_on: b.dataset.v })));
$("#srt-near").onclick = () => setting({ srt_folder: "" });
$("#srt-pick").onclick = () => pick("folder", (p) => setting({ srt_folder: p }));

/* ---------- history ---------- */
async function history() {
  let all;
  try { all = await api("projects"); } catch (e) { return fail(e); }
  const list = $("#list"); list.textContent = "";
  if (!all.length) { const p = document.createElement("p"); p.className = "empty"; p.textContent = "Nothing here yet. Subtitles you make appear in this list."; list.append(p); }
  for (const p of all) {
    const row = document.createElement("div"), box = document.createElement("div"), b = document.createElement("b"), i = document.createElement("span");
    row.className = "item"; i.className = "muted"; b.textContent = p.name;
    i.textContent = `${new Date(p.made * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}, ${long(p.length)}, ${p.count.toLocaleString()} words, ${Math.max(1, Math.round(p.size / 1e6))} MB`;
    box.append(b, i);
    const o = document.createElement("button"), d = document.createElement("button");
    o.className = "btn"; o.textContent = "Open"; o.onclick = () => open(p.id).catch(fail);
    d.className = "btn quiet"; d.textContent = "Delete"; d.setAttribute("aria-label", "Delete " + p.name);
    d.onclick = async () => {
      if (!(await ask(`Delete "${p.name}" from History? The voice, the script and exported SRT files stay where they are.`, "Delete"))) return;
      if (P && P.id === p.id) close();
      try { await api("remove", { id: p.id }); } catch (e) { fail(e); }
      history();
    };
    row.append(box, o, d); list.append(row);
  }
}

/* ---------- studio ---------- */
const wave = $("#wave"), map = $("#map"), player = new Audio();
let W = [], peaks = null, chips = [], sel = -1, on = -1, pps = 140, left = 0, undo = [], redo = [], mapCache = null, saveTimer = 0, dirty = false;
player.preload = "auto";

async function open(id, fresh) {
  await flush();
  const p = await api("open", { id });
  const r = await fetch(`project/${id}/peaks.bin`);
  if (!r.ok) throw new Error("This project's sound is no longer on this PC.");
  peaks = new Int8Array(await r.arrayBuffer());
  P = p; W = p.words; sel = on = -1; undo = []; redo = []; left = 0; mapCache = null;
  player.src = `project/${id}/audio.wav`;
  $("#p-name").textContent = p.name;
  spread(); $("#words").scrollTop = 0;
  buttons(); go("home"); select(-1);
  if (!p.fits) toast("The voice and the script do not match well. Check that they belong together.");
  else if (fresh) toast(`${W.length.toLocaleString()} words are ready. Export the SRT when you like.`, "Export SRT", exportSrt);
}
function close() { flush(); player.pause(); player.removeAttribute("src"); player.load(); stopClip(); P = null; W = []; }
$("#p-close").onclick = () => { close(); go("home"); };

function spread() {
  const box = $("#words"), y = box.scrollTop, all = document.createDocumentFragment();
  chips = W.map((w, i) => { const s = document.createElement("span"); s.textContent = w.w; s.dataset.i = i; if (w.c) s.className = "c"; all.append(s, " "); return s; });
  box.replaceChildren(all); box.scrollTop = y; on = -1;
}

/* saving */
function changed() { dirty = true; clearTimeout(saveTimer); saveTimer = setTimeout(() => flush().catch(fail), 500); }
async function flush() {
  clearTimeout(saveTimer);
  if (!dirty || !P) return;
  dirty = false;
  await api("save", { id: P.id, words: W });
}
async function exportSrt() {
  try {
    await flush();
    const { path } = await api("export", { id: P.id });
    const id = P.id;
    toast("Saved " + path, "Show in folder", () => api("reveal", { id }).catch(fail));
  } catch (e) { fail(e); }
}
$("#export").onclick = exportSrt;

/* sound */
let ctx = null, clip = null, clipAt = 0, clipFrom = 0, clipTo = 0;
function stopClip() { if (clip) { clip.onended = null; try { clip.stop(); } catch {} clip = null; } }
async function hear(a, z) {
  player.pause(); stopClip();
  const token = (hear.token = {}), id = P.id;
  a = Math.max(0, a); z = Math.min(P.length, z);
  const x = 44 + 2 * Math.floor(a * 16000), y = 44 + 2 * Math.floor(z * 16000) - 1;
  if (y <= x) return;
  ctx = ctx || new AudioContext();
  const data = new Int16Array(await (await fetch(`project/${id}/audio.wav`, { headers: { Range: `bytes=${x}-${y}` } })).arrayBuffer());
  if (hear.token !== token || !P || P.id !== id || !data.length) return;
  if (ctx.state === "suspended") await ctx.resume();
  const buf = ctx.createBuffer(1, data.length, 16000), ch = buf.getChannelData(0), n = data.length, f = Math.min(48, n >> 2);
  for (let i = 0; i < n; i++) ch[i] = (data[i] / 32768) * Math.min(1, i / f, (n - i) / f);
  clip = ctx.createBufferSource(); clip.buffer = buf; clip.connect(ctx.destination);
  clipAt = ctx.currentTime; clipFrom = a; clipTo = z;
  clip.onended = () => { clip = null; buttons(); };
  clip.start(); player.currentTime = a; buttons();
}
const playing = () => !player.paused || !!clip;
const now = () => (clip ? Math.min(clipTo, clipFrom + ctx.currentTime - clipAt) : player.currentTime || 0);
function toggle() {
  if (playing()) { hear.token = null; const t = now(); player.pause(); if (clip) { stopClip(); player.currentTime = t; } buttons(); }
  else { if (player.currentTime >= P.length - 0.05) player.currentTime = 0; player.play().catch(() => toast("The sound could not be played.")); }
}
player.onplay = player.onpause = player.onended = () => buttons();

function buttons() {
  const p = playing(), b = $("#b-play");
  b.querySelector("use").setAttribute("href", p ? "#i-pause" : "#i-play"); b.setAttribute("aria-label", p ? "Pause" : "Play");
  $("#b-undo").disabled = !undo.length; $("#b-redo").disabled = !redo.length;
  const n = W.filter((w) => w.c).length;
  $("#b-flag").hidden = !n; $("#b-flag").textContent = n === 1 ? "Check 1 word" : `Check ${n} words`;
  if (P) $("#p-info").textContent = `${W.length.toLocaleString()} words, ${long(P.length)}`;
}

/* choosing a word */
function find(t) { let a = 0, z = W.length - 1, r = -1; while (a <= z) { const m = (a + z) >> 1; if (W[m].s <= t) { r = m; a = m + 1; } else z = m - 1; } return r; }
function select(i, play, show = true) {
  if (sel >= 0 && chips[sel]) chips[sel].classList.remove("sel");
  sel = i;
  $("#pick").hidden = !P;
  const w = W[i], has = !!w;
  $("#k-word").textContent = has ? w.w : "";
  document.querySelectorAll(".edge").forEach((e) => (e.hidden = !has));
  editor.hidden = true; $("#k-word").hidden = $("#k-edit").hidden = $("#k-del").hidden = !has;
  $("#k-flag").hidden = !(has && w.c); $("#k-hint").hidden = has && !!w.c;
  $("#k-hint").textContent = has ? "Drag a word's edge on the waveform to fix its timing" : "Click a word to hear it, then drag its edges to fix the timing";
  if (!has) return;
  $("#k-s").textContent = clock(w.s); $("#k-e").textContent = clock(w.e);
  chips[i].classList.add("sel");
  if (show) { scrollChip(i); reveal(w.s, w.e); }
  if (play) hear(w.s, w.e).catch(fail);
}
function scrollChip(i) { const b = $("#words"), c = chips[i], y = c.offsetTop - b.offsetTop; if (y < b.scrollTop + 8 || y > b.scrollTop + b.clientHeight - 60) b.scrollTop = y - b.clientHeight / 3; }
function reveal(a, z) { const w = wave.clientWidth / pps; if (a < left + w * 0.06 || z > left + w * 0.94) left = clampLeft(a - w * 0.35); }
const clampLeft = (v) => clamp(v, 0, Math.max(0, (P ? P.length : 0) - wave.clientWidth / pps));
$("#words").onclick = (e) => { if (e.target.dataset.i) select(+e.target.dataset.i, true); };
$("#k-word").onclick = () => select(sel, true);
const step = (d) => { const from = sel >= 0 ? sel : find(now()); select(clamp(from + d, 0, W.length - 1), true); };
$("#b-prev").onclick = () => step(-1); $("#b-next").onclick = () => step(1); $("#b-play").onclick = toggle;
$("#b-flag").onclick = () => {
  let i = W.findIndex((w, k) => k > sel && w.c); if (i < 0) i = W.findIndex((w) => w.c);
  if (i >= 0) { select(i); hear(W[i].s - 0.7, W[i].e + 0.7).catch(fail); }
};
$("#k-ok").onclick = () => { remember([sel]); W[sel].c = 0; after([sel]); };

/* changing times, with undo */
const copy = (ids) => ids.map((i) => [i, W[i].s, W[i].e, W[i].c]);
function remember(ids, old) { undo.push(old || copy(ids)); if (undo.length > 500) undo.shift(); redo = []; }
function after(ids) { ids.forEach((i) => chips[i].classList.toggle("c", !!W[i].c)); select(sel, false, false); changed(); buttons(); }
function back(from, to) {
  const x = from.pop(); if (!x) return;
  if (x.all) { to.push({ all: W, sel }); W = x.all; spread(); sel = -1; select(clamp(x.sel, 0, W.length - 1)); changed(); buttons(); return; }
  to.push(copy(x.map((r) => r[0])));
  x.forEach(([i, s, e, c]) => Object.assign(W[i], { s, e, c }));
  select(x[0][0]); after(x.map((r) => r[0]));
}
$("#b-undo").onclick = () => back(undo, redo); $("#b-redo").onclick = () => back(redo, undo);
/* changing or removing the word itself: undo keeps the whole list */
function rewrite(list, i) { undo.push({ all: W, sel }); redo = []; W = list; spread(); sel = -1; select(clamp(i, 0, W.length - 1)); changed(); buttons(); }
const editor = $("#k-text");
function edit(yes) { editor.hidden = !yes; $("#k-word").hidden = yes; $("#k-edit").hidden = yes; if (yes) { editor.value = W[sel].w; editor.focus(); editor.select(); } }
$("#k-edit").onclick = () => edit(true);
editor.onkeydown = (e) => { e.stopPropagation(); if (e.key === "Enter") finish(); if (e.key === "Escape") { editor.value = W[sel].w; finish(); } };
editor.onblur = finish;
function finish() {
  if (editor.hidden) return;
  const t = editor.value.trim().replace(/\s+/g, " "), i = sel; edit(false);
  if (t && W[i] && t !== W[i].w) rewrite(W.map((w, k) => (k === i ? { ...w, w: t, c: 0 } : { ...w })), i);
}
$("#k-del").onclick = () => {
  if (W.length < 2) return;
  const i = sel, gone = W[i], list = W.filter((_, k) => k !== i).map((w) => ({ ...w }));
  /* the word before it keeps its end, the word after it takes over the time if it was touching */
  if (list[i] && list[i].s - gone.e < 0.006) list[i].s = gone.s;
  if (gone.c && list[i]) list[i].c = 0;
  rewrite(list, i);
};
const MIN = 0.04;
/* Move one edge. A neighbour that touches it moves along, so no gap or overlap appears. */
function edge(i, side, t) {
  const w = W[i], n = W[side === "s" ? i - 1 : i + 1];
  if (side === "s") {
    const joined = n && w.s - n.e < 0.006;
    w.s = clamp(t, n ? (joined ? n.s + MIN : n.e) : 0, w.e - MIN); if (joined) n.e = w.s;
  } else {
    const joined = n && n.s - w.e < 0.006;
    w.e = clamp(t, w.s + MIN, n ? (joined ? n.e - MIN : n.s) : P.length); if (joined) n.s = w.e;
  }
  w.s = Math.round(w.s * 1000) / 1000; w.e = Math.round(w.e * 1000) / 1000;
  if (n) { n.s = Math.round(n.s * 1000) / 1000; n.e = Math.round(n.e * 1000) / 1000; }
}
const near = (i, side) => [i, side === "s" ? i - 1 : i + 1].filter((k) => W[k]);
document.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => {
  const [side, dir] = b.dataset.n, ids = near(sel, side);
  remember(ids); edge(sel, side, W[sel][side] + (dir === "+" ? 0.02 : -0.02)); W[sel].c = 0; after(ids); hear(W[sel].s, W[sel].e).catch(fail);
}));

/* waveform */
const LANE = 44, widths = {}, font = (px) => `500 ${px}px Hind, "Nirmala UI", sans-serif`;
function grab(x, y) {
  const t = left + x / pps, i = find(t + 8 / pps);
  let best = null;
  for (let k = Math.max(0, i - 1); k <= Math.min(W.length - 1, i + 1); k++) for (const side of ["s", "e"]) {
    const d = Math.abs(W[k][side] - t) * pps;
    if (d < 7 && (!best || d < best.d - 0.01 || (d < best.d + 0.01 && k === sel))) best = { i: k, side, d };
  }
  return best;
}
const at = (x) => { const t = left + x / pps, i = find(t); return i >= 0 && t < W[i].e ? i : -1; };
let drag = null;
wave.onpointermove = (e) => {
  if (!P) return;
  if (!drag) { wave.style.cursor = grab(e.offsetX, e.offsetY) ? "ew-resize" : at(e.offsetX) >= 0 ? "pointer" : "text"; return; }
  if (Math.abs(e.offsetX - drag.x) < 2 && !drag.moved) return;
  if (drag.edge) {
    if (!drag.moved) { drag.moved = true; remember(null, drag.old); }
    edge(drag.edge.i, drag.edge.side, left + (e.offsetX - drag.off) / pps); W[drag.edge.i].c = 0;
    $("#k-s").textContent = clock(W[sel].s); $("#k-e").textContent = clock(W[sel].e);
  } else { drag.moved = true; left = clampLeft(drag.left - (e.offsetX - drag.x) / pps); }
};
wave.onpointerdown = (e) => {
  if (e.button || !P) return;
  wave.setPointerCapture(e.pointerId); wave.focus({ preventScroll: true });
  const g = grab(e.offsetX, e.offsetY);
  drag = { x: e.offsetX, left, edge: g, moved: false };
  if (g) { drag.old = copy(near(g.i, g.side)); drag.off = e.offsetX - (W[g.i][g.side] - left) * pps; select(g.i, false, false); }
};
wave.onpointerup = wave.onpointercancel = (e) => {
  const d = drag; drag = null;
  if (!d || !P) return;
  if (d.edge) { if (d.moved) { after(d.old.map((r) => r[0])); hear(W[sel].s, W[sel].e).catch(fail); } return; }
  if (d.moved || e.type === "pointercancel") return;
  const i = at(e.offsetX);
  if (i >= 0) return select(i, true, false), scrollChip(i);
  const was = !player.paused; stopClip(); player.currentTime = clamp(left + e.offsetX / pps, 0, P.length); if (was) player.play();
};
const zoomTo = (v, x = wave.clientWidth / 2) => { const t = left + x / pps; pps = clamp(v, 20, 900); left = clampLeft(t - x / pps); $("#zoom").value = (Math.log(pps / 20) / Math.log(45)) * 100; };
wave.addEventListener("wheel", (e) => {
  e.preventDefault(); if (!P) return;
  if (e.ctrlKey) zoomTo(pps * Math.exp(-e.deltaY / 400), e.offsetX);
  else left = clampLeft(left + (e.deltaX || e.deltaY) / pps);
}, { passive: false });
$("#zoom").oninput = (e) => zoomTo(20 * Math.pow(45, e.target.value / 100));
const jump = (e) => { const t = clamp((e.offsetX / map.clientWidth) * P.length, 0, P.length); stopClip(); player.currentTime = t; left = clampLeft(t - wave.clientWidth / pps / 2); };
map.onpointerdown = (e) => { if (P) { map.setPointerCapture(e.pointerId); jump(e); map.onpointermove = jump; } };
map.onpointerup = map.onpointercancel = () => (map.onpointermove = null);

function fit(c) { const d = devicePixelRatio || 1, w = Math.round(c.clientWidth * d), h = Math.round(c.clientHeight * d); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } const g = c.getContext("2d"); g.setTransform(d, 0, 0, d, 0, 0); return g; }
function resize() { mapCache = null; left = clampLeft(left); }
addEventListener("resize", resize);

function range(a, z) { let lo = 0, hi = 0; for (let k = Math.max(0, a); k < z && 2 * k < peaks.length; k++) { lo = Math.min(lo, peaks[2 * k]); hi = Math.max(hi, peaks[2 * k + 1]); } return [lo, hi]; }
function drawMap(t) {
  const w = map.clientWidth, h = map.clientHeight, g = fit(map);
  if (!mapCache) {
    mapCache = document.createElement("canvas"); mapCache.width = map.width; mapCache.height = map.height;
    const m = mapCache.getContext("2d"), d = map.width / w; m.scale(d, d); m.fillStyle = "#666972";
    for (let x = 0; x < w; x += 2) { const [lo, hi] = range(Math.floor((x / w) * peaks.length / 2), Math.ceil(((x + 2) / w) * peaks.length / 2)); m.fillRect(x, h / 2 - (hi / 128) * h * 0.46, 1.3, Math.max(1, ((hi - lo) / 128) * h * 0.46)); }
  }
  g.clearRect(0, 0, w, h); g.drawImage(mapCache, 0, 0, w, h);
  g.fillStyle = "rgba(240,163,43,.2)"; const x = (left / P.length) * w; g.fillRect(x, 0, Math.max(3, (w / pps / P.length) * w), h);
  g.fillStyle = "#f0a32b"; W.forEach((k) => { if (k.c) g.fillRect((k.s / P.length) * w - 1, h - 6, 3, 6); });
  g.fillStyle = "#fff"; g.fillRect((t / P.length) * w, 0, 1.5, h);
}
function drawWave(t) {
  const w = wave.clientWidth, h = wave.clientHeight, g = fit(wave), top = h - LANE, mid = (top + 18) / 2, amp = (top - 26) / 2;
  g.clearRect(0, 0, w, h);
  /* time marks */
  const gapT = [0.1, 0.2, 0.5, 1, 2, 5, 10].find((s) => s * pps > 70) || 10;
  g.font = "12px Hind, sans-serif"; g.textBaseline = "alphabetic";
  for (let s = Math.ceil(left / gapT) * gapT; (s - left) * pps < w; s += gapT) { const x = (s - left) * pps; g.fillStyle = "#2b2d33"; g.fillRect(x, 0, 1, top); g.fillStyle = "#8f8d85"; g.fillText(clock(s).slice(0, gapT < 1 ? 8 : 5), x + 4, 13); }
  const a = Math.max(0, find(left) - 1), end = left + w / pps;
  /* chosen word behind the waveform */
  if (W[sel]) { g.fillStyle = "rgba(240,163,43,.13)"; g.fillRect((W[sel].s - left) * pps, 0, (W[sel].e - W[sel].s) * pps, top); }
  /* sound */
  const bar = pps >= 100 ? pps / 100 : 1;
  for (let x = pps >= 100 ? -((left * pps) % bar) : 0; x < w; x += bar) {
    const s = left + x / pps, k = Math.round(s * 100), [lo, hi] = pps >= 100 ? range(k, k + 1) : range(Math.floor(s * 100), Math.ceil((s + 1 / pps) * 100));
    g.fillStyle = W[on] && s >= W[on].s && s < W[on].e ? "#f0a32b" : "#7b7e88";
    g.fillRect(x, mid - (hi / 128) * amp, Math.max(1, bar * 0.72), Math.max(1.5, ((hi - lo) / 128) * amp));
  }
  /* words */
  g.font = font(16); g.textBaseline = "middle"; g.textAlign = "center";
  for (let i = a; i < W.length && W[i].s < end; i++) {
    const k = W[i], x = (k.s - left) * pps, len = (k.e - k.s) * pps, live = i === on;
    g.fillStyle = live ? "#f0a32b" : i === sel ? "#4a4334" : "#2f3137";
    g.beginPath(); g.roundRect(x + 0.75, top + 5, Math.max(1, len - 1.5), LANE - 11, 5); g.fill();
    if (i === sel) { g.strokeStyle = "#f0a32b"; g.lineWidth = 1.5; g.stroke(); }
    if (k.c) { g.fillStyle = "#f0a32b"; g.fillRect(x + 4, h - 9, Math.max(0, len - 8), 2); }
    if (len > 16) { g.save(); g.beginPath(); g.rect(x + 3, top, len - 6, LANE); g.clip(); g.fillStyle = live ? "#2a1a02" : "#eceae4"; 
      const size = clamp(16 * (len - 8) / (widths[k.w] ||= g.measureText(k.w).width), 11, 16);
      if (size < 16) g.font = font(size);
      g.fillText(k.w, x + len / 2, top + LANE / 2 + 1); g.restore();
    }
  }
  g.textAlign = "left";
  if (W[sel]) { g.fillStyle = "#f0a32b"; for (const s of ["s", "e"]) g.fillRect((W[sel][s] - left) * pps - 0.75, 18, 1.5, top - 14); }
  g.fillStyle = "#fff"; g.fillRect((t - left) * pps, 0, 1.5, h);
}
function frame() {
  requestAnimationFrame(frame);
  if (!P || view !== "home" || !peaks) return;
  const t = now(), i = find(t), live = i >= 0 && t < W[i].e && (playing() || t > 0) ? i : -1;
  if (!player.paused) { const w = wave.clientWidth / pps; if (t > left + w * 0.8 || t < left) left = clampLeft(t - w * 0.2); }
  if (live !== on) { if (chips[on]) chips[on].classList.remove("on"); on = live; if (chips[on]) { chips[on].classList.add("on"); if (!player.paused) scrollChip(on); } }
  $("#clock").textContent = `${clock(t)} / ${clock(P.length).slice(0, -3)}`;
  drawMap(t); drawWave(t);
}

addEventListener("keydown", (e) => {
  if (!P || view !== "home" || $("#ask").open) return;
  const key = e.key.toLowerCase(), range = e.target.type === "range", button = e.target.tagName === "BUTTON";
  if (e.ctrlKey && key === "z" && !e.shiftKey) back(undo, redo);
  else if (e.ctrlKey && (key === "y" || (key === "z" && e.shiftKey))) back(redo, undo);
  else if (e.ctrlKey && (key === "e" || key === "s")) exportSrt();
  else if (e.ctrlKey || e.altKey || range) return;
  else if (key === " " && !(button && e.target.id !== "b-play" && e.detail === 0 && e.target.matches(":focus-visible"))) toggle();
  else if (key === "arrowleft") step(-1);
  else if (key === "arrowright") step(1);
  else if (key === "enter" && !button && sel >= 0) select(sel, true);
  else return;
  e.preventDefault();
});
addEventListener("beforeunload", () => { if (dirty && P) navigator.sendBeacon("api/save", JSON.stringify({ id: P.id, words: W })); });

document.fonts.load(font(16), "ক").then(() => Object.keys(widths).forEach((k) => delete widths[k]));
slots(); go("home"); zoomTo(140); poll(); requestAnimationFrame(frame);

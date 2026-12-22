"use strict";
const $ = id => document.getElementById(id), W = 1080, H = 1920;
const h = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k != null)); return e; };
for (const P of [Element, DocumentFragment]) { const f = P.prototype.replaceChildren; P.prototype.replaceChildren = function (...k) { return f.apply(this, k.filter(x => x != null)); }; }      // skip empty parts
const clamp =(v, a, b) => Math.min(b, Math.max(a, v));
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { toast("This could not be saved.", 1); } } };

/* ---------- fonts and templates ---------- */
const FONTS = { "Impact": ["Impact", 400], "Arial Bold": ["Arial", 700], "Arial": ["Arial", 400], "Arial Black": ["Arial Black", 900], "Segoe UI": ["Segoe UI", 600], "Segoe UI Light": ["Segoe UI", 400], "Bahnschrift": ["Bahnschrift", 700], "Verdana Bold": ["Verdana", 700], "Trebuchet": ["Trebuchet MS", 700], "Georgia": ["Georgia", 700], "Comic Sans": ["Comic Sans MS", 700], "Handwriting": ["Ink Free", 700], "Typewriter": ["Courier New", 700] };
const BASE = { kind: "plain", bg: "color", c1: "#000000", c2: "#000000", shape: "5:4", inset: 0, radius: 0, frame: 0, frameColor: "#ffffff", dy: 0, font: "Impact", size: 92, color: "#ffffff", accent: "#ffe13c", caps: true, align: "center", outline: 0, box: false, boxColor: "#ffffff", hy: 50 };
const T = (name, o) => ({ ...BASE, name, ...o });
const TEMPLATES = [
  T("Black meme", {}), T("Full screen", { shape: "full", size: 104, outline: 7, hy: 60 }), T("Black tall", { shape: "4:5" }), T("Black square", { shape: "1:1" }),
  T("Yellow meme", { c1: "#ffd60a", color: "#000000", accent: "#d6181f", shape: "4:5" }), T("Red meme", { c1: "#d6181f", shape: "4:5" }), T("Blue meme", { c1: "#1c3fd6", shape: "4:5" }), T("Green meme", { c1: "#104a38", shape: "4:5" }),
  T("Sky meme", { c1: "#78c4f5", color: "#000000", accent: "#d6181f", shape: "4:5" }), T("Orange meme", { c1: "#ff7a1a", color: "#000000", accent: "#ffffff", shape: "4:5" }), T("Pink meme", { c1: "#ffa8cd", color: "#000000", accent: "#d6181f", shape: "4:5" }), T("White meme", { c1: "#ffffff", color: "#000000", accent: "#d6181f", shape: "4:5" }),
  T("Simple white", { c1: "#ffffff", color: "#000000", accent: "#d6181f", font: "Arial Bold", size: 60, caps: false, align: "left", shape: "1:1" }), T("Simple black", { font: "Arial Bold", size: 58, caps: false, shape: "4:5" }), T("Movie wide", { font: "Arial", size: 50, caps: false, shape: "16:9" }),
  T("Page post", { kind: "post", c1: "#ffffff", color: "#0f1419", accent: "#1d9bf0", font: "Segoe UI Light", size: 56, caps: false, align: "left", inset: 48, radius: 40, shape: "1:1" }), T("Page post dark", { kind: "post", color: "#f2f4f6", accent: "#4db5ff", font: "Segoe UI Light", size: 56, caps: false, align: "left", inset: 48, radius: 40, shape: "1:1" }), T("Page post dim", { kind: "post", c1: "#15202b", color: "#f7f9f9", accent: "#4db5ff", font: "Segoe UI Light", size: 56, caps: false, align: "left", inset: 48, radius: 40, shape: "1:1" }), T("Page post tall", { kind: "post", color: "#f2f4f6", accent: "#4db5ff", font: "Segoe UI", size: 58, caps: false, align: "left", inset: 48, radius: 40, shape: "4:5" }),
  T("Text message", { kind: "chat", c1: "#ffffff", color: "#ffffff", boxColor: "#0a84ff", font: "Segoe UI", size: 54, caps: false, align: "left", shape: "1:1" }), T("Notes app", { kind: "notes", c1: "#ffffff", color: "#191919", accent: "#d08a00", font: "Segoe UI", size: 58, caps: false, align: "left", inset: 50, shape: "1:1" }),
  T("White boxes", { shape: "full", font: "Segoe UI", size: 58, caps: false, color: "#000000", accent: "#d6181f", box: true, hy: 26 }), T("Blurred", { bg: "blur", font: "Arial Bold", size: 60, caps: false }), T("White card", { kind: "card", bg: "blur", color: "#000000", accent: "#d6181f", font: "Arial Bold", size: 54, caps: false, inset: 50, shape: "1:1" }),
  T("Photo frame", { c1: "#183e36", font: "Segoe UI", size: 58, caps: false, inset: 90, frame: 12, shape: "4:5" }), T("Notebook", { bg: "paper", c1: "#fdfcf7", color: "#19235a", accent: "#c62828", font: "Handwriting", size: 64, caps: false, align: "left", shape: "1:1" }), T("Sunset", { bg: "grad", c1: "#833ab4", c2: "#fc8c3c", font: "Arial Bold", size: 58, caps: false, inset: 50, shape: "1:1" }), T("Labels", { c1: "#96cef0", color: "#ffffff", box: true, boxColor: "#000000", font: "Typewriter", size: 50, caps: false, shape: "1:1" }), T("Big outline", { shape: "full", font: "Arial Bold", size: 84, caps: false, outline: 9, hy: 16 }), T("Comic", { c1: "#fff3b0", color: "#222222", accent: "#d6181f", font: "Comic Sans", size: 62, caps: false, shape: "1:1" })
];

/* ---------- state ---------- */
const S = { src: null, start: 0, end: 0, words: [], moments: [], shots: [], hook: "", caption: "", credit: "", style: { ...TEMPLATES[0] }, wanted: "5:4", cy: .5, zoom: 1, nudge: 0, edits: {}, subs: [], music: null, seen: [], picked: -1 };
const prefs = store.get("prefs", { subsOn: true, censor: true, subColor: "#ffe13c", subSize: 40, subPos: 50, protect: true, follow: true, bars: true, credit: true, page: "Your Page", handle: "@yourpage", avatar: "" });
for (const [k, v] of Object.entries({ nameColor: "", handleColor: "", avatarSize: 108, avatarShape: "circle" })) prefs[k] ??= v;
const savePrefs = () => store.set("prefs", prefs);
const vid = $("vid"), view = $("view"), ctx = view.getContext("2d");
let avatar = null, dirty = true, under = document.createElement("canvas"), over = document.createElement("canvas"); under.width = over.width = W; under.height = over.height = H;
const loadAvatar = () => { avatar = null; $("avatarImg").hidden = !prefs.avatar; $("avatarImg").src = prefs.avatar || "data:,"; dirty = true; if (prefs.avatar) { const i = new Image(); i.onload = () => { avatar = i; dirty = true; drawTemplates(); }; i.src = prefs.avatar; } };

/* ---------- server ---------- */
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "X-Reel-Maker": "1", "Content-Type": "application/json" }, body: JSON.stringify(body) }).catch(() => { throw Error("Reel Maker has closed. Open it again from the desktop shortcut."); });
  const j = await r.json(); if (!r.ok || j.error && !j.state) throw Error(j.error || "That did not work."); return j;
}
/* Cancel: STOP.now stops the running task on the computer, not just the window */
const STOP = { id: null, on: false, abort: null }, stopErr = () => Object.assign(Error("Stopped."), { stop: true });
const cancelJob = id => id && api("/api/cancel", { id }).catch(() => {});
function stopNow() { STOP.on = true; cancelJob(STOP.id); STOP.abort?.abort(); $("busyStep").textContent = "Stopping..."; $("busyStop").disabled = true; }
async function job(start, title) {
  busy(title, "Starting...", 0);
  try {
    const { job: id } = await start; STOP.id = id; if (STOP.on) { cancelJob(id); throw stopErr(); }
    for (;;) { await new Promise(r => setTimeout(r, 300)); if (STOP.on) throw stopErr(); const j = await api("/api/job?id=" + id); if (!STOP.on) busy(title, j.step, j.pct); if (j.state === "stopped") throw stopErr(); if (j.state === "done") return j.result; if (j.state === "error") throw Error(j.error); }
  } finally { STOP.id = null; $("busy").hidden = true; }
}
function busy(t, s, p) { if ($("busy").hidden) $("busyStop").disabled = false; $("busy").hidden = false; $("busyTitle").textContent = t; $("busyStep").textContent = s || ""; $("busyBar").style.width = (p || 0) + "%"; }
let toastT; function toast(m, err) { const t = $("toast"); t.textContent = m; t.className = err ? "err" : ""; t.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => t.hidden = true, err ? 8000 : 3200); }
const tryDo = fn => async (...a) => { a[0]?.preventDefault?.(); if ($("busy").hidden) STOP.on = false; try { await fn(...a); } catch (e) { $("busy").hidden = true; toast(e.message, !e.stop); } };
const tab = n => { document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === (n === "clips" ? "find" : n))); $("mode").hidden = !["find", "clips"].includes(n); for (const b of $("mode").children) b.classList.toggle("on", b.dataset.go === n); if (n === "find" || n === "clips") { home = n; trends(n === "clips" ? "clip" : "reel"); } document.querySelectorAll(".tab").forEach(t => t.classList.toggle("on", t.id === "tab-" + n)); $("panel").scrollTop = 0; if (n === "save") checks(); if (n === "look") markLook(); const o = STEPS.indexOf(n); $("back").disabled = !o; $("next").hidden = o === STEPS.length - 1; $("nextBar").hidden = n === "clips"; if (n === "clips" && !CL.set) showOld(); };
let home = "find";
const STEPS = ["find", "moment", "text", "look", "save"], step = d => tab(STEPS[clamp(STEPS.findIndex(s => $("tab-" + s).classList.contains("on")) + d, 0, 4)]);
const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const big = n => n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e3 ? Math.round(n / 1e3) + "K" : String(n);

/* ---------- 1 video ---------- */
const searchBody = () => ({ q: $("q").value, cat: $("cat").value, len: $("len").value, sort: $("sort").value, src: $("src").value, eng: $("eng").checked });
async function doSearch() {
  $("found").textContent = "Searching..."; $("results").replaceChildren();
  let r; try { r = await api("/api/search", searchBody()); } catch (e) { $("found").textContent = ""; throw e; }
  $("found").textContent = r.items.length ? `${r.items.length} videos for "${r.query}"` : "Nothing found. Try other words or another length.";
  $("results").replaceChildren(...r.items.map(v => h("button", { className: "vid", title: v.title, onclick: tryDo(() => openVideo({ url: v.url })) },
    h("div", { className: "pic" }, h("img", { src: v.thumb, loading: "lazy", alt: "" }), v.dur ? h("span", {}, mmss(v.dur)) : null),
    h("div", {}, h("b", {}, v.title), h("small", {}, `${v.channel} · ${big(v.views)} ${v.src === "YouTube" ? "views" : "downloads"}`)))));
  return r;
}
async function openVideo(q) {
  const m = await job(api("/api/load", q), "Opening video");
  if (m.long) return pickPart(m);
  await ready(m); return m;
}
function pickPart(m) {
  const from = h("input", { type: "number", min: 0, step: 1, value: 0 }), len = h("select", {}, ...[3, 5, 10].map(n => h("option", { value: n }, n + " minutes")));
  $("dlgBody").replaceChildren(h("h2", {}, "This video is long"), h("p", { className: "hint" }, `"${m.title}" is ${Math.round(m.total / 60)} minutes long. Choose the part you want to use.`),
    h("div", { className: "row" }, h("label", {}, "Start at minute", from), h("label", {}, "Use", len)),
    h("div", { className: "row" }, h("button", { className: "main", onclick: tryDo(async () => { $("dlg").close(); const a = clamp(+from.value * 60, 0, m.total - 5); await openVideo({ url: m.url, from: a, to: Math.min(m.total, a + len.value * 60) }); }) }, "Open this part"), h("button", { onclick: () => $("dlg").close() }, "Cancel")));
  $("dlgBody").querySelector(".row:last-child").prepend(h("button", { className: "main", onclick: () => { $("dlg").close(); $("clipLink").value = m.url; tab("clips"); } }, "Find clips in all of it")); $("dlg").showModal();
}
async function ready(m, auto, clip) {
  $("tags").value = ""; $("capIdeas").replaceChildren(); S.post = null; S.isClip = !!clip;
  Object.assign(S, { src: m, start: 0, end: Math.min(8, m.dur), words: [], moments: [], shots: [], edits: {}, picked: -1, nudge: 0, cy: .5, zoom: 1 }); syncLook();
  const nm = m.title.split(/[|｜]| - Official| Official/)[0].trim().replace(/^(.{0,62})(\s.*)?$/s, "$1").replace(/[\s&,:-]+$/, ""); S.credit = "🎬 " + (m.channel === "My file" || nm.toLowerCase().includes(m.channel.toLowerCase()) ? nm : `${nm} / ${m.channel}`); $("creditText").value = S.credit;
  $("fileName").value = m.title.replace(/[^\w\- ]/g, "").trim().slice(0, 40); $("empty").hidden = true; $("done").replaceChildren(); $("nowOpen").textContent = m.title;
  vid.src = `/media/${m.id}/proxy.mp4`; vid.load();
  if (clip) {      // already chosen by the clip finder
    S.words = await fetch(`/media/${m.id}/words.json`).then(r => r.ok ? r.json() : []).catch(() => []); S.moments = [{ start: clip.start, end: clip.end, text: clip.text, thumb: clip.thumb, feel: [] }]; showTranscript(); await choose(0); return;
  }
  const a = await job(api("/api/analyze", { id: m.id }), "Finding the best moments");
  S.words = a.words; S.moments = a.moments; showMoments(); showTranscript();
  if (a.moments[0]) await choose(0); else await setRange(0, Math.min(8, m.dur));
  if (!auto) { tab("moment"); await moreIdeas(); }
}
async function uploadFile(f) {
  if (!f) return; const r = await sendFile(f, "");
  await ready(await job(Promise.resolve(r), "Opening your video"));
}
async function sendFile(f, extra) {
  busy("Opening your video", "Copying the file...", 5); STOP.abort = new AbortController(); let r;
  try { r = await (await fetch(`/api/upload?name=${encodeURIComponent(f.name)}${extra}`, { method: "POST", headers: { "X-Reel-Maker": "1" }, body: f, signal: STOP.abort.signal })).json(); } catch { throw STOP.on ? stopErr() : Error("The file could not be opened."); } finally { STOP.abort = null; $("busy").hidden = true; }
  if (r.error) throw Error(r.error); return r;
}
async function makeForMe() {
  const how = S.src ? await askOpen() : "new"; if (!how) return;
  if (how === "new") {
    const r = await doSearch(), good = r.items.filter(v => v.dur >= 15 && v.dur <= 420).slice(0, 10).sort(() => Math.random() - .5); let ok = false, last;
    for (const v of good.slice(0, 3)) { try { const m = await job(api("/api/load", { url: v.url }), "Making your reel"); if (m.long) continue; await ready(m, true); ok = true; break; } catch (e) { if (e.stop) throw e; last = e; } }
    if (!ok) throw last || Error("No usable video was found. Try another kind of video.");
  }
  await moreIdeas(); const i = S.ideas?.[0]; if (i) useIdea(i);
  const pool = TEMPLATES.slice(0, 15); applyLook(pool[Math.floor(Math.random() * pool.length)]); tab("text"); vid.currentTime = S.start; vid.play().catch(() => {}); toast("Your reel is ready. Change anything you like, then go to Download.");
}
const askOpen = () => new Promise(done => { const pick = v => { $("dlg").onclose = null; $("dlg").close(); done(v); }; $("dlg").onclose = () => done(null); $("dlgBody").replaceChildren(h("h2", {}, "Make it for me"), h("p", { className: "hint" }, `"${S.src.title}" is already open.`), h("div", { className: "row" }, h("button", { className: "main", onclick: () => pick("new") }, "Find a new video"), h("button", { onclick: () => pick("open") }, "Use the open video"))); $("dlg").showModal(); });

/* ---------- 2 moment ---------- */
function showMoments() {
  $("momentHint").textContent = S.moments.length ? "Picked for strong lines, reactions and complete sentences. Click one to preview it." : "No clear moment was found. Choose the part yourself below.";
  $("moments").replaceChildren(...S.moments.map((m, i) => h("button", { className: i === S.picked ? "on" : "", onclick: tryDo(async () => { await choose(i); vid.play(); moreIdeas(); }) }, h("img", { src: m.thumb, alt: "" }), h("div", {}, h("p", {}, m.text || "Action, no talking"), h("small", {}, `${mmss(m.start)} · ${(m.end - m.start).toFixed(1)} s`)))));
}
const choose = async i => { S.picked = i; await setRange(S.moments[i].start, S.moments[i].end); showMoments(); };
let shotT, shotN = 0;
async function setRange(a, b, wait) {
  const d = S.src?.dur || 0; a = clamp(a, 0, Math.max(0, d - .5)); b = clamp(b, a + .5, Math.min(d, a + 180)); S.start = +a.toFixed(2); S.end = +b.toFixed(2);
  $("start").value = S.start.toFixed(1); $("end").value = S.end.toFixed(1); const len = S.end - S.start; $("lenHint").textContent = `${len.toFixed(1)} seconds. ${len < 4 ? "Very short, but it can loop well." : len <= 15 ? "Good length for a reel." : "Shorter reels usually get watched to the end."}`;
  if (vid.currentTime < S.start || vid.currentTime > S.end) vid.currentTime = S.start;
  buildSubs(); markTranscript(); drawTrack(); dirty = true; clearTimeout(shotT);
  const go = async () => { const n = ++shotN; try { const { job: id } = await api("/api/shots", { id: S.src.id, start: S.start, end: S.end }); for (;;) { await new Promise(r => setTimeout(r, 250)); const j = await api("/api/job?id=" + id); if (n !== shotN) return; if (j.state === "done") { S.shots = j.result.shots; return; } if (j.state === "error") return; } } catch { /* the crop simply stays centered */ } };
  if (wait) shotT = setTimeout(go, 500); else await go();
}
function sentences() { const out = []; let c = []; S.words.forEach((w, i) => { c.push(w); const n = S.words[i + 1]; if (!n || /[.!?]$/.test(w[2]) || n[0] - w[1] > .8) { out.push({ s: c[0][0], e: c.at(-1)[1], t: c.map(x => x[2]).join(" ") }); c = []; } }); return out; }
function showTranscript() { const ss = sentences(); $("transcript").replaceChildren(...(ss.length ? ss.map(x => { const b = h("button", { onclick: e => { S.picked = -1; e.shiftKey ? setRange(S.start, x.e + .4, 1) : setRange(x.s - .2, Math.max(S.end, x.e + .4) - x.s > 20 || S.end < x.s ? x.e + .4 : Math.max(S.end, x.e + .4), 1); showMoments(); } }, h("small", {}, mmss(x.s)), censor(x.t)); b.x = x; return b; }) : [h("p", { className: "hint" }, "No talking was found in this video.")])); }
const markTranscript = () => { for (const b of $("transcript").children) if (b.x) b.classList.toggle("in", b.x.s >= S.start - .1 && b.x.e <= S.end + .1); };
function snap() { let a = S.start, b = S.end; for (const x of S.words) { if (x[0] < a && x[1] > a) a = x[0] - .08; if (x[0] < b && x[1] > b) b = x[1] + .2; } const s = sentences().find(x => x.s < b && x.e > b - .05); if (s && s.e - a < 25) b = Math.max(b, s.e + .35); const nx = S.words.find(w => w[0] >= (s ? s.e : b) - .01); if (nx) b = Math.min(b, Math.max(nx[0], s ? s.e : 0)); setRange(a, b, 1); toast("Now it starts and ends on complete words."); }

/* ---------- 3 text ---------- */
const BAD = /\b(motherf|f)uck(\w*)|\bbullshit\b|\bsh[i]t(\w*)|\bb[i]tch(\w*)|\bassh[o]le(s?)\b/gi;
const censor = t => prefs.censor ? t.replace(BAD, w => /uck/i.test(w) ? w.replace(/uc(?=k)/i, "**") : /shit/i.test(w) ? w.replace(/hi(?=t)/i, "**") : w[0] + "**" + w.slice(3)) : t;
function buildSubs() {
  const ws = S.words.filter(w => w[1] > S.start + .05 && w[0] < S.end - .05), out = []; let c = [];
  const flush = () => { if (c.length) out.push({ s: c[0][0], e: c.at(-1)[1] + .3, t: c.map(x => x[2]).join(" ") }); c = []; };
  const txt = a => a.map(x => x[2]).join(" "), add = a => { if (!a.length) return; const n = Math.ceil(txt(a).length / 36); if (n > 1) { const goal = txt(a).length / n; let k = 1; while (k < a.length - 1 && txt(a.slice(0, k + 1)).length <= goal + 3) k++; c = a.slice(0, k); flush(); add(a.slice(k)); } else { c = a; flush(); } };   // long sentences are split evenly
  let sent = []; ws.forEach(w => { if (sent.length && w[0] - sent.at(-1)[1] > .5) { add(sent); sent = []; } sent.push(w); if (/[.!?]$/.test(w[2])) { add(sent); sent = []; } }); add(sent);
  out.forEach((x, i) => { x.e = Math.min(x.e, out[i + 1]?.s ?? S.end); x.k = x.s.toFixed(2); if (x.k in S.edits) x.t = S.edits[x.k]; }); S.subs = out;
  $("subs").replaceChildren(...out.map(x => h("div", {}, h("small", {}, (x.s - S.start).toFixed(1) + " s"), h("input", { value: x.t, oninput: e => { x.t = S.edits[x.k] = e.target.value; } }), h("button", { title: "Hide this line", onclick: e => { x.t = S.edits[x.k] = ""; e.target.previousSibling.value = ""; } }, "Hide"))));
}
async function moreIdeas() {
  const text = S.words.filter(w => w[0] >= S.start && w[1] <= S.end + .3).map(w => w[2]).join(" ");
  const r = await api("/api/ideas", { text, topic: $("topic").value, pov: $("pov").value, seen: S.seen }); S.ideas = r.ideas; S.seen = [...S.seen, ...r.ideas.map(i => i.hook)].slice(-60);
  const by = { men: "his side", women: "her side" };
  $("ideas").replaceChildren(...(r.ideas.length ? r.ideas.map(i => { const b = h("button", { onclick: () => { useIdea(i); [...$("ideas").children].forEach(c => c.classList.toggle("on", c === b)); } }, i.hook, h("small", {}, (by[i.pov] ? by[i.pov] + " · " : "") + i.caption)); return b; }) : [h("p", { className: "hint" }, "No ideas for that mix yet. Try another topic.")]));
}
function useIdea(i) { S.hook = $("hook").value = i.hook; S.caption = $("caption").value = i.caption; dirty = true; if (S.src) writePost(true).catch(() => {}); }
async function checkGrammar() {
  const o = $("grammarOut"), t = $("hook").value; if (!t.trim()) throw Error("Write some text first."); o.replaceChildren(h("p", { className: "hint" }, "Checking..."));
  let r; try { r = await api("/api/grammar", { text: t }); } catch (e) { o.replaceChildren(); throw e; }
  if (!r.notes.length) return o.replaceChildren(h("div", { className: "note" }, "No mistakes found. Read it out loud once to make sure it sounds natural."));
  o.replaceChildren(h("div", { className: "note" }, ...r.notes.map(n => h("div", {}, h("s", {}, n.bad), n.better ? " → " : "", h("b", {}, n.better), " ", h("span", { className: "hint" }, n.why))), h("div", { className: "row" }, h("button", { className: "main", onclick: () => { S.hook = $("hook").value = r.text; dirty = true; o.replaceChildren(); } }, "Fix it"), h("button", { onclick: () => o.replaceChildren() }, "Keep mine"))));
}
const tagText = () => prefs.tagsOn !== false ? $("tags").value.trim() : "", fullCaption = () => [$("caption").value.trim(), prefs.credit ? $("creditText").value.trim() : "", tagText()].filter(Boolean).join("\n");
/* writes the caption, hashtags and platform texts for the reel on screen */
async function writePost(keep, clip) {
  const said = S.words.filter(w => w[0] >= S.start && w[1] <= S.end + .3).map(w => w[2]).join(" "), p = await api("/api/post", { hook: S.hook, title: S.src?.title || "", channel: S.src?.channel || "", text: said, clip: clip ?? S.isClip });
  if (!keep || !$("caption").value.trim()) S.caption = $("caption").value = p.captions[0] || ""; $("tags").value = p.tags.slice(0, 5).map(t => "#" + t).join(" "); S.post = p;
  $("capIdeas").replaceChildren(...p.captions.map(c => h("button", { type: "button", onclick: () => { S.caption = $("caption").value = c; } }, c))); return p;
}

/* ---------- 4 look: layout ---------- */
const AR = { "4:5": .8, "1:1": 1, "5:4": 1.25, "4:3": 4 / 3, "16:9": 16 / 9 };
const band = () => prefs.bars && S.src ? S.src.band : [0, 0, 1, 1];
const fontOf = (st, s) => `${FONTS[st.font][1]} ${s}px "${FONTS[st.font][0]}", Arial, sans-serif`;
function headLayout(c, st, text) {
  const full = st.shape === "full", pad = st.kind === "chat" ? 130 : Math.max(44, st.inset), maxW = W - 2 * pad - (full ? 60 : 0) - (st.box ? 50 : 0); let size = st.size, lines;
  let hi = false; const paras = (st.caps ? text.toUpperCase() : text).split("\n").map(p => p.trim().split(/\s+/).filter(Boolean).map(w => { if (/^["'(]*\*/.test(w)) hi = true; const o = { t: w.replace(/\*/g, ""), hi }; if (/\*["').,!?:]*$/.test(w)) hi = false; return o; }).filter(w => w.t)).filter(p => p.length);
  for (; ; size -= 2) {
    c.font = fontOf(st, size); const width = ws => c.measureText(ws.map(w => w.t).join(" ")).width;
    const wrap = (p, lim) => { const o = []; let cur = []; for (const w of p) { if (cur.length && width([...cur, w]) > lim) { o.push(cur); cur = []; } cur.push(w); } if (cur.length) o.push(cur); return o; };
    lines = paras.flatMap(p => { const n = wrap(p, maxW).length; let lim = maxW; while (lim > 240) { const t = wrap(p, lim - 20); if (t.length > n || t.some(l => width(l) > maxW)) break; lim -= 20; } return st.align === "left" && n > 1 ? wrap(p, maxW) : wrap(p, lim); });
    if (size <= 30 || (lines.every(l => width(l) <= maxW) && lines.length * size * 1.2 <= 560)) break;
  }
  const lh = Math.round(size * (st.box ? 1.5 : st.bg === "paper" ? 74 / size : 1.2)), extra = st.kind === "post" ? prefs.avatarSize + 34 : st.kind === "notes" ? 96 : st.kind === "chat" ? 64 : 0;
  return { lines, size, lh, pad, extra, hh: lines.length || extra ? lines.length * lh + extra : 0 };
}
function layout(c, st, text, ob) {
  const L = headLayout(c, st, text); let w = W - 2 * st.inset, hgt;
  if (st.shape === "full") {
    let top = clamp(H * st.hy / 100 - L.hh / 2, 90, H - L.hh - 330); const sy = H * prefs.subPos / 100;      // keep clear of the subtitles
    if (st === S.style && prefs.subsOn && L.hh && sy > top - 60 && sy < top + L.hh + 60) top = sy + 65 + L.hh < H - 330 ? sy + 65 : sy - 65 - L.hh;
    return { L, box: [0, 0, W, H], top };
  }
  hgt = w / (st.shape === "original" ? ob : AR[st.shape]); if (hgt > 1400) { w = w * 1400 / hgt; hgt = 1400; } w = Math.round(w / 2) * 2; hgt = Math.round(hgt / 2) * 2;
  const y = clamp(Math.min(Math.max((H - hgt) / 2 + 60, L.hh + 34 + 170), H - hgt - (hgt > 1300 ? 60 : 0)) + st.dy, 0, H - hgt);
  return { L, box: [Math.round((W - w) / 4) * 2, Math.round(y / 2) * 2, w, hgt], top: y - 34 - L.hh - (st.frame || 0) };
}
function paintUnder(c, st, lay) {
  const [x, y, w, hh] = lay.box; c.clearRect(0, 0, W, H);
  if (st.bg === "grad") { const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, st.c1); g.addColorStop(1, st.c2); c.fillStyle = g; c.fillRect(0, 0, W, H); }
  else if (st.bg !== "blur") { c.fillStyle = st.c1; c.fillRect(0, 0, W, H); }
  if (st.bg === "paper") { c.fillStyle = "#b2cde8"; const off = (lay.top + lay.L.lh * .9) % 74; for (let i = off; i < H; i += 74) c.fillRect(0, i, W, 3); c.fillStyle = "#ec9696"; c.fillRect(34, 0, 3, H); }
  if (st.kind === "card" && lay.L.hh) { c.fillStyle = st.boxColor; c.fillRect(x, lay.top - 30, w, y - lay.top + 32); }
  if (st.frame && st.shape !== "full") { c.fillStyle = st.frameColor; c.beginPath(); c.roundRect(x - st.frame, y - st.frame, w + 2 * st.frame, hh + 2 * st.frame, st.radius ? st.radius + st.frame : 0); c.fill(); }
}
const lum = x => { const n = parseInt(x.slice(1), 16); return (.3 * (n >> 16) + .59 * (n >> 8 & 255) + .11 * (n & 255)) / 255; };
function paintOver(c, st, lay) {
  c.clearRect(0, 0, W, H); const { lines, size, lh, pad, extra } = lay.L; let y = lay.top; c.textBaseline = "alphabetic"; c.lineJoin = "round";
  if (st.kind === "post") {
    const a = prefs.avatarSize, tx = pad + a + 26, tw = W - pad - tx, mid = y + a / 2; c.save(); c.beginPath(); c.roundRect(pad, y, a, a, prefs.avatarShape === "circle" ? a / 2 : a * .24); c.fillStyle = "#6b7480"; c.fill(); c.clip();
    if (avatar) { const s = Math.min(avatar.width, avatar.height); c.imageSmoothingQuality = "high"; c.drawImage(avatar, (avatar.width - s) / 2, (avatar.height - s) / 2, s, s, pad, y, a, a); } else { c.fillStyle = "#fff"; c.textAlign = "center"; c.font = `600 ${a * .5}px "Segoe UI"`; c.fillText((prefs.page.trim()[0] || "Y").toUpperCase(), pad + a / 2, y + a * .68); } c.restore();
    c.textAlign = "left"; const see = (k, d) => k && Math.abs(lum(k) - lum(st.c1)) > .15 ? k : d; c.fillStyle = see(prefs.nameColor, st.color); c.font = '700 45px "Segoe UI"'; c.fillText(prefs.page, tx, prefs.handle ? mid - 6 : mid + 15, tw); c.fillStyle = see(prefs.handleColor, lum(st.c1) > .5 ? "#5b6875" : "#8a939d"); c.font = '400 38px "Segoe UI"'; c.fillText(prefs.handle, tx, mid + 42, tw); y += extra;
  } else if (st.kind === "notes") { c.font = '400 46px "Segoe UI"'; c.fillStyle = st.accent; c.textAlign = "left"; c.fillText("< Notes", pad, y + 42); c.textAlign = "right"; c.font = '600 46px "Segoe UI"'; c.fillText("Done", W - pad, y + 42); y += extra; }
  c.font = fontOf(st, size); c.textAlign = "left"; const sp = c.measureText(" ").width, wid = l => c.measureText(l.map(w => w.t).join(" ")).width;
  if (st.kind === "chat" && lines.length) { const mw = Math.max(...lines.map(wid)), bx = W - 40 - mw - 90, bh = lines.length * lh + 44; c.fillStyle = st.boxColor; c.beginPath(); c.roundRect(bx, y, mw + 90, bh, 50); c.fill(); c.beginPath(); c.moveTo(W - 92, y + bh - 34); c.lineTo(W - 22, y + bh + 8); c.lineTo(W - 56, y + bh - 60); c.fill(); lay.cx = bx + 45; y += 22; }
  lines.forEach((l, i) => {
    const lw = wid(l), base = y + i * lh + (lh + size * .72) / 2; let x = st.kind === "chat" ? lay.cx : st.align === "left" ? (st.kind === "card" ? lay.box[0] + 40 : st.bg === "paper" ? Math.max(pad, 60) : pad) : (W - lw) / 2;
    if (st.box && st.kind === "plain") { c.fillStyle = st.boxColor; c.beginPath(); c.roundRect(x - 26, y + i * lh - 1, lw + 52, lh + 2, st.font === "Typewriter" ? 0 : 18); c.fill(); }
    for (const w of l) { if (st.outline) { c.strokeStyle = "#000"; c.lineWidth = st.outline * 2; c.strokeText(w.t, x, base); } x += c.measureText(w.t).width + sp; }
    x = st.kind === "chat" ? lay.cx : st.align === "left" ? (st.kind === "card" ? lay.box[0] + 40 : st.bg === "paper" ? Math.max(pad, 60) : pad) : (W - lw) / 2;
    for (const w of l) { c.fillStyle = w.hi ? st.accent : st.color; c.fillText(w.t, x, base); x += c.measureText(w.t).width + sp; }
  });
}
function paintSub(c, t, box) {
  t = censor(t).trim(); if (!t) return; let s = prefs.subSize; c.textAlign = "center"; c.textBaseline = "middle"; c.lineJoin = "round"; do { c.font = `700 ${s}px Arial`; } while (c.measureText(t).width > box[2] * .92 && --s > 16);
  const x = box[0] + box[2] / 2, y = box[1] + box[3] * prefs.subPos / 100; c.strokeStyle = "#000"; c.lineWidth = 8; c.strokeText(t, x, y); c.fillStyle = prefs.subColor; c.fillText(t, x, y);
}
const origAR = () => { if (!S.src) return 16 / 9; const b = band(); return b[2] * S.src.w / (b[3] * S.src.h); };
function crop(sw, sh, ar, t) {
  const [bx, by, bw, bh] = band(), cw = Math.min(bw * sw, bh * sh * ar) / S.zoom, ch = cw / ar; let cx = .5;
  if (prefs.follow && S.shots.length) for (const s of S.shots) if (s.t <= t + .02) cx = s.cx; cx += S.nudge;
  return [clamp((bx + cx * bw) * sw - cw / 2, bx * sw, (bx + bw) * sw - cw), clamp((by + S.cy * bh) * sh - ch / 2, by * sh, (by + bh) * sh - ch), cw, ch];
}
function enlarge(shape) { if (!S.src) return 0; const l = layout(ctx, { ...S.style, shape }, S.hook, origAR()), [, , w, hh] = l.box; return hh / crop(S.src.w, S.src.h, w / hh, 0)[3]; }
function protectQuality() {
  S.style.shape = S.wanted; if (prefs.protect && S.src && enlarge(S.wanted) > 1.72) { const list = ["4:5", "1:1", "5:4", "4:3", "16:9"], from = Math.max(0, list.indexOf(S.wanted)); S.style.shape = list.slice(from).find(x => enlarge(x) <= 1.72) || list.slice(from).sort((a, b) => enlarge(a) - enlarge(b))[0] || S.wanted; }
}
let lay = null;
function repaint() {
  protectQuality(); lay = layout(ctx, S.style, S.hook, origAR()); paintUnder(under.getContext("2d"), S.style, lay); paintOver(over.getContext("2d"), S.style, lay); dirty = false; $("shape").value = S.style.shape;
  const q = $("quality"), e = S.src ? enlarge(S.style.shape) : 0; q.textContent = !e ? "" : e <= 1.25 ? "Sharp" : e <= 1.72 ? "Good quality" : e <= 2.4 ? "A bit soft" : "Blurry"; q.className = "pill " + (!e ? "" : e <= 1.72 ? "good" : e <= 2.4 ? "mid" : "bad"); q.title = e ? `The video is shown at ${e.toFixed(2)}x its real size` + (S.style.shape !== S.wanted ? ". The shape was changed to keep it clear." : "") : "";
}
function frame() {
  if (dirty) repaint(); ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H); const ok = vid.readyState >= 2 && S.src, t = vid.currentTime;
  if (S.style.bg === "blur" && ok) { const b = band(), sw = vid.videoWidth, sh = vid.videoHeight, gw = Math.min(b[2] * sw, b[3] * sh * 9 / 16), gh = gw * 16 / 9; ctx.filter = "blur(50px) brightness(.72)"; ctx.drawImage(vid, (b[0] + b[2] / 2) * sw - gw / 2, (b[1] + b[3] / 2) * sh - gh / 2, gw, gh, -60, -60, W + 120, H + 120); ctx.filter = "none"; }
  ctx.drawImage(under, 0, 0); const [x, y, w, hh] = lay.box;
  ctx.save(); ctx.beginPath(); ctx.roundRect(x, y, w, hh, S.style.shape === "full" ? 0 : S.style.radius); ctx.clip(); if (ok) ctx.drawImage(vid, ...crop(vid.videoWidth, vid.videoHeight, w / hh, t), x, y, w, hh); else { ctx.fillStyle = "#2a2f37"; ctx.fillRect(x, y, w, hh); } ctx.restore();
  ctx.drawImage(over, 0, 0);
  if (prefs.subsOn && ok) { const s = S.subs.find(s => t >= s.s && t < s.e); if (s) paintSub(ctx, s.t, lay.box); }
  if ($("guides").checked) { ctx.fillStyle = "#ff3b3044"; ctx.fillRect(0, 0, W, 120); ctx.fillRect(0, H - 320, W, 320); ctx.fillRect(W - 130, H - 900, 130, 580); }
  if (S.src) { if (t >= S.end || t < S.start - .4) { vid.currentTime = S.start; } $("head").style.left = 100 * clamp((t - V.a) / (V.b - V.a), 0, 1) + "%"; $("time").textContent = `${Math.max(0, t - S.start).toFixed(1)} / ${(S.end - S.start).toFixed(1)} s`; }
  requestAnimationFrame(frame);
}
/* ---------- timeline ---------- */
const V = { a: 0, b: 10 };
function drawTrack(keep) { const len = S.end - S.start, d = S.src?.dur || 10; if (!keep) { V.a = Math.max(0, S.start - Math.max(4, len)); V.b = Math.min(d, S.end + Math.max(4, len)); } const p = v => 100 * (v - V.a) / (V.b - V.a); $("range").style.left = $("gripA").style.left = p(S.start) + "%"; $("range").style.right = 100 - p(S.end) + "%"; $("gripB").style.left = p(S.end) + "%"; }
const atX = e => { const r = $("track").getBoundingClientRect(); return V.a + clamp((e.clientX - r.left) / r.width, 0, 1) * (V.b - V.a); };
for (const [id, isA] of [["gripA", 1], ["gripB", 0]]) { const g = $(id); g.onpointerdown = e => { e.stopPropagation(); if (S.src) g.setPointerCapture(e.pointerId); }; g.onpointermove = e => { if (!g.hasPointerCapture(e.pointerId)) return; const t = atX(e); if (isA) S.start = clamp(t, 0, S.end - .5); else S.end = clamp(t, S.start + .5, S.src.dur); vid.currentTime = isA ? S.start : Math.max(S.start, S.end - .6); drawTrack(1); }; g.onpointerup = () => { S.picked = -1; setRange(S.start, S.end, 1); showMoments(); }; g.onkeydown = e => { const k = { ArrowLeft: -.1, ArrowRight: .1 }[e.key]; if (k && S.src) isA ? setRange(S.start + k, S.end, 1) : setRange(S.start, S.end + k, 1); }; }
$("track").onpointerdown = e => { if (S.src) vid.currentTime = clamp(atX(e), S.start, S.end - .05); };

/* ---------- look controls ---------- */
const NUM = ["size", "outline", "hy", "dy", "inset", "frame", "radius"], VAL = ["bg", "c1", "c2", "frameColor", "font", "color", "accent", "align", "boxColor"], CHK = ["caps", "box"];
function syncLook() { for (const k of [...NUM, ...VAL]) $(k).value = S.style[k]; for (const k of CHK) $(k).checked = S.style[k]; $("nudge").value = S.nudge * 100; $("cy").value = S.cy * 100; $("zoom").value = S.zoom * 100; for (const k of ["protect", "follow", "bars", "subsOn", "censor", "credit"]) $(k).checked = prefs[k]; for (const k of ["subColor", "subSize", "subPos"]) $(k).value = prefs[k]; dirty = true; }
function applyLook(t) { S.style = { ...BASE, ...t }; S.wanted = S.style.shape; syncLook(); markLook(); }
const GROUPS = { All: () => 1, Memes: t => /meme|tall|square|Comic|Labels/.test(t.name), "Full screen": t => t.shape === "full", "Page posts": t => t.kind === "post", Simple: t => /Simple|wide|Notes|message/.test(t.name), Fancy: t => t.bg !== "color" || t.frame, "My looks": t => t.mine };
let group = "All";
function markLook() { for (const b of $("templates").children) b.classList.toggle("on", b.dataset.name === S.style.name); $("postBox").hidden = S.style.kind !== "post"; if (S.style.kind === "post") syncPage(); }
function syncPage() { $("pageName").value = prefs.page; $("pageHandle").value = prefs.handle; $("nameColor").value = prefs.nameColor || S.style.color; $("handleColor").value = prefs.handleColor || (lum(S.style.c1) > .5 ? "#5b6875" : "#8a939d"); $("avatarSize").value = prefs.avatarSize; $("avatarShape").value = prefs.avatarShape; $("avatarDel").hidden = !prefs.avatar; }
const pageChanged = () => { savePrefs(); dirty = true; clearTimeout(pageT); pageT = setTimeout(drawTemplates, 400); }; let pageT;
function drawTemplates() {
  const mine = store.get("looks", []);
  $("looksFilter").replaceChildren(...Object.keys(GROUPS).map(g => h("button", { className: g === group ? "on" : "", onclick: () => { group = g; drawTemplates(); } }, g)));
  $("templates").replaceChildren(...[...mine.map(t => ({ ...BASE, ...t, mine: 1 })), ...TEMPLATES].filter(GROUPS[group]).map(t => {
    const c = h("canvas", { width: 216, height: 384 }), u = document.createElement("canvas"), g = c.getContext("2d"); u.width = W; u.height = H; const uc = u.getContext("2d"), l = layout(uc, t, "This is your *main text*", 16 / 9); g.scale(.2, .2);
    if (t.bg === "blur") { const gr = g.createLinearGradient(0, 0, W, H); gr.addColorStop(0, "#5a4a3c"); gr.addColorStop(1, "#1d2733"); g.fillStyle = gr; g.fillRect(0, 0, W, H); } paintUnder(uc, t, l); g.drawImage(u, 0, 0);
    const [x, y, w, hh] = l.box, gr = g.createLinearGradient(x, y, x + w, y + hh); gr.addColorStop(0, "#7d8b9c"); gr.addColorStop(1, "#3c4653"); g.fillStyle = gr; g.beginPath(); g.roundRect(x, y, w, hh, t.shape === "full" ? 0 : t.radius || 0); g.fill(); paintOver(uc, t, l); g.drawImage(u, 0, 0);
    const b = h("button", { onclick: () => applyLook(t) }, c, t.name); b.dataset.name = t.name;
    if (t.mine) b.append(h("span", { className: "x", title: "Delete this look", onclick: e => { e.stopPropagation(); if (confirm(`Delete the look "${t.name}"?`)) { store.set("looks", mine.filter(m => m.name !== t.name)); drawTemplates(); } } }, "×")); return b;
  })); markLook(); fillLooks();
}

/* ---------- 5 download ---------- */
function checks() {
  const e = S.src ? enlarge(S.style.shape) : 0, len = S.end - S.start, li = (ok, t) => h("li", { className: ok ? "" : "warn" }, t), cut = S.words.some(w => (w[0] < S.start - .05 && w[1] > S.start + .12) || (w[0] < S.end - .12 && w[1] > S.end + .05));
  $("checks").replaceChildren(...(!S.src ? [li(0, "Open a video first.")] : [li(e <= 1.72, e <= 1.72 ? "The video will look clear." : "The video may look soft. Pick a smaller shape in Look, or find a sharper upload."), li(!!S.hook.trim(), S.hook.trim() ? "Main text is ready." : "There is no main text yet."), li(!cut, cut ? "A word is cut off. Press \"Don't cut words\" in Moment." : "No words are cut off."), li(len <= 20, len <= 20 ? `Length is ${len.toFixed(1)} seconds.` : `${len.toFixed(0)} seconds is long. Shorter usually works better.`), li($("caption").value.trim(), $("caption").value.trim() ? "Post caption is ready." : "There is no post caption yet."), li(S.src.audio && $("audioMode").value === "keep" || S.music, S.src.audio && $("audioMode").value === "keep" || S.music ? "The reel has sound." : "The reel is silent. Add a trending sound in Instagram."), li(0, "Other people's clips can be removed by their owners. Keep the credit line, and use clips you have permission for when you can.")]));
}
const uri = paint => { const c = h("canvas", { width: W, height: H }); paint(c.getContext("2d")); return c.toDataURL("image/png"); };
async function exportReel(quiet) {
  if (!S.src) throw Error("Open a video first."); vid.pause(); if (dirty) repaint(); await document.fonts.ready;
  const subs = prefs.subsOn ? S.subs.filter(s => censor(s.t).trim()).map(s => ({ s: s.s, e: s.e, png: uri(c => paintSub(c, s.t, lay.box)) })) : [];
  const follow = prefs.follow && S.shots.length, shots = (follow ? S.shots : [{ t: S.start, cx: .5 }]).map(s => ({ t: s.t, cx: s.cx + S.nudge }));
  const r = await job(api("/api/render", { id: S.src.id, start: S.start, end: S.end, box: lay.box, band: band(), zoom: S.zoom, cy: S.cy, shots, blur: S.style.bg === "blur", mask: S.style.radius && S.style.shape !== "full" ? (() => { const [, , w, k] = lay.box, c = h("canvas", { width: w, height: k }), g = c.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, w, k); g.fillStyle = "#fff"; g.beginPath(); g.roundRect(0, 0, w, k, S.style.radius); g.fill(); return c.toDataURL("image/png"); })() : null, under: uri(c => paintUnder(c, S.style, lay)), over: uri(c => paintOver(c, S.style, lay)), subs, audio: { mode: $("audioMode").value, vol: $("vol").value / 100, music: S.music, musicVol: $("musicVol").value / 100 }, name: $("fileName").value, caption: fullCaption() }), typeof quiet === "string" ? quiet : "Creating your reel");
  r.post = { ...postOf(), file: r.file }; saved(r.file, r.post); if (typeof quiet === "string") return r;
  $("done").replaceChildren(h("div", { className: "note" }, h("p", {}, `Done: ${r.file} (${(r.size / 1e6).toFixed(1)} MB, ${r.dur.toFixed(1)} s, 1080 x 1920)`), h("div", { className: "row" }, h("a", { className: "btn", href: r.url + "?download=1", download: r.file }, "Download"), h("button", { onclick: tryDo(() => api("/api/folder", {})) }, "Open folder"), h("button", { onclick: copyCaption }, "Copy caption")), h("video", { src: r.url, controls: true })), postCard(r.post));
  $("done").scrollIntoView({ behavior: "smooth" }); toast("Your reel is ready.");
}
const copyCaption = tryDo(async () => { await navigator.clipboard.writeText(fullCaption()); toast("Caption copied."); });

/* ---------- trending ---------- */
const TR = {};
async function trends(mode, fresh) {
  const box = $(mode === "clip" ? "hotClip" : "hotReel"); if (TR[mode] && !fresh) return; TR[mode] = 1; const head = t => h("div", { className: "top" }, h("h2", {}, icon("fire"), t), h("button", { className: "soft", onclick: () => trends(mode, 1) }, "Refresh"));
  box.replaceChildren(head(mode === "clip" ? "Long videos blowing up this week" : "Going viral this week"), h("p", { className: "hint" }, "Checking what people are watching right now...")); let b;
  try { b = await api("/api/trends?mode=" + mode); } catch { TR[mode] = 0; box.lastChild.textContent = "Trends could not be loaded. Check your internet, then press Refresh."; return; }
  box.replaceChildren(head(mode === "clip" ? "Long videos blowing up this week" : "Going viral this week"), h("p", { className: "hint" }, `Most watched on YouTube in the last 7 days. Updated ${b.at}. People are thinking about ${b.season}.`),
    b.words.length ? h("div", { className: "words" }, "Trending searches in the US:", ...b.words.map(w => h("button", { title: w.news || "", onclick: tryDo(async () => { tab("find"); $("q").value = w.word; $("cat").value = "any"; $("sort").value = "relevance"; await doSearch(); $("found").scrollIntoView({ behavior: "smooth" }); }) }, w.word, h("small", {}, w.traffic)))) : null,
    b.videos.length ? h("div", { className: "hotgrid" }, ...b.videos.map(v => h("div", { className: "trend" }, h("div", { className: "pic" }, h("img", { src: v.thumb, loading: "lazy", alt: "" }), h("span", {}, mmss(v.dur))), h("div", { className: "in" }, h("b", { title: v.title }, v.title), h("div", { className: "tags" }, ...v.why.map(w => h("span", {}, w))), mode === "reel" ? h("q", {}, v.hook) : null,
      h("button", { className: "main", onclick: tryDo(async () => { if (mode === "clip") { $("clipLink").value = v.url; CL.file = null; $("panel").scrollTop = 0; return getClips(); } if (await openVideo({ url: v.url })) { useIdea(v); tab("text"); } }) }, mode === "clip" ? "Get clips" : "Make this reel"))))) : h("p", { className: "hint" }, "Nothing found right now. Press Refresh in a few minutes."));
}
const icon = n => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), u = document.createElementNS("http://www.w3.org/2000/svg", "use"); u.setAttribute("href", "#i-" + n); s.append(u); return s; };

/* ---------- posting ---------- */
const PLAT = { youtube: "YouTube", instagram: "Instagram", tiktok: "TikTok", x: "X" };
const saved = (file, p) => { const all = store.get("posts", {}), k = Object.keys(all); if (k.length > 80) delete all[k[0]]; all[file] = p; store.set("posts", all); };
function postOf() {
  const cap = $("caption").value.trim(), tags = tagText().split(/\s+/).filter(t => /^#\w/.test(t)), cr = prefs.credit ? $("creditText").value.trim() : "", ttl = (S.post?.youtube_title || (S.hook.replace(/\*/g, "") || cap || S.src?.title || "Reel").slice(0, 88) + " #Shorts");
  return { youtube: { title: ttl.slice(0, 100), text: [cap, cr, tags.slice(0, 3).join(" ")].filter(Boolean).join("\n\n") }, instagram: { text: [cap, cr, tags.slice(0, 5).join(" ")].filter(Boolean).join("\n\n") }, tiktok: { text: [cap, tags.slice(0, 5).join(" ")].filter(Boolean).join(" ") }, x: { text: [cap, tags.slice(0, 2).join(" ")].filter(Boolean).join(" ").slice(0, 280) } };
}
function postCard(p) {
  let on = store.get("plat", "instagram"); const box = h("div", { className: "note postbox" });
  const draw = () => {
    const d = p[on], text = h("textarea", { rows: 5, value: d.text, oninput: e => { d.text = e.target.value; n.textContent = left(); saved(p.file, p); } }), max = { youtube: 5000, instagram: 2200, tiktok: 2200, x: 280 }[on], left = () => `${text.value.length} / ${max}`, n = h("small", { className: "count" }); n.textContent = left(); const copy = (t, m) => navigator.clipboard.writeText(t).then(() => toast(m));
    const title = d.title != null ? h("input", { value: d.title, maxLength: 100, oninput: e => { d.title = e.target.value; saved(p.file, p); } }) : null, file = async () => new File([await (await fetch("/reels/" + encodeURIComponent(p.file))).blob()], p.file, { type: "video/mp4" });
    box.replaceChildren(h("h2", {}, "Post it"), h("div", { className: "plats" }, ...Object.entries(PLAT).map(([k, v]) => h("button", { className: k === on ? "on" : "", onclick: () => { on = k; store.set("plat", k); draw(); } }, v))),
      title ? h("label", { className: "col" }, "Title", title) : null, h("label", { className: "col" }, on === "youtube" ? "Description" : "Caption", text, n),
      h("div", { className: "row" }, h("button", { className: "main", onclick: tryDo(async () => { await copy(on === "youtube" ? d.title : d.text, on === "youtube" ? "Title copied. Come back to copy the description." : "Caption copied. Paste it on the page that opens."); await api("/api/goto", { to: on, file: p.file, text: d.text }); }) }, `Upload to ${PLAT[on]}`), title ? h("button", { onclick: () => copy(d.text, "Description copied.") }, "Copy description") : h("button", { onclick: () => copy(d.text, "Caption copied.") }, "Copy caption"),
        navigator.canShare?.({ files: [new File([""], "a.mp4", { type: "video/mp4" })] }) ? h("button", { onclick: tryDo(async () => { try { await navigator.share({ files: [await file()], text: d.text }); } catch (e) { if (e.name !== "AbortError") throw Error("Windows could not share this file. Use the upload button."); } }) }, "Share...") : null),
      h("p", { className: "hint" }, { youtube: "Opens YouTube's upload page and shows your reel in its folder. Drag it in, then paste the title and description.", instagram: "Opens Instagram and shows your reel in its folder. Press Create, drag it in, then paste the caption.", tiktok: "Opens TikTok's upload page and shows your reel in its folder. Drag it in, then paste the caption.", x: "Opens a new post on X with your text already written. Drag the reel in from its folder." }[on]));
  }; draw(); return box;
}
function openPost(x) { const p = store.get("posts", {})[x.file] || (() => { const t = x.caption || ""; return { file: x.file, youtube: { title: x.file.replace(/\.mp4$/, "").slice(0, 90) + " #Shorts", text: t }, instagram: { text: t }, tiktok: { text: t.replace(/\n+/g, " ") }, x: { text: t.replace(/\n+/g, " ").slice(0, 280) } }; })(); p.file = x.file; $("dlgBody").replaceChildren(h("div", { className: "row between" }, h("h2", {}, x.file), h("button", { onclick: () => $("dlg").close() }, "Close")), postCard(p)); }

/* ---------- clips from a long video ---------- */
const CL = { set: null, sel: new Set(), job: null, file: null, playing: null };
const FIRST = { waiting: "In line", video: "Getting the video...", listening: "Finding the exact cut...", failed: "Could not be downloaded" };
async function getClips(e) {
  const url = $("clipLink").value.trim(); if (!CL.file && !url) throw Error("Paste a link or upload a long video first."); if (CL.job) throw Error("Clips are already being made. Cancel that first.");
  let body = { count: +$("clipCount").value, length: $("clipLength").value, style: $("clipStyle").value, topic: $("clipTopic").value.trim(), best: $("clipBest").checked };
  if (CL.file) { if (!CL.file.id) CL.file.id = (await sendFile(CL.file.f, "&long=1")).file; Object.assign(body, { file: CL.file.id, name: CL.file.f.name.replace(/\.\w+$/, "") }); } else body.url = url;
  CL.set = null; CL.sel.clear(); $("clipGrid").replaceChildren(); $("clipHead").hidden = true; $("clipOld").replaceChildren(); $("clipRun").hidden = false; $("clipGo").disabled = true; $("clipStep").textContent = "Starting..."; $("clipBar").style.width = "0"; const t0 = Date.now();
  try {
    const { job: id } = await api("/api/clips", body); CL.job = id; let last = "";
    for (;;) {
      await new Promise(r => setTimeout(r, 500)); const j = await api("/api/job?id=" + id); $("clipStep").textContent = j.step; $("clipBar").style.width = j.pct + "%";
      if (j.partial) { const k = JSON.stringify(j.partial.clips.map(c => [c.status, c.title])); if (k !== last) { last = k; CL.set = j.result || j.partial; showClips(); } }
      if (j.state === "done") { CL.set = j.result; showClips(); const n = CL.set.clips.filter(c => c.status === "ready").length; toast(`${n} clips ready in ${Math.round((Date.now() - t0) / 1000)} seconds.`); break; }
      if (j.state === "error") throw Error(j.error); if (j.state === "stopped") { if (CL.set) { CL.set.clips = CL.set.clips.filter(c => c.status === "ready"); showClips(); } throw stopErr(); }
    }
  } finally { CL.job = null; $("clipRun").hidden = true; $("clipGo").disabled = false; }
}
function showClips() {
  const s = CL.set; $("clipHead").hidden = !s?.clips.length; if (!s) return; $("clipTitle").textContent = s.title; const cs = [...s.clips].sort((a, b) => (b.status === "ready") - (a.status === "ready") || b.score - a.score);
  const old = new Map([...$("clipGrid").children].map(e => [e.dataset.n, e]));
  $("clipGrid").replaceChildren(...cs.map(c => {
    const key = c.n + c.status, was = old.get(key); if (was) return was; const ok = c.status === "ready", card = h("div", { className: "clip" + (CL.sel.has(c.n) ? " sel" : "") }); card.dataset.n = key;
    const pic = h("div", { className: "pic", title: ok ? "Play" : "" }, ok ? h("img", { src: c.thumb, alt: "" }) : h("div", { className: "wait" }, FIRST[c.status]), h("span", { className: "score", title: "How strong this clip looks, out of 100" }, String(c.score)), ok ? h("span", { className: "len" }, `${mmss(c.end - c.start)}`) : null);
    if (ok) {
      const cb = h("input", { type: "checkbox", checked: CL.sel.has(c.n), onclick: e => { e.stopPropagation(); e.target.checked ? CL.sel.add(c.n) : CL.sel.delete(c.n); card.classList.toggle("sel", e.target.checked); countSel(); } }); cb.setAttribute("aria-label", "Select clip"); pic.append(cb);
      pic.onclick = () => { const v = pic.querySelector("video"); if (v) return v.paused ? v.play() : v.pause(); CL.playing?.remove(); vid.pause(); const p = h("video", { src: `/media/${c.sid}/proxy.mp4#t=${c.start},${c.end}`, autoplay: true, playsInline: true }); p.style.cssText = "position:absolute;inset:0"; p.ontimeupdate = () => { if (p.currentTime >= c.end) { p.remove(); } }; CL.playing = p; pic.querySelector("img").after(p); };
    }
    card.append(pic, h("div", { className: "in" }, h("b", {}, censor(c.title)), h("div", { className: "tags" }, ...c.why.map(w => h("span", {}, w)), c.risky ? h("span", { className: "warn", title: "Mentions a sensitive subject such as religion, race, politics or violence" }, "Check before posting") : null), h("p", {}, censor(c.text) || "Action, little talking"),
      ok ? h("div", { className: "row" }, h("button", { className: "soft", onclick: tryDo(() => editClip(c)) }, "Edit"), h("button", { className: "main", onclick: tryDo(async () => { const r = await makeClip(c, "Creating your reel"); saveFile(r); toast("Reel created. It is also in My reels."); }) }, "Create reel")) : null)); return card;
  })); countSel();
}
const countSel = () => { const n = CL.sel.size, all = (CL.set?.clips || []).filter(c => c.status === "ready").length; $("clipSave").querySelector("span").textContent = n ? `Create ${n} reel${n > 1 ? "s" : ""}` : "Create selected reels"; $("clipSave").disabled = !n; $("clipAll").checked = n > 0 && n === all; };
const saveFile = r => h("a", { href: r.url + "?download=1", download: r.file }).click();
async function openClip(c) {
  const m = await fetch(`/media/${c.sid}/meta.json`).then(r => { if (!r.ok) throw Error("This clip is no longer stored. Get the clips again."); return r.json(); }); CL.playing?.remove(); await ready(m, true, c);
  const look = [...store.get("looks", []), ...TEMPLATES].find(t => t.name === $("clipLook").value); if (look) applyLook(look);
  S.hook = $("hook").value = $("clipText").value === "title" ? censor(c.title) : ""; S.caption = $("caption").value = ""; await writePost(false, true).catch(() => { $("caption").value = "wait for the last line."; }); if (S.post) S.post.youtube_title = censor(c.title.replace(/\.\.\.$/, "")) + " #Shorts"; $("fileName").value = `${String(c.n + 1).padStart(2, "0")} ${c.title.replace(/[^\w\- ]/g, "").slice(0, 45)}`; dirty = true;
}
async function editClip(c) { await openClip(c); tab("text"); moreIdeas().catch(() => {}); }
async function makeClip(c, title) { busy(title, "Preparing...", 2); await openClip(c); await new Promise(r => setTimeout(r, 60)); repaint(); return exportReel(title); }
async function makeSelected() {
  const list = CL.set.clips.filter(c => CL.sel.has(c.n) && c.status === "ready").sort((a, b) => b.score - a.score); let n = 0, bad = 0;
  try { for (const c of list) { if (STOP.on) throw stopErr(); try { await makeClip(c, `Reel ${n + bad + 1} of ${list.length}`); n++; } catch (e) { if (e.stop) throw e; bad++; } } }
  catch (e) { if (e.stop) { toast(`Stopped. ${n} reels were already created.`); return; } throw e; }
  toast(`${n} reels created${bad ? `, ${bad} did not work` : ""}. They are in My reels.`); $("openReels").click();
}
async function showOld() { const { sets } = await api("/api/sets").catch(() => ({ sets: [] })); if (CL.set || CL.job) return; $("clipOld").replaceChildren(...(sets.length ? [h("h2", {}, "Earlier results"), ...sets.map(s => h("button", { className: "old", onclick: () => { CL.set = s; CL.sel.clear(); $("clipOld").replaceChildren(); showClips(); } }, h("span", {}, s.title), h("small", {}, `${s.clips.length} clips`)))] : [])); }
const setFile = f => { if (!f) return; CL.file = { f }; $("clipLink").value = ""; $("clipLink").placeholder = `${f.name} (${(f.size / 1e9).toFixed(2)} GB)`; toast("Video added. Choose your options, then press Get clips."); };
const fillLooks = () => { const v = $("clipLook").value || "Black tall"; $("clipLook").replaceChildren(...[...store.get("looks", []), ...TEMPLATES].map(t => h("option", {}, t.name))); $("clipLook").value = v; if (!$("clipLook").value) $("clipLook").selectedIndex = 0; };
$("clipForm").onsubmit = tryDo(getClips); $("clipUpload").onclick = () => $("clipFile").click(); $("clipFile").onchange = e => { setFile(e.target.files[0]); e.target.value = ""; }; $("clipLink").oninput = () => { CL.file = null; $("clipLink").placeholder = "Paste a link to a long video"; };
$("clipStop").onclick = () => { cancelJob(CL.job); $("clipStep").textContent = "Stopping..."; }; $("clipSave").onclick = tryDo(makeSelected); $("clipAll").onchange = e => { CL.sel = new Set(e.target.checked ? CL.set.clips.filter(c => c.status === "ready").map(c => c.n) : []); $("clipGrid").replaceChildren(); showClips(); };
$("busyStop").onclick = stopNow; addEventListener("keydown", e => { if (e.key === "Escape" && !$("busy").hidden) stopNow(); });

/* ---------- dialogs ---------- */
$("openReels").onclick = tryDo(async () => {
  const r = await api("/api/reels"); $("dlgBody").replaceChildren(h("div", { className: "row between" }, h("h2", {}, "My reels"), h("div", {}, h("button", { onclick: tryDo(() => api("/api/folder", {})) }, "Open folder"), " ", h("button", { onclick: () => $("dlg").close() }, "Close"))), r.items.length ? h("div", { className: "reels" }, ...r.items.map(x => h("div", {}, h("video", { src: x.url + "#t=0.5", controls: true, preload: "metadata" }), h("p", {}, x.file), h("a", { href: x.url + "?download=1", download: x.file }, "Download"), h("button", { className: "soft", style: "width:100%;margin-top:6px", onclick: () => openPost(x) }, "Post it")))) : h("p", { className: "hint" }, "Reels you create will be listed here.")); $("dlg").showModal();
});
$("openSettings").onclick = () => {
  $("dlgBody").replaceChildren(h("h2", {}, "Settings"), h("p", { className: "hint" }, "Your page name, username and picture are in Look, when you choose a Page post template."), h("p", { className: "hint" }, "Videos are found and downloaded over the internet. Finding moments, following faces and writing subtitles happen on this computer. Check US English sends only your text to languagetool.org."), h("p", { className: "hint" }, "If videos stop opening, update the downloader."), h("div", { className: "row" }, h("button", { onclick: tryDo(async () => { $("dlg").close(); const r = await job(api("/api/update", {}), "Updating"); toast(r.note); }) }, "Update downloader"), h("button", { className: "main", onclick: () => $("dlg").close() }, "Close"))); $("dlg").showModal();
};

/* ---------- wiring ---------- */
$("tabs").onclick = e => { const b = e.target.closest("button"); if (b) tab(b.dataset.tab === "find" ? home : b.dataset.tab); };
$("searchForm").onsubmit = tryDo(doSearch); $("linkForm").onsubmit = tryDo(async () => { let u = $("link").value.trim(); if (!u) throw Error("Paste a link first."); await openVideo({ url: u }); });
$("uploadBtn").onclick = () => $("upload").click(); $("upload").onchange = tryDo(async e => { const f = e.target.files[0]; e.target.value = ""; await uploadFile(f); }); $("auto").onclick = tryDo(makeForMe); const chips = () => { for (const b of $("chips").children) b.classList.toggle("on", b.dataset.v === $("cat").value); }; $("chips").append(...[...$("cat").options].map(o => { const b = h("button", { type: "button", onclick: tryDo(() => { $("cat").value = o.value; chips(); return doSearch(); }) }, o.text); b.dataset.v = o.value; return b; })); chips(); $("cat").onchange = tryDo(() => { chips(); return doSearch(); });
$("back").onclick = () => step(-1); $("next").onclick = () => step(1); $("back").disabled = true;
$("pageName").oninput = e => { prefs.page = e.target.value; pageChanged(); }; $("pageHandle").oninput = e => { prefs.handle = e.target.value; pageChanged(); }; $("pageHandle").onchange = e => { const v = e.target.value.trim(); if (v && !v.startsWith("@")) { prefs.handle = e.target.value = "@" + v.replace(/\s+/g, ""); pageChanged(); } };
for (const k of ["nameColor", "handleColor", "avatarSize", "avatarShape"]) $(k).oninput = e => { prefs[k] = k === "avatarSize" ? +e.target.value : e.target.value; pageChanged(); };
$("avatarBtn").onclick = $("avatarPick").onclick = () => $("avatarFile").click(); $("avatarDel").onclick = () => { prefs.avatar = ""; savePrefs(); loadAvatar(); drawTemplates(); };
$("avatarFile").onchange = e => { const f = e.target.files[0]; e.target.value = ""; if (!f) return; const i = new Image(); i.onload = () => { const c = h("canvas", { width: 340, height: 340 }), s = Math.min(i.width, i.height), g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(i, (i.width - s) / 2, (i.height - s) / 2, s, s, 0, 0, 340, 340); prefs.avatar = c.toDataURL("image/png"); savePrefs(); loadAvatar(); toast("Picture saved."); URL.revokeObjectURL(i.src); }; i.onerror = () => toast("That picture could not be opened.", 1); i.src = URL.createObjectURL(f); };
view.onclick = e => { if (S.style.kind !== "post" || !lay) return; const r = view.getBoundingClientRect(), y = (e.clientY - r.top) / r.height * H; if (y > lay.top - 20 && y < lay.top + prefs.avatarSize + 10) { tab("look"); $("postBox").scrollIntoView({ behavior: "smooth", block: "center" }); $("pageName").focus({ preventScroll: true }); } };
$("play").onclick = () => { if (S.src) vid.paused ? vid.play() : vid.pause(); }; vid.onplay = vid.onpause = () => $("play").classList.toggle("on", !vid.paused); $("muteView").onclick = () => { vid.muted = !vid.muted; $("muteView").classList.toggle("on", vid.muted); };
$("start").onchange = $("end").onchange = () => { if (S.src) { S.picked = -1; setRange(+$("start").value, +$("end").value, 1); showMoments(); } }; $("setStart").onclick = () => S.src && setRange(vid.currentTime, Math.max(S.end, vid.currentTime + 1), 1); $("setEnd").onclick = () => S.src && setRange(S.start, vid.currentTime, 1); $("snap").onclick = () => S.src && snap();
$("hook").oninput = e => { S.hook = e.target.value; dirty = true; }; $("clearHook").onclick = () => { S.hook = $("hook").value = ""; dirty = true; }; $("grammar").onclick = tryDo(checkGrammar); $("moreIdeas").onclick = $("topic").onchange = $("pov").onchange = tryDo(moreIdeas); $("copyCap").onclick = copyCaption; $("writePost").onclick = tryDo(async () => { if (!S.src) throw Error("Open a video first."); $("writePost").disabled = true; try { await writePost(); } finally { $("writePost").disabled = false; } });
prefs.tagsOn ??= true; $("tagsOn").checked = prefs.tagsOn; for (const b of $("mode").children) b.onclick = () => tab(b.dataset.go);
for (const k of ["protect", "follow", "bars", "subsOn", "censor", "credit", "tagsOn"]) $(k).onchange = e => { prefs[k] = e.target.checked; savePrefs(); dirty = true; if (k === "censor") showTranscript(), markTranscript(); };
for (const k of ["subColor", "subSize", "subPos"]) $(k).oninput = e => { prefs[k] = k === "subColor" ? e.target.value : +e.target.value; dirty = true; savePrefs(); };
for (const k of NUM) $(k).oninput = e => { S.style[k] = +e.target.value; dirty = true; }; for (const k of VAL) $(k).oninput = e => { S.style[k] = e.target.value; dirty = true; }; for (const k of CHK) $(k).onchange = e => { S.style[k] = e.target.checked; dirty = true; };
$("shape").onchange = e => { S.wanted = e.target.value; dirty = true; repaint(); if (S.style.shape !== S.wanted) toast("That shape would make this clip blurry, so a sharper one was used. Turn off Protect quality to force it."); };
$("nudge").oninput = e => { S.nudge = e.target.value / 100; }; $("cy").oninput = e => { S.cy = e.target.value / 100; }; $("zoom").oninput = e => { S.zoom = e.target.value / 100; dirty = true; };
$("shuffle").onclick = () => applyLook(TEMPLATES[Math.floor(Math.random() * TEMPLATES.length)]);
$("saveLook").onclick = () => { const n = $("lookName").value.trim(); if (!n) return toast("Give your look a name first.", 1); if (TEMPLATES.some(t => t.name === n)) return toast("That name is already used by a template.", 1); const l = store.get("looks", []).filter(t => t.name !== n); S.style.name = n; store.set("looks", [{ ...S.style, shape: S.wanted }, ...l]); $("lookName").value = ""; drawTemplates(); toast("Look saved."); };
$("musicBtn").onclick = () => $("music").click(); $("music").onchange = tryDo(async e => { const f = e.target.files[0]; e.target.value = ""; if (!f) return; const r = await (await fetch("/api/music?name=" + encodeURIComponent(f.name), { method: "POST", headers: { "X-Reel-Maker": "1" }, body: f })).json(); if (r.error) throw Error(r.error); S.music = r.music; $("musicName").replaceChildren(r.name + " ", h("button", { onclick: () => { S.music = null; $("musicName").replaceChildren(); checks(); } }, "Remove")); checks(); });
$("audioMode").onchange = checks; $("caption").onchange = checks; $("vol").value = 100; $("musicVol").value = 40; $("export").onclick = tryDo(exportReel);
let dragN = 0; addEventListener("dragenter", e => { if (e.dataTransfer.types.includes("Files")) { dragN++; $("drop").hidden = false; } }); addEventListener("dragleave", () => { if (--dragN <= 0) { dragN = 0; $("drop").hidden = true; } }); addEventListener("dragover", e => e.preventDefault()); addEventListener("drop", tryDo(async e => { dragN = 0; $("drop").hidden = true; const f = e.dataTransfer.files[0]; if ($("tab-clips").classList.contains("on")) return setFile(f); await uploadFile(f); }));
addEventListener("keydown", e => { if (e.code === "Space" && !e.target.closest("input,textarea,select,button,dialog")) { e.preventDefault(); $("play").click(); } });
for (const f in FONTS) $("font").append(h("option", {}, f)); syncLook(); loadAvatar(); drawTemplates(); moreIdeas().catch(() => {}); tab("find"); requestAnimationFrame(frame);
const ping = () => fetch("/api/ping").catch(() => {}); setInterval(ping, 20000); const net = () => api("/api/status").then(s => { $("net").textContent = s.online ? "Online" : "No internet"; $("net").className = "net " + (s.online ? "on" : "off"); }).catch(() => { $("net").textContent = "Closed"; $("net").className = "net off"; }); net(); setInterval(net, 60000);

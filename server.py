"""Reel Maker: a local web app that finds videos, picks the best moments, suggests text and exports 9:16 reels.

Runs only on this computer (127.0.0.1). Internet is used to search and download videos and to check grammar.
Start it with the desktop shortcut, or:  py -3.12 server.py
"""
import base64, hashlib, json, os, random, re, shutil, subprocess, sys, threading, time, traceback, urllib.parse, urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
OUT = ROOT / "My Reels"
CACHE = Path.home() / "ReelMakerCache"          # downloaded clips; cleaned after 7 days
PORT = 8765
W, H = 1080, 1920
NOWIN = 0x08000000 if os.name == "nt" else 0    # no black console windows


def tool(name):
    """Find ffmpeg, also right after setup when Windows has not refreshed its paths yet."""
    saved = ROOT / "ffmpeg_path.txt"; near = Path(saved.read_text(encoding="utf-8-sig").strip()).with_name(name + ".exe") if saved.exists() else None
    return shutil.which(name) or (str(near) if near and near.exists() else name)


FFMPEG, FFPROBE = tool("ffmpeg"), tool("ffprobe")
LONG = 15 * 60                                  # longer videos: only a chosen part is downloaded
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json",
        ".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png", ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8"}
last_ping = time.time()
def read_ideas():
    out = []
    for line in (ROOT / "ideas.txt").read_text(encoding="utf-8-sig").splitlines():
        p = [x.strip() for x in line.split("|")]
        if line.startswith("#") or len(p) < 2 or not p[0]: continue
        p += [""] * (5 - len(p)); out.append(dict(hook=p[0], caption=p[1], topics=p[2].split(), feel=p[3].split(), pov=p[4]))
    return out


IDEAS = read_ideas()


class Oops(Exception):
    """An error whose text is shown to the user."""


# ---------------------------------------------------------------- jobs
JOBS, JLOCK = {}, threading.Lock()
PROCS, TL = {}, threading.local()       # programs started for each task, so Cancel can stop them


class Stopped(Exception):
    """The user pressed Cancel."""


def check():
    job = getattr(TL, "job", None)
    if job and job.get("cancel"): raise Stopped


def carry(fn):
    """Let helper threads belong to the same task, so Cancel reaches them too."""
    job = getattr(TL, "job", None)
    def inner(*a): TL.job = job; return fn(*a)
    return inner


def track(p, on=True):
    job = getattr(TL, "job", None)
    if job: (PROCS.setdefault(job["id"], set()).add if on else PROCS.get(job["id"], set()).discard)(p)


def cancel(jid):
    job = JOBS.get(jid)
    if job and job["state"] == "running":
        job["cancel"] = True; job["state"] = "stopped"; job["at"] = time.time()
        for p in list(PROCS.get(jid, ())): subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=NOWIN)
    return dict(ok=True)


def start_job(fn, *args):
    jid = hashlib.sha1(os.urandom(16)).hexdigest()[:12]
    job = JOBS[jid] = dict(id=jid, state="running", step="Starting...", pct=0, result=None, error=None, at=time.time())

    def say(step=None, pct=None, partial=None):
        check()
        if partial is not None: job["partial"] = partial
        if step is not None: job["step"] = step
        if pct is not None: job["pct"] = round(float(pct), 1)

    def run():
        TL.job = job
        try:
            res = fn(say, *args); check(); job["result"] = res; job["pct"] = 100; job["state"] = "done"
        except Exception as e:
            if job.get("cancel") or isinstance(e, Stopped): job["state"] = "stopped"; return
            if isinstance(e, Oops): job["error"] = str(e); job["state"] = "error"; return
            traceback.print_exc(); job["error"] = f"Something went wrong: {str(e)[:300]}"; job["state"] = "error"
        finally: job["at"] = time.time(); PROCS.pop(jid, None)
    threading.Thread(target=run, daemon=True).start()
    with JLOCK:
        for k in [k for k, j in JOBS.items() if j["state"] != "running" and time.time() - j["at"] > 3600]: JOBS.pop(k, None)
    return {"job": jid}


def run(cmd, **kw):
    check(); p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=NOWIN); track(p)
    try: out, err = p.communicate(timeout=kw.get("timeout"))
    except subprocess.TimeoutExpired: p.kill(); p.communicate(); raise Oops("That took too long, so it was stopped. Please try again.")
    finally: track(p, False)
    check(); return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def probe(path):
    r = run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,avg_frame_rate:stream_side_data=rotation:format=duration", "-of", "json", path])
    d = json.loads(r.stdout or b"{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v: raise Oops("That file has no video in it.")
    w, h = v["width"], v["height"]
    rot = next((abs(int(float(x.get("rotation", 0)))) for x in v.get("side_data_list", []) if "rotation" in x), 0)
    if rot in (90, 270): w, h = h, w
    try: a, b = v["avg_frame_rate"].split("/"); fps = float(a) / float(b)
    except Exception: fps = 30.0
    return dict(w=w, h=h, fps=fps if 1 < fps < 240 else 30.0, dur=float(d.get("format", {}).get("duration") or 0), codec=v.get("codec_name"),
                audio=any(s.get("codec_type") == "audio" for s in d.get("streams", [])), acodec=next((s.get("codec_name") for s in d.get("streams", []) if s.get("codec_type") == "audio"), None))


# ---------------------------------------------------------------- search
YEAR = time.localtime().tm_year
CATS = {
    "any": ([""], ["most viewed funny scene", "iconic scene everyone knows", "best reaction ever caught on camera", "funniest moment on live tv"]),
    "new_movies": ([f"official trailer {YEAR}", "official clip"], [f"official trailer {YEAR} comedy", f"official trailer {YEAR} marvel", f"new movie official clip {YEAR}", f"official final trailer {YEAR}", f"official trailer {YEAR} animation", f"official trailer {YEAR + 1}"]),
    "old_movies": (["classic movie scene"], ["classic comedy movie scene 90s", "iconic 80s movie scene", "funny scene 2000s movie clip", "movieclips comedy scene", "classic hollywood funny scene", "romantic comedy movie clip"]),
    "tv_shows": (["tv show official scene"], ["The Office US funny scene", "Friends funniest scene", "Brooklyn Nine-Nine cold open", "Modern Family funny scene", "Parks and Recreation funny scene", "Abbott Elementary clip", "Netflix series official clip", "Seinfeld best scene"]),
    "memes": (["meme original video"], ["original meme video", "viral video original upload", "funny viral clip never gets old", "reaction meme original clip", "classic internet videos original"]),
    "animals": (["funny animal video"], ["funny cat original viral video", "dog fails to listen funny", "penguin falling over funny", "panda being clumsy zoo", "raccoon stealing food", "goat screaming original"]),
    "cartoons": (["animated movie clip"], ["Minions funny clip official", "Shrek funny scene clip", "SpongeBob funny moment clip", "Tom and Jerry classic", "Pixar official clip funny", "Kung Fu Panda funny scene"]),
    "talk_shows": (["interview funny moment"], ["talk show funniest interview moment", "Graham Norton funny story", "Saturday Night Live sketch", "celebrity funny interview clip", "game show funny answer"]),
    "sports": (["funny sports moment"], ["funniest sports moments", "mascot funny moment", "athlete funny interview", "referee funny moment"]),
}


def ydl(**o):
    import yt_dlp
    class Quiet:
        def debug(self, m): pass
        def info(self, m): pass
        def warning(self, m): pass
        def error(self, m): print("yt-dlp:", m)
    return yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noprogress": True, "socket_timeout": 20, "logger": Quiet(), "ffmpeg_location": str(Path(FFMPEG).parent) if Path(FFMPEG).is_absolute() else None, **o})


FOREIGN = re.compile(r"hindi|tamil|telugu|malayalam|kannada|punjabi|bollywood|bhojpuri|marathi|bengali|urdu|t-series|red chillies|rohit shetty|dharma prod|yash raj|\bin cinemas (?:1st|\d)|espa[nñ]ol|latino|subtitulado|castellano|deutsch|german trailer|fran[cç]ais|\bvf\b|vostfr|dublado|legendado|italiano|india\b", re.I)


def is_english(e):
    t = f"{e.get('title') or ''} {e.get('channel') or ''}"; letters = [c for c in t if c.isalpha()]
    return not FOREIGN.search(t) and sum(ord(c) < 0x250 for c in letters) >= .92 * len(letters)


def search(q):
    text, cat = (q.get("q") or "").strip()[:200], q.get("cat", "any")
    if q.get("src") == "archive": return search_archive(text, int(q.get("page", 1)))
    suffixes, ideas = CATS.get(cat, CATS["any"])
    query = f"{text} {suffixes[0]}".strip() if text else random.choice(ideas)
    n = 60
    try: info = ydl(extract_flat=True).extract_info(f"ytsearch{n}:{query}", download=False)
    except Exception as e: raise Oops("Search did not work. Check your internet connection and try again.") from e
    lo, hi = {"short": (3, 60), "medium": (3, 600), "long": (600, 1e9)}.get(q.get("len"), (3, 1e9))
    items = []
    for e in info.get("entries") or []:
        if not e or not e.get("duration") or not lo <= e["duration"] <= hi or e.get("live_status") == "is_live" or (q.get("eng", True) and not is_english(e)): continue
        items.append(dict(url=f"https://www.youtube.com/watch?v={e['id']}", title=e.get("title") or "", channel=e.get("channel") or e.get("uploader") or "",
                          dur=e["duration"], views=e.get("view_count") or 0, thumb=f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg", src="YouTube"))
    if q.get("sort") != "relevance": items.sort(key=lambda x: -x["views"])
    return dict(query=query, items=items)


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (local reel maker)"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)


def search_archive(text, page):
    text = re.sub(r'[^\w\s\'-]', " ", text).strip()
    q = f'(title:({text}) OR subject:({text}) OR creator:({text})) AND ' if text else ""
    q += "mediatype:movies AND collection:(feature_films OR comedy_films OR silent_films OR classic_cartoons OR short_films)"
    try:
        docs = get_json("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode({"q": q, "rows": 30, "page": page, "output": "json", "sort[]": "downloads desc"})
                        + "&fl[]=identifier&fl[]=title&fl[]=year&fl[]=downloads&fl[]=licenseurl")["response"]["docs"]
    except Exception as e: raise Oops("The Internet Archive did not answer. Try again in a moment.") from e
    return dict(query=text or "most downloaded classics", items=[dict(url=f"https://archive.org/details/{d['identifier']}", title=str(d.get("title", "")) + (f" ({d['year']})" if d.get("year") else ""),
                channel="Marked public domain" if "publicdomain" in str(d.get("licenseurl", "")) else "Rights not stated", dur=0, views=d.get("downloads", 0),
                thumb=f"https://archive.org/services/img/{d['identifier']}", src="Internet Archive") for d in docs])


# ---------------------------------------------------------------- loading a video
def sdir(sid):
    if not re.fullmatch(r"[0-9a-f]{12}", sid or ""): raise Oops("That video is no longer open. Load it again.")
    return CACHE / sid


def meta(sid):
    p = sdir(sid) / "meta.json"
    if not p.exists(): raise Oops("That video is no longer open. Load it again.")
    return json.loads(p.read_text(encoding="utf-8"))


def save_meta(m): (sdir(m["id"]) / "meta.json").write_text(json.dumps(m), encoding="utf-8")


def check_url(u):
    p = urllib.parse.urlparse(u or "")
    if p.scheme not in ("http", "https") or not p.hostname: raise Oops("Paste a full link that starts with https://")
    if re.fullmatch(r"localhost|127\..*|0\..*|10\..*|192\.168\..*|169\.254\..*|172\.(1[6-9]|2\d|3[01])\..*|\[.*\]", p.hostname): raise Oops("That link points to a private address.")
    return u


def archive_file(ident):
    m = get_json(f"https://archive.org/metadata/{urllib.parse.quote(ident)}")
    fs = [f for f in m.get("files", []) if f["name"].lower().endswith((".mp4", ".m4v")) and float(f.get("height") or 0) >= 200]
    fs = [f for f in fs if not f["name"].lower().endswith(".ia.mp4")] or fs
    if not fs: raise Oops("This film has no video file that can be used. Try another one.")
    f = max(fs, key=lambda f: (min(float(f["height"]), 1080), -float(f.get("size") or 0)))
    def secs(x):
        try: return float(x)
        except ValueError: return sum(float(p) * 60 ** i for i, p in enumerate(reversed(x.split(":"))))
    return f"https://archive.org/download/{urllib.parse.quote(ident)}/{urllib.parse.quote(f['name'])}", secs(str(f.get("length") or 0)), str(m.get("metadata", {}).get("title", ident))


def download(say, url, out, fmt_sort, section=None, label="Downloading", lo=5, hi=80, fmt="bv*+ba/b", exts=(".mp4", ".mkv", ".webm", ".mov")):
    def hook(d):
        check(); t = d.get("total_bytes") or d.get("total_bytes_estimate")
        if d.get("status") == "downloading" and t: say(f"{label}... {100 * d['downloaded_bytes'] / t:.0f}%", lo + (hi - lo) * d["downloaded_bytes"] / t)
    opts = dict(format=fmt, format_sort=fmt_sort, outtmpl=str(out) + ".%(ext)s", merge_output_format="mp4", noplaylist=True, progress_hooks=[hook], retries=5, fragment_retries=5, concurrent_fragment_downloads=4, overwrites=True)
    if section:
        import yt_dlp
        opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [section])
    err = None
    for attempt in range(3):
        try:
            with ydl(**opts) as y: info = y.extract_info(url, download=True)
            f = next((p for p in out.parent.glob(out.name + ".*") if p.stem == out.name and p.suffix in exts), None)
            if f: return f, info
        except Exception as e:
            check(); err = str(e); say("The site was busy, trying again..."); time.sleep(1.5 * (attempt + 1))
    msg = re.sub(r"\x1b\[[0-9;]*m", "", err or "")
    if "403" in msg: raise Oops("YouTube refused this download. Try again in a minute, use another upload of the same clip, or press Update downloader in Settings.")
    if "sign in" in msg.lower() or "private" in msg.lower() or "login" in msg.lower(): raise Oops("This video needs a login, so it can't be loaded. Try another one.")
    raise Oops("This video could not be downloaded. Try another link. " + msg[-160:])


def make_proxy(src, dst, info):
    """Small H.264 copy the browser can play and scrub smoothly. Same timeline as the source."""
    if info["h"] >= 700 and NVENC:         # the graphics card does it almost for free
        r = run([FFMPEG, "-v", "error", "-y", "-hwaccel", "cuda", "-hwaccel_output_format", "cuda", "-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale_cuda=-2:540:format=yuv420p", "-c:v", "h264_nvenc", "-preset", "p2", "-cq", "27", "-b:v", "0", "-g", "24", *(["-c:a", "copy"] if info.get("acodec") == "aac" else ["-c:a", "aac", "-b:a", "128k", "-ac", "2"]), "-movflags", "+faststart", dst])
        if r.returncode == 0 and dst.exists() and dst.stat().st_size > 20000: return
    r = run([FFMPEG, "-v", "error", "-y", "-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale=-2:'min(540,ih)',format=yuv420p", "-r", f"{min(info['fps'], 30):.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-g", "24", "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-movflags", "+faststart", dst])
    if r.returncode: raise Oops("This video file could not be read.")


def black_bars(path, dur):
    """Find the real picture area so black bars are never part of the reel. Returned as fractions."""
    p, boxes = probe(path), []
    for f in (.15, .35, .5, .65, .85):
        r = run([FFMPEG, "-hide_banner", "-ss", f"{dur * f:.2f}", "-t", "1", "-i", path, "-an", "-vf", "cropdetect=24:2:0", "-f", "null", "-"])
        m = re.findall(rb"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        if m: boxes.append(tuple(map(int, m[-1])))
    boxes = [b for b in boxes if b[0] > p["w"] * .3 and b[1] > p["h"] * .3]
    if not boxes: return [0, 0, 1, 1]
    x0, y0 = min(b[2] for b in boxes), min(b[3] for b in boxes)
    x1, y1 = max(b[2] + b[0] for b in boxes), max(b[3] + b[1] for b in boxes)
    b = [x0 / p["w"], y0 / p["h"], (x1 - x0) / p["w"], (y1 - y0) / p["h"]]
    return [round(v, 4) for v in b] if b[2] < .985 or b[3] < .985 else [0, 0, 1, 1]


def official_words(info, path):
    """Use the uploader's own English subtitles when they exist: exact words, no listening needed."""
    subs = info.get("subtitles") or {}
    tracks = next((subs[k] for k in ("en", "en-US", "en-GB", *[k for k in subs if k.startswith("en")]) if k in subs), None)
    url = next((t["url"] for t in tracks or [] if t.get("ext") == "json3"), None)
    if not url: return
    try:
        with ydl() as y: ev = json.loads(y.urlopen(url).read()).get("events", [])
    except Exception: return
    out = []
    for i, e in enumerate(ev):
        t = "".join(s.get("utf8", "") for s in e.get("segs") or []).replace("\n", " ")
        t = re.sub(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*|[♪♫]|<[^>]+>", " ", t); t = re.sub(r"(^|\s)-+\s*(?=\S)", r"\1", t); t = re.sub(r"(^|[.!?]\s+)[A-Z][A-Za-z.' ]{1,18}:\s+", r"\1", t); ws = t.split()
        if not ws: continue
        a = e["tStartMs"] / 1000; full = e.get("dDurationMs", 2000) / 1000; nxt = next((x["tStartMs"] / 1000 for x in ev[i + 1:] if x.get("segs") and x["tStartMs"] / 1000 > a), a + full)
        d = max(.25, min(full, nxt - a, sum(len(w) + 1 for w in ws) * .07 + .35)); tot = sum(len(w) + 1 for w in ws); p = a
        for w in ws: n = d * (len(w) + 1) / tot; out.append([round(p, 2), round(p + n, 2), w]); p += n
    if len(out) >= 8: path.write_text(json.dumps(out), encoding="utf-8")


def load(say, q):
    """Open a video. Unfinished files are removed when it fails or is cancelled."""
    before = {d.name for d in CACHE.iterdir()}
    try: return load_video(say, q)
    except Exception:
        for d in CACHE.iterdir():
            if d.name not in before and re.fullmatch(r"[0-9a-f]{12}", d.name) and not (d / "meta.json").exists() and getattr(TL, "sid", None) == d.name: shutil.rmtree(d, ignore_errors=True)
        raise


def load_video(say, q):
    url = check_url(q.get("url", "").strip()); a, b = q.get("from"), q.get("to")
    sid = hashlib.sha1(f"{url}|{a}|{b}".encode()).hexdigest()[:12]; d = CACHE / sid; TL.sid = sid
    if (d / "meta.json").exists(): os.utime(d); return meta(sid)
    d.mkdir(parents=True, exist_ok=True); say("Opening the video...", 3)
    m = dict(id=sid, url=url, offset=0, hq=False)
    arch = re.match(r"https://archive\.org/details/([^/?#]+)", url)
    if arch:
        direct, total, title = archive_file(urllib.parse.unquote(arch[1])); maxh = 0; m.update(title=title, channel="Internet Archive")
    else:
        try: info = ydl(noplaylist=True).extract_info(url, download=False)
        except Exception as e: raise Oops("This link could not be opened. It may be private, removed or not supported.") from e
        if info.get("_type") == "playlist": info = next((e for e in info.get("entries") or [] if e), info)
        total = float(info.get("duration") or 0); maxh = max([f.get("height") or 0 for f in info.get("formats") or [] if f.get("vcodec") != "none"] or [0])
        m.update(title=info.get("title") or "Video", channel=info.get("channel") or info.get("uploader") or info.get("extractor_key") or "", views=info.get("view_count"))
    if total > LONG and (a is None or b is None): shutil.rmtree(d, ignore_errors=True); return dict(long=True, total=total, title=m["title"], url=url)
    if total > LONG or (arch and a is not None):
        a = max(0.0, float(a)); b = min(float(b), a + 600, total or 1e9)
        if b - a < 3: raise Oops("Pick a part that is at least a few seconds long.")
        if arch:
            say("Downloading that part of the film...", 15); f = d / "full.mp4"
            r = run([FFMPEG, "-v", "error", "-y", "-rw_timeout", "30000000", "-ss", a, "-i", direct, "-t", b - a, "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", "-movflags", "+faststart", f], timeout=900)
            if r.returncode: raise Oops("The Internet Archive stopped the download. Try again.")
        else: f, _ = download(say, url, d / "full", ["res:1080", "vcodec:h264"], (a, b), "Downloading that part")
        m.update(offset=a, hq=f.name); p = probe(f); say("Preparing the preview...", 82); make_proxy(f, d / "proxy.mp4", p); m.update(w=p["w"], h=p["h"], fps=p["fps"])
    elif arch:
        return load_video(say, dict(url=url, **{"from": 0, "to": min(total or 600, 600)}))
    else:
        f, _ = download(say, url, d / "small", ["res:480", "vcodec:h264"], None, "Downloading preview"); p = probe(f)
        say("Preparing the preview...", 82); make_proxy(f, d / "proxy.mp4", p); f.unlink(missing_ok=True)
        official_words(info, d / "words.json")
        h = maxh or p["h"]; m.update(w=round(p["w"] * h / p["h"]), h=h, fps=p["fps"])
    return finish_load(say, m)


def finish_load(say, m):
    d = sdir(m["id"]); p = probe(d / "proxy.mp4"); say("Removing black bars...", 92)
    m.update(dur=p["dur"], audio=p["audio"], band=black_bars(d / "proxy.mp4", p["dur"])); save_meta(m); return m


def load_upload(say, path, name):
    sid = path.parent.name; p = probe(path); say("Preparing the preview...", 30)
    if p["dur"] > 3600: raise Oops("Please use a video shorter than one hour.")
    make_proxy(path, path.parent / "proxy.mp4", p)
    return finish_load(say, dict(id=sid, url="", title=Path(name).stem, channel="My file", offset=0, hq=path.name, w=p["w"], h=p["h"], fps=p["fps"]))


def ensure_full(say, m):
    """The best quality copy, fetched only when it is needed for the export."""
    d = sdir(m["id"])
    if m.get("hq") and (d / m["hq"]).exists(): return d / m["hq"]
    f, _ = download(say, m["url"], d / "full", ["res:2160", "vcodec:vp9", "br"], None, "Downloading best quality", 5, 60)
    p = probe(f); m.update(hq=f.name, w=p["w"], h=p["h"], fps=p["fps"]); save_meta(m); return f


# ---------------------------------------------------------------- understanding a video
_model, MLOCK = None, threading.Lock()


def quick_model():
    """Small, fast speech model used for clips."""
    global _fast
    if _fast is None:
        from faster_whisper import BatchedInferencePipeline, WhisperModel
        _fast = BatchedInferencePipeline(WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=max(4, (os.cpu_count() or 8) - 2)))
    return _fast


def words_of(say, m, quick=False):
    d = sdir(m["id"]); f = d / "words.json"
    if f.exists(): return json.loads(f.read_text(encoding="utf-8"))
    if not m.get("audio"): return []
    global _model
    import numpy as np
    say("Listening to the dialogue...", 5)
    raw = run([FFMPEG, "-v", "error", "-i", d / "proxy.mp4", "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]).stdout
    audio, out = np.frombuffer(raw, np.float32), []
    with MLOCK:
        check()
        if _model is None and not quick:
            from faster_whisper import WhisperModel
            _model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=max(2, (os.cpu_count() or 4) // 2))
        segs, _ = quick_model().transcribe(audio, batch_size=8, beam_size=1, word_timestamps=True) if quick else _model.transcribe(audio, word_timestamps=True, vad_filter=True, condition_on_previous_text=False, beam_size=2)
        for s in segs:
            say(f"Listening to the dialogue... {min(99, 100 * s.end / max(m['dur'], 1)):.0f}%", 5 + 80 * min(1, s.end / max(m["dur"], 1)))
            if s.no_speech_prob > .75: continue
            for w in s.words or []:
                t = w.word.strip()
                if t.startswith("-") and out: out[-1][1], out[-1][2] = round(w.end, 2), out[-1][2] + t       # "co -worker" -> "co-worker"
                elif t: out.append([round(w.start, 2), round(w.end, 2), t])
    f.write_text(json.dumps(out), encoding="utf-8"); return out


def loudness(m):
    import numpy as np
    raw = run([FFMPEG, "-v", "error", "-i", sdir(m["id"]) / "proxy.mp4", "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"]).stdout
    a = np.frombuffer(raw, np.float32); n = 2000
    if len(a) < n: return [0]
    return [float(x) for x in np.sqrt((a[:len(a) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-9)]   # one value per 0.25 s


FEEL = {
    "panic": "fire run help god happening calm hurry emergency hide quick danger scared",
    "angry": "shut hate mad stupid idiot stop kill fight angry how dare enough ridiculous",
    "sad": "sorry cry miss alone lost goodbye die died hurt never tears",
    "awkward": "uh um well sorry what weird awkward sir excuse",
    "love": "love heart kiss beautiful marry baby together date",
    "proud": "best win won great amazing champion proud genius perfect",
    "tired": "sleep tired bed late morning wake exhausted monday",
    "confused": "what why who how understand mean huh know",
    "judging": "wearing really seriously hope standards average ugly bad wrong opinion",
    "happy": "yes yay party fun dance happy great celebrate laugh haha",
    "money": "money pay dollars rich poor buy bill cost price expensive",
    "food": "eat food hungry pizza dinner lunch cook delicious cake chicken",
}


def feelings(text):
    ws = re.findall(r"[a-z']+", text.lower()); sc = {k: sum(w in v.split() for w in ws) for k, v in FEEL.items()}
    return [k for k, v in sorted(sc.items(), key=lambda x: -x[1]) if v][:3]


def analyze(say, q):
    m = meta(q["id"]); ws = words_of(say, m); say("Finding the best moments...", 88); loud = loudness(m) if m["audio"] else [0]
    avg = sum(loud) / len(loud) + 1e-6
    level = lambda a, b: max(loud[int(a * 4):max(int(a * 4) + 1, int(b * 4))] or [0]) / avg
    sents, cur = [], []                                   # sentences: split on punctuation or a pause
    for i, w in enumerate(ws):
        cur.append(w); nxt = ws[i + 1] if i + 1 < len(ws) else None
        if nxt is None or re.search(r"[.!?]$", w[2]) or nxt[0] - w[1] > .8: sents.append((cur[0][0], cur[-1][1], " ".join(x[2] for x in cur))); cur = []
    cand = []
    for i in range(len(sents)):
        for j in range(i, min(i + 8, len(sents))):
            a, b = sents[i][0], sents[j][1]
            if j > i and sents[j][0] - sents[j - 1][1] > 3.5: break
            if b - a > 16: break
            if b - a < 2.2: continue
            text = " ".join(s[2] for s in sents[i:j + 1]); n = j - i + 1; tail = sents[j + 1][0] - b if j + 1 < len(sents) else 2
            s = 2.2 * min(n, 4) + 1.5 * len(re.findall(r"[!?]", text)) ** .7 + 1.4 * min(level(a, b), 4) + 1.2 * len(feelings(text)) + min(tail, 1.2) * 1.5
            s -= abs((b - a) - 8) * .28 + (2.5 if re.search(r"subscribe|theaters|coming soon|rated|in cinemas|link in", text, re.I) else 0) + (1.5 if a < 3 and m["dur"] > 60 else 0)
            cand.append((s, a, b, text))
    if len(cand) < 3:                                     # little or no talking: use the loudest or most eventful places
        step = max(1, int(len(loud) / 60)); L = min(9.0, m["dur"])
        for t in range(0, max(1, len(loud) - int(L * 4)), step): cand.append((level(t / 4, t / 4 + L) * .8, t / 4, min(t / 4 + L, m["dur"]), ""))
        if m["dur"] <= 15: cand.append((9, 0, m["dur"], ""))
    picks = []
    for s, a, b, text in sorted(cand, key=lambda c: -c[0]):
        prev = max([x[1] for x in ws if x[1] <= a + .02] or [0]); nxt = min([x[0] for x in ws if x[0] >= b - .02] or [m["dur"]])
        a2, b2 = max(prev, a - .25, 0), min(nxt, b + .45, m["dur"])      # breathing room, never cutting a word
        if any(min(b2, p["end"]) - max(a2, p["start"]) > .5 * min(b2 - a2, p["end"] - p["start"]) for p in picks): continue
        picks.append(dict(start=round(a2, 2), end=round(b2, 2), text=text, feel=feelings(text)))
        if len(picks) == 6: break
    say("Making thumbnails...", 94)
    for i, p in enumerate(picks):
        run([FFMPEG, "-v", "error", "-y", "-ss", (p["start"] + p["end"]) / 2, "-i", sdir(m["id"]) / "proxy.mp4", "-frames:v", "1", "-vf", "scale=240:-2", sdir(m["id"]) / f"m{i}.jpg"])
        p["thumb"] = f"/media/{m['id']}/m{i}.jpg?{int(time.time())}"
    return dict(words=ws, moments=picks)


def shots(say, q):
    """Cuts inside the chosen part, and where the face is in each shot, so the crop follows people."""
    import cv2, numpy as np
    m, a, b = meta(q["id"]), float(q["start"]), float(q["end"]); bx, by, bw, bh = m["band"]
    cap = cv2.VideoCapture(str(sdir(m["id"]) / "proxy.mp4")); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    face = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml"); alt = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml"); side = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
    cap.set(cv2.CAP_PROP_POS_MSEC, a * 1000); out, prev, faces, start, n = [], None, [], a, 0
    def close(end):
        cx = .5
        if faces:
            top = max(f[1] for f in faces); good = [f[0] for f in faces if f[1] > top * .35]; cx = float(np.median(good))
        out.append(dict(t=round(start, 3), cx=round(min(1, max(0, cx)), 3), face=bool(faces)))
    while True:
        ok, fr = cap.read(); t = a + n / fps
        if not ok or t >= b or n > 3000: break
        H0, W0 = fr.shape[:2]; fr = fr[int(by * H0):int((by + bh) * H0), int(bx * W0):int((bx + bw) * W0)]
        small = cv2.cvtColor(cv2.resize(fr, (64, 36)), cv2.COLOR_BGR2HSV).astype(np.float32)
        if prev is not None and np.abs(small - prev).mean() > 26 and t - start > .25: close(t); faces, start = [], t
        prev = small
        if n % max(1, int(fps / 6)) == 0:
            g = cv2.equalizeHist(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)); ms = max(24, int(fr.shape[0] * .12)); hits = list(face.detectMultiScale(g, 1.12, 6, minSize=(ms, ms))) or list(alt.detectMultiScale(g, 1.1, 4, minSize=(ms, ms))) or list(side.detectMultiScale(g, 1.12, 6, minSize=(ms, ms)))
            for x, y, w, h in hits: faces.append(((x + w / 2) / fr.shape[1], w * h))
            say("Finding faces...", min(95, 100 * (t - a) / max(b - a, .1)))
        n += 1
    cap.release(); close(b); return dict(shots=out)


# ---------------------------------------------------------------- many clips from one long video
SETS = CACHE / "sets"


def auto_words(ev):
    """YouTube's automatic captions: every word with its own time."""
    out = []
    for e in ev:
        for s in e.get("segs") or []:
            t = s.get("utf8", "").strip()
            if t:
                a = (e.get("tStartMs", 0) + s.get("tOffsetMs", 0)) / 1000
                for w in ([t] if t.startswith("[") else t.split()): out.append([round(a, 2), 0, w])
    out.sort(key=lambda w: w[0])
    for i, w in enumerate(out): w[1] = round(min(out[i + 1][0] if i + 1 < len(out) else 1e9, w[0] + .2 + .055 * len(w[2])), 2)
    return out


def captions(info, tmp):
    official_words(info, tmp)
    if tmp.exists():
        ws = json.loads(tmp.read_text(encoding="utf-8")); tmp.unlink()
        if len(ws) > info.get("duration", 0) * .5: return ws
    ac = info.get("automatic_captions") or {}
    key = "en-orig" if "en-orig" in ac else next((k for k in ac if k == "en" and "tlang=" not in ac[k][0].get("url", "tlang=")), None)
    url = next((t["url"] for t in ac.get(key) or [] if t.get("ext") == "json3"), None)
    if not url: return []
    for wait in (0, 2, 5):
        time.sleep(wait); check()
        try:
            with ydl() as y: return auto_words(json.loads(y.urlopen(url).read()).get("events", []))
        except Exception as e: print("captions:", str(e)[:120])
    return []


def listen_long(say, path, total):
    """No captions: hear the video ourselves. For very long videos only the liveliest parts are transcribed."""
    import numpy as np
    say("Reading the sound...", 14); raw = run([FFMPEG, "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], timeout=1800).stdout
    pcm = np.frombuffer(raw, np.int16); n = len(pcm) // 16000
    if n < 20: return [], []
    rms = np.sqrt((pcm[:n * 16000].reshape(n, 16000).astype(np.float32) ** 2).mean(1)) + 1; base = np.convolve(rms, np.ones(61) / 61, "same"); lively = rms / base
    loud = [(i, i + 1, float(v)) for i, v in enumerate(lively)]; W_, keep = 120, 45 * 60
    if n <= keep: parts = [(0, n)]
    else:
        wins = sorted(((float(np.sort(lively[i:i + W_])[-12:].mean() + .4 * rms[i:i + W_].std() / rms.mean()), i) for i in range(0, n, W_)), reverse=True)[:keep // W_]; parts = []
        for i in sorted(i for _, i in wins):
            if parts and parts[-1][1] >= i - 1: parts[-1] = (parts[-1][0], min(n, i + W_))
            else: parts.append((max(0, i - 8), min(n, i + W_ + 8)))
    words, todo, done = [], sum(b - a for a, b in parts), 0
    with MLOCK:
        quick_model()
        for a, b in parts:
            for k in range(a, b, 300):                      # small pieces, so progress is smooth and Cancel is quick
                e = min(b, k + 300); segs, _ = _fast.transcribe(pcm[k * 16000:e * 16000].astype(np.float32) / 32768, batch_size=8, beam_size=1, word_timestamps=True)
                for s in segs:
                    say(f"Listening... {100 * (done + min(s.end, e - k)) / todo:.0f}%", 15 + 35 * (done + min(s.end, e - k)) / todo); words += [[round(w.start + k, 2), round(w.end + k, 2), w.word.strip()] for w in s.words or [] if w.word.strip()]
                done += e - k
    return words, loud


_fast = None


def stream_urls(info, best):
    """Addresses of the picture and sound, so only the needed seconds are fetched. Segmented streams first: they are made for jumping around."""
    lang = (info.get("language") or "en")[:2]; top = 2160 if best else 1080; out = []
    for kinds in (("m3u8_native", "m3u8"), ("https", "http")):
        fs = [f for f in info.get("formats") or [] if f.get("url") and f.get("protocol") in kinds]
        vs = [f for f in fs if f.get("vcodec") not in (None, "none") and (f.get("height") or 0) <= top and min(f.get("height") or 0, f.get("width") or 9999) >= 200]
        if not vs: continue
        v = max(vs, key=lambda f: (f.get("height") or 0, str(f.get("vcodec")).startswith("avc"), f.get("ext") == "mp4", f.get("tbr") or 0)); a = None
        if v.get("acodec") in (None, "none"):
            au = [f for f in fs if f.get("vcodec") == "none" and f.get("acodec") != "none"] or [f for f in fs if f.get("vcodec") == "none"]
            a = max(au, key=lambda f: ((f.get("language") or lang)[:2] == lang, f.get("language_preference") or 0, "drc" not in str(f.get("format_id")), "high" in str(f.get("format_note")) or str(f.get("format_id")).startswith("234"), str(f.get("acodec")).startswith("mp4a"), f.get("abr") or 0), default=None)
        out.append((v, a))
    return out

def fetch_bytes(f, a, b):
    out = b""
    while a <= b:                       # small ranges are served at full speed
        check(); e = min(b, a + 8_000_000 - 1); last = None
        for wait in (0, 1, 3):
            time.sleep(wait)
            try:
                with urllib.request.urlopen(urllib.request.Request(f["url"], headers={**(f.get("http_headers") or {}), "Range": f"bytes={a}-{e}"}), timeout=25) as r:
                    if r.status != 206: raise OSError("no range support")
                    out += r.read(); break
            except Exception as x: last = x; check()
        else: raise last
        a = e + 1
    return out


def wait_ready(f):
    """Some sites ask for a short wait before the first download. Respect it."""
    while (f.get("available_at") or 0) + .5 > time.time() and f["available_at"] - time.time() < 60: check(); time.sleep(.3)


def index_of(f):
    """The table inside a YouTube file that says which bytes hold which seconds."""
    if "_index" in f: return f["_index"]
    wait_ready(f)
    size = 300_000; d = fetch_bytes(f, 0, size - 1); p = 0; init = None
    while p + 8 <= len(d):
        n, k = int.from_bytes(d[p:p + 4], "big"), d[p + 4:p + 8]
        if k == b"sidx":
            if p + n > len(d): d += fetch_bytes(f, len(d), p + n)
            v = d[p + 8]; q = p + 16; ts = int.from_bytes(d[q:q + 4], "big"); q += 4; wide = 8 if v else 4; t = int.from_bytes(d[q:q + wide], "big"); q += wide; off = int.from_bytes(d[q:q + wide], "big"); q += wide + 2; cnt = int.from_bytes(d[q:q + 2], "big"); q += 2; at, segs = p + n + off, []
            for _ in range(cnt):
                z, dur = int.from_bytes(d[q:q + 4], "big") & 0x7FFFFFFF, int.from_bytes(d[q + 4:q + 8], "big"); segs.append((t / ts, (t + dur) / ts, at, at + z - 1)); at += z; t += dur; q += 12
            f["_index"] = (d[:p], segs); return f["_index"]
        if n < 8 or k not in (b"ftyp", b"moov", b"styp", b"free"): break
        p += n
        if p > len(d): d += fetch_bytes(f, len(d), p + 200_000)
    raise OSError("no index")


def quick_piece(streams, a, b, out):
    """Fetch only the bytes for these seconds. Much faster than letting the site stream them."""
    cmd, tmp = [FFMPEG, "-v", "error", "-y"], []
    try:
        for k, f in enumerate(streams):
            init, segs = index_of(f); need = [s for s in segs if s[1] > a and s[0] < b]
            if not need: return False
            t = out.with_name(f"part{k}.mp4"); tmp.append(t); t.write_bytes(init + fetch_bytes(f, need[0][2], need[-1][3])); cmd += ["-ss", f"{max(0, a - need[0][0]):.3f}", "-i", t]
        r = run([*cmd, "-t", f"{b - a:.2f}", "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart", out])
        return r.returncode == 0 and abs(probe(out)["dur"] - (b - a)) < 3
    except Stopped: raise
    except Exception as e: print("quick piece:", str(e)[:160]); return False
    finally:
        for t in tmp: t.unlink(missing_ok=True)


def get_piece(src, a, b, out):
    if src.get("file"):
        enc = ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "17", "-b:v", "0"] if NVENC else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17"]
        r = run([FFMPEG, "-v", "error", "-y", "-ss", f"{a:.2f}", "-i", src["file"], "-t", f"{b - a:.2f}", "-map", "0:v:0", "-map", "0:a:0?", "-vf", "format=yuv420p", *enc, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], timeout=900); return r.returncode == 0
    for pair in src.get("streams") or []:
        web = pair[0].get("protocol") in ("https", "http")
        if web and pair[1] and quick_piece(pair, a, b, out): return True
        cmd = [FFMPEG, "-v", "error", "-y"]
        for f in pair:
            if f: wait_ready(f); cmd += ["-rw_timeout", "25000000", "-headers", "".join(f"{k}: {v}\r\n" for k, v in (f.get("http_headers") or {}).items()), "-ss", f"{a:.2f}", "-i", f["url"]]
        r = run([*cmd, "-t", f"{b - a:.2f}", "-map", "0:v:0", "-map", "1:a:0" if pair[1] else "0:a:0?", "-c", "copy", "-movflags", "+faststart", out], timeout=300)
        try:
            if r.returncode == 0 and out.exists() and probe(out)["dur"] > (b - a) * .7: return True
        except Oops: pass
        print("piece:", r.stderr[-200:])
    if src.get("url"):
        run([Path(sys.executable).with_name("python.exe"), "-m", "yt_dlp", "-q", "--no-warnings", "-S", f"res:{2160 if src.get('best') else 1080},vcodec:h264", "--merge-output-format", "mp4", "--force-overwrites", "--download-sections", f"*{a:.2f}-{b:.2f}", "-o", str(out.with_suffix(".%(ext)s")), "--", src["url"]], timeout=500)
    return out.exists()


def make_clips(say, q):
    """Long video in, many short clips out. Results appear one by one while the rest are prepared."""
    global NVENC
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import clips as brain
    count = max(1, min(30, int(q.get("count", 10)))); best = bool(q.get("best")); SETS.mkdir(parents=True, exist_ok=True); bars = {}
    set_id = hashlib.sha1(json.dumps([q.get(k) for k in ("url", "file", "count", "length", "style", "topic", "best")]).encode() + os.urandom(4)).hexdigest()[:12]; tmp = CACHE / f"r{int(time.time() * 1000)}"; tmp.mkdir(parents=True); replay, chapters, words, loud = None, [], [], None
    try:
        if q.get("file"):
            path = next(sdir(q["file"]).glob("mine.*"), None)
            if not path: raise Oops("That file is gone. Upload it again.")
            p = probe(path); total = p["dur"]; src = dict(file=path); name, chan, url = q.get("name") or "My video", "My file", f"file:{q['file']}"
        else:
            url = check_url(q.get("url", "").strip()); say("Opening the video...", 3); arch = re.match(r"https://archive\.org/details/([^/?#]+)", url)
            if arch: direct, total, name = archive_file(urllib.parse.unquote(arch[1])); chan = "Internet Archive"; src = dict(streams=[(dict(url=direct, protocol="https"), None)]); audio_url = direct
            else:
                try: info = ydl(noplaylist=True).extract_info(url, download=False)
                except Exception as e: check(); raise Oops("This link could not be opened. It may be private, removed or not supported.") from e
                if info.get("_type") == "playlist": info = next((e for e in info.get("entries") or [] if e), info)
                if info.get("live_status") == "is_live": raise Oops("This stream is still live. Try again when it has ended.")
                total = float(info.get("duration") or 0); name, chan = info.get("title") or "Video", info.get("channel") or info.get("uploader") or ""; src = dict(url=url, streams=stream_urls(info, best), best=best); audio_url = None
                say("Reading what is said...", 8); words = captions(info, tmp / "w.json"); replay = [(h["start_time"], h["end_time"], h["value"]) for h in info.get("heatmap") or []] or None; chapters = [c["start_time"] for c in info.get("chapters") or []]
        if total < 60: raise Oops("This video is under a minute long. Open it in Video instead.")
        if len(words) < total * .25:
            if src.get("file"): audio = src["file"]
            elif audio_url: audio = audio_url
            else: audio, _ = download(say, url, tmp / "sound", ["+size"], None, "Getting the sound", 9, 14, "ba[abr>=40]/ba/b", (".m4a", ".webm", ".mp4", ".opus", ".mp3", ".mkv", ".ogg"))
            words, loud = listen_long(say, audio, total)
        say("Choosing the best parts...", 50); found = brain.find(words, total, count, q.get("length", "auto"), q.get("style", "any"), q.get("topic", ""), replay, loud, chapters) if words else []
        if len(found) < min(3, count) and (loud or replay):            # little talking: use the biggest reactions
            L = brain.LENGTHS.get(q.get("length"), brain.LENGTHS["auto"])[2]
            for s, e, v in sorted(loud or replay, key=lambda x: -x[2]):
                a = max(0, (s + e) / 2 - L * .6); a, b = min(a, max(0, total - L)), min(total, min(a, max(0, total - L)) + L)
                if all(min(b, f["b"]) - max(a, f["a"]) < 0 for f in found): found.append(dict(a=a, b=b, text="", score=70, why=["Big reaction" if loud else "Most replayed part"], title=name[:60]))
                if len(found) >= count: break
        if not found: raise Oops("No good clips were found. Try another length, style or topic.")
        S_ = dict(id=set_id, title=name, channel=chan, url="" if q.get("file") else url, total=total, at=time.time(), clips=[dict(n=i, status="waiting", start=0, end=0, **f) for i, f in enumerate(found)])
        lock, block, done = threading.Lock(), threading.Lock(), [0]; path_ = SETS / f"{set_id}.json"
        def share(step=None):
            with lock: path_.write_text(json.dumps(S_), encoding="utf-8")
            say(step or f"{sum(c['status'] == 'ready' for c in S_['clips'])} of {len(S_['clips'])} clips ready", 52 + 47 * done[0] / (2 * len(S_["clips"])), S_)
        def shared_band(p, dur):            # black bars are the same in the whole video
            with block:
                if "b" not in bars: bars["b"] = black_bars(p, dur)
            return bars["b"]
        def fetch(c):
            c["status"] = "video"; share(); a0, b0 = max(0, c["a"] - 4), min(total, c["b"] + 8); sid = hashlib.sha1(f"{url}|clip|{a0}|{b0}|{best}".encode()).hexdigest()[:12]; d = CACHE / sid; d.mkdir(parents=True, exist_ok=True)
            if not (d / "meta.json").exists():
                if not get_piece(src, a0, b0, d / "full.mp4"): shutil.rmtree(d, ignore_errors=True); raise Oops("not downloaded")
                p = probe(d / "full.mp4"); make_proxy(d / "full.mp4", d / "proxy.mp4", p); pp = probe(d / "proxy.mp4")
                save_meta(dict(id=sid, url=url, offset=a0, hq="full.mp4", title=name, channel=chan, w=p["w"], h=p["h"], fps=p["fps"], dur=pp["dur"], audio=pp["audio"], band=shared_band(d / "proxy.mp4", pp["dur"])))
            c["sid"] = sid; return c
        def hear(c):
            c["status"] = "listening"; share(); m = meta(c["sid"]); ws = words_of(lambda *a, **k: check(), m, True); a, b = c["a"] - m["offset"], c["b"] - m["offset"]
            if ws and c["text"]:
                a, b = brain.align(ws, c["text"], a, b, 3); said = " ".join(w[2] for w in ws if w[0] >= a - .05 and w[0] < b - .06 and w[1] <= b + .03)
                if said: c["text"], c["title"] = said, brain.title(said); c["score"], c["why"] = brain.rescore(c["score"], said, c["why"]); c["risky"] = bool(brain.RISKY.search(said))
            c["start"], c["end"] = round(max(0, a), 2), round(min(m["dur"], b), 2); run([FFMPEG, "-v", "error", "-y", "-ss", c["start"] + min(2, (c["end"] - c["start"]) / 3), "-i", sdir(m["id"]) / "proxy.mp4", "-frames:v", "1", "-vf", "scale=480:-2", sdir(m["id"]) / "thumb.jpg"])
            c["thumb"] = f"/media/{m['id']}/thumb.jpg"; c["quality"] = m["h"]; c["status"] = "ready"
        share("Getting the clips...")
        with ThreadPoolExecutor(4) as pool:
            fs = {pool.submit(carry(fetch), c): c for c in S_["clips"]}
            for f in as_completed(fs):
                c = fs[f]; check(); done[0] += 1
                try: f.result(); hear(c)
                except Stopped: raise
                except Exception as e: check(); print("clip failed:", str(e)[:200]); c["status"] = "failed"
                done[0] += 1; share()
        if not any(c["status"] == "ready" for c in S_["clips"]): raise Oops("The clips could not be downloaded. YouTube may be busy. Try again in a minute.")
        return S_
    finally: shutil.rmtree(tmp, ignore_errors=True)


def old_sets():
    out = []
    for f in sorted(SETS.glob("*.json"), key=lambda f: -f.stat().st_mtime)[:12] if SETS.exists() else []:
        try: s = json.loads(f.read_text(encoding="utf-8"))
        except ValueError: continue
        s["clips"] = [c for c in s["clips"] if c["status"] == "ready" and (CACHE / c["sid"] / "meta.json").exists()]
        if s["clips"]: out.append(s)
    return dict(sets=out)


# ---------------------------------------------------------------- words on screen
def ideas(q):
    text, topic, feel = q.get("text", ""), q.get("topic", "any"), q.get("feel") or feelings(q.get("text", "")); seen = set(q.get("seen") or [])
    stop = set("the and you that this what have with for not are was were but they when your from just would could about there them then than been will dont it's i'm that's don't you're after before".split()); said = {w for w in re.findall(r"[a-z']{4,}", text.lower())} - stop
    scored = []
    for it in IDEAS:
        if topic != "any" and topic not in it["topics"]: continue
        s = random.random() * 1.6 + 2.2 * len(set(feel) & set(it["feel"])) - (6 if it["hook"] in seen else 0) + 2.5 * min(2, len(said & set(re.findall(r"[a-z']{4,}", (it["hook"] + " " + it["caption"]).lower()))))
        scored.append((s, it))
    scored.sort(key=lambda x: -x[0]); pov, picks, used = q.get("pov", "mix"), [], {"men": 0, "women": 0, "": 0}
    for _, it in scored:
        p = it["pov"]
        if pov in ("men", "women") and p not in (pov, ""): continue
        if pov == "anyone" and p: continue
        if pov == "mix" and p and used[p] > min(used["men"], used["women"]): continue      # keep both sides balanced
        used[p] += 1; picks.append(dict(hook=it["hook"], caption=it["caption"], pov=p))
        if len(picks) == 8: break
    return dict(ideas=picks, feel=feel)


def grammar(q):
    r = grammar_pass(q)                 # a second look catches mistakes the first fix reveals
    if r["notes"]:
        r2 = grammar_pass(dict(text=r["text"]))
        if r2["notes"]: r = dict(text=r2["text"], notes=r["notes"] + r2["notes"])
    return r


def grammar_pass(q):
    text = q.get("text", "")[:1500]
    if not text.strip(): return dict(text=text, notes=[])
    caps = text.isupper(); src = text.lower() if caps else text
    if caps: src = re.sub(r"\bi\b", "I", src[:1].upper() + src[1:])
    data = urllib.parse.urlencode({"text": src, "language": "en-US", "level": "picky"}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request("https://api.languagetool.org/v2/check", data, {"User-Agent": "local reel maker"}), timeout=15) as r: ms = json.load(r)["matches"]
    except Exception as e: raise Oops("The grammar checker did not answer. Check your internet and try again.") from e
    skip = ("UPPERCASE_SENTENCE_START", "PUNCTUATION_PARAGRAPH_END", "SENTENCE_WHITESPACE", "EN_QUOTES", "WHITESPACE_RULE", "TYPOGRAPHY")
    ms = [x for x in ms if x["rule"]["id"] not in skip and x["rule"]["category"]["id"] not in ("TYPOGRAPHY",) and not (caps and x["rule"]["category"]["id"] == "CASING")]
    notes, fixed = [], src
    for x in sorted(ms, key=lambda x: -x["offset"]):
        rep = [r["value"] for r in x["replacements"][:1]]; bad = src[x["offset"]:x["offset"] + x["length"]]; notes.insert(0, dict(bad=bad, better=rep[0] if rep else "", why=x["shortMessage"] or x["message"]))
        if rep: fixed = fixed[:x["offset"]] + rep[0] + fixed[x["offset"] + x["length"]:]
    return dict(text=(fixed.upper() if caps else fixed) if notes else text, notes=notes)


# ---------------------------------------------------------------- export
def has_nvenc():
    r = run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.1", "-c:v", "h264_nvenc", "-f", "null", "-"]); return r.returncode == 0


NVENC = None


def png(data, path):
    if not str(data).startswith("data:image/png;base64,"): raise Oops("The design could not be prepared. Reload the page.")
    path.write_bytes(base64.b64decode(data.split(",", 1)[1])); return path


def render(say, q):
    global NVENC
    m = meta(q["id"]); a, b = float(q["start"]), float(q["end"]); dur = b - a
    if not .5 <= dur <= 180: raise Oops("A reel must be between half a second and 3 minutes long.")
    src = ensure_full(say, m); p = probe(src); say("Building your reel...", 62)
    vx, vy, vw, vh = [int(round(float(v) / 2) * 2) for v in q["box"]]
    if not (0 <= vx < W and 0 <= vy < H and 16 <= vw <= W - vx and 16 <= vh <= H - vy): raise Oops("The video is outside the frame. Move it back in Style.")
    bx, by, bw, bh = [float(v) for v in q["band"]]; zoom, cy = max(1.0, min(4.0, float(q.get("zoom", 1)))), min(1, max(0, float(q.get("cy", .5))))
    SW, SH = p["w"], p["h"]; ar = vw / vh
    cw = min(bw * SW, bh * SH * ar) / zoom; ch = cw / ar
    def pos(c): return min(max(bx * SW + c * bw * SW - cw / 2, bx * SW), (bx + bw) * SW - cw)
    y = min(max(by * SH + cy * bh * SH - ch / 2, by * SH), (by + bh) * SH - ch)
    sh = sorted([(max(0, float(s["t"]) - a), pos(float(s["cx"]))) for s in q.get("shots") or [] if float(s["t"]) < b]) or [(0, pos(float(q.get("cx", .5))))]
    x = f"{sh[-1][1]:.2f}"
    for i in range(len(sh) - 2, -1, -1): x = f"if(lt(t,{sh[i + 1][0] - .5 / p['fps']:.3f}),{sh[i][1]:.2f},{x})"
    tmp = CACHE / f"r{int(time.time() * 1000)}"; tmp.mkdir(parents=True)
    try:
        fps = min(p["fps"], 60)
        args = [FFMPEG, "-v", "error", "-y", "-progress", "pipe:1", "-ss", f"{a:.3f}", "-t", f"{dur:.3f}", "-i", src, "-loop", "1", "-framerate", f"{fps:.3f}", "-i", png(q["under"], tmp / "u.png"), "-i", png(q["over"], tmp / "o.png")]
        n = 3; fc = [f"[0:v]setpts=PTS-STARTPTS,split=2[s0][s1]" if q.get("blur") else "[0:v]setpts=PTS-STARTPTS[s0]"]
        fc.append(f"[s0]crop={cw:.2f}:{ch:.2f}:x='{x}':y={y:.2f},scale={vw}:{vh}:flags=lanczos,setsar=1[{'v0' if q.get('mask') else 'v'}]")
        if q.get("mask"):       # rounded corners
            args += ["-loop", "1", "-framerate", f"{fps:.3f}", "-i", png(q["mask"], tmp / "m.png")]; fc.append(f"[{n}:v]scale={vw}:{vh},format=gray[mk];[v0][mk]alphamerge=shortest=1[v]"); n += 1
        if q.get("blur"):
            gw = min(bw * SW, bh * SH * 9 / 16); gh = gw * 16 / 9
            fc.append(f"[s1]crop={gw:.0f}:{gh:.0f}:{(bx + bw / 2) * SW - gw / 2:.0f}:{(by + bh / 2) * SH - gh / 2:.0f},scale=216:384,boxblur=10:2,scale={W}:{H}:flags=bicubic,eq=brightness=-0.16,setsar=1[bl]"); fc.append("[bl][1:v]overlay=0:0:shortest=1[bg]")
        else: fc.append("[1:v]null[bg]")
        fc.append(f"[bg][v]overlay={vx}:{vy}:shortest=1[c]"); fc.append("[c][2:v]overlay=0:0[k0]")
        for i, s in enumerate((q.get("subs") or [])[:120]):
            args += ["-i", png(s["png"], tmp / f"s{i}.png")]; fc.append(f"[k{i}][{n}:v]overlay=0:0:enable='gte(t,{max(0, float(s['s']) - a):.3f})*lt(t,{float(s['e']) - a:.3f})'[k{i + 1}]"); n += 1
        last = f"k{min(len(q.get('subs') or []), 120)}"; fc.append(f"[{last}]fps={fps:.3f},format=yuv420p[out]")
        au = q.get("audio") or {}; fade = f"afade=t=in:d=0.03,afade=t=out:st={max(0, dur - .2):.3f}:d=0.2"; tracks = []
        if p["audio"] and au.get("mode") != "mute":
            fc.append(f"[0:a]aresample=48000,asetpts=PTS-STARTPTS,apad=pad_dur=4,loudnorm=I=-14:TP=-1.5:LRA=11,volume={min(2, max(0, float(au.get('vol', 1)))):.2f},aresample=48000[a0]"); tracks.append("[a0]")
        if au.get("music") and re.fullmatch(r"[0-9a-f]{12}\.\w{2,4}", au["music"]) and (CACHE / "music" / au["music"]).exists():
            args += ["-stream_loop", "-1", "-i", CACHE / "music" / au["music"]]; fc.append(f"[{n}:a]aresample=48000,volume={min(2, max(0, float(au.get('musicVol', .4)))):.2f}[a1]"); tracks.append("[a1]"); n += 1
        if not tracks: args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]; fc.append(f"[{n}:a]anull[am]")
        elif len(tracks) == 2: fc.append("[a0][a1]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.9:level=false[am]")
        else: fc.append(f"{tracks[0]}anull[am]")
        fc.append(f"[am]{fade}[aud]")
        if NVENC is None: NVENC = has_nvenc()
        enc = ["-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "17", "-b:v", "0", "-maxrate", "25M", "-bufsize", "50M"] if NVENC else ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-maxrate", "25M", "-bufsize", "50M"]
        OUT.mkdir(exist_ok=True); name = re.sub(r"[^\w\- ]", "", q.get("name") or "reel").strip()[:60] or "reel"; out = OUT / f"{name}.mp4"; k = 2
        while out.exists(): out = OUT / f"{name} {k}.mp4"; k += 1
        args += ["-filter_complex", ";".join(fc), "-map", "[out]", "-map", "[aud]", "-t", f"{dur:.3f}", *enc, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp / "out.mp4"]
        pr = subprocess.Popen([str(z) for z in args], stdout=subprocess.PIPE, stderr=open(tmp / "err.txt", "wb"), stdin=subprocess.DEVNULL, creationflags=NOWIN, text=True)
        track(pr)
        for line in pr.stdout:
            if line.startswith("out_time_ms=") and line[12:].strip().lstrip("-").isdigit(): f = min(1, max(0, int(line[12:]) / 1e6 / dur)); say(f"Building your reel... {100 * f:.0f}%", 62 + 36 * f)
        bad = pr.wait(); track(pr, False); check()
        if bad: print((tmp / "err.txt").read_text(errors="replace")[-1500:]); raise Oops("The reel could not be built. Try another template or a slightly different part of the video.")
        shutil.move(tmp / "out.mp4", out)
        if q.get("caption"): out.with_suffix(".txt").write_text(q["caption"], encoding="utf-8")
        return dict(file=out.name, url="/reels/" + urllib.parse.quote(out.name), size=out.stat().st_size, dur=probe(out)["dur"], enlarge=round(vh / ch, 2))
    finally: shutil.rmtree(tmp, ignore_errors=True)


PAGES = {"youtube": "https://www.youtube.com/upload", "instagram": "https://www.instagram.com/", "tiktok": "https://www.tiktok.com/tiktokstudio/upload", "x": "https://x.com/intent/post"}


def goto(q):
    """Open the platform's own upload page in the normal browser, and show the finished file ready to drag in."""
    page = PAGES.get(q.get("to"))
    if not page: raise Oops("Pick a platform.")
    if q.get("file"):
        f = (OUT / q["file"]).resolve()
        if f.parent != OUT.resolve() or not f.is_file(): raise Oops("That reel is gone. Create it again.")
        subprocess.Popen(["explorer", "/select,", str(f)])
    if q["to"] == "x" and q.get("text"): page += "?" + urllib.parse.urlencode({"text": q["text"][:280]})
    webbrowser.open(page); return dict(ok=True)


def reels():
    fs = sorted(OUT.glob("*.mp4"), key=lambda f: -f.stat().st_mtime) if OUT.exists() else []
    return dict(items=[dict(file=f.name, url="/reels/" + urllib.parse.quote(f.name), size=f.stat().st_size, caption=f.with_suffix(".txt").read_text(encoding="utf-8") if f.with_suffix(".txt").exists() else "") for f in fs[:60]])


def update_downloader(say):
    say("Updating the video downloader...", 20); exe = str(Path(sys.executable).with_name("python.exe"))
    r = run([exe, "-m", "pip", "install", "-U", "yt-dlp"], timeout=300)
    if r.returncode: raise Oops("The update did not work. Check your internet and try again.")
    return dict(note="Updated. Close Reel Maker and open it again to use the new version.")


def status():
    try: urllib.request.urlopen(urllib.request.Request("https://www.youtube.com/generate_204", headers={"User-Agent": "Mozilla/5.0"}), timeout=6); on = True
    except Exception: on = False
    return dict(online=on, folder=str(OUT))


def warm_up():
    """Get slow things ready in the background, so the first video opens faster."""
    global NVENC
    NVENC = has_nvenc()
    with MLOCK: quick_model()


def clean_cache():
    for f in SETS.glob("*.json") if SETS.exists() else []:
        if time.time() - f.stat().st_mtime > 7 * 86400: f.unlink(missing_ok=True)
    for d in CACHE.iterdir() if CACHE.exists() else []:
        if d.is_dir() and re.fullmatch(r"[0-9a-f]{12}|r\d{13}", d.name) and time.time() - d.stat().st_mtime > 7 * 86400: shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- web server
class App(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass

    def safe_host(self): return (self.headers.get("Host") or "") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def send(self, obj, code=200):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)

    def file(self, base, rel, download=False):
        p = (base / urllib.parse.unquote(rel)).resolve()
        if not p.is_relative_to(base.resolve()) or not p.is_file(): return self.send(dict(error="Not found"), 404)
        size, a, b, code = p.stat().st_size, 0, None, 200
        r = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if r and (r[1] or r[2]):
            a, b = (int(r[1]), int(r[2]) if r[2] else size - 1) if r[1] else (max(0, size - int(r[2])), size - 1); code = 206
            if a >= size: self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.send_header("Content-Length", "0"); self.end_headers(); return
        b = min(size - 1, b if b is not None else size - 1)
        self.send_response(code); self.send_header("Content-Type", MIME.get(p.suffix.lower(), "application/octet-stream")); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(max(0, b - a + 1)))
        self.send_header("Cache-Control", "no-cache")
        if code == 206: self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        if download: self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(p.name))
        self.end_headers()
        with open(p, "rb") as f:
            f.seek(a); left = b - a + 1
            while left > 0:
                c = f.read(min(262144, left))
                if not c: break
                self.wfile.write(c); left -= len(c)

    def do_GET(self):
        global last_ping
        if not self.safe_host(): return self.send(dict(error="Not allowed"), 403)
        u = urllib.parse.urlparse(self.path); q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}; path = u.path
        try:
            if path == "/api/ping": last_ping = time.time(); return self.send(dict(app="reel-maker"))
            if path == "/api/status": return self.send(status())
            if path == "/api/job": j = JOBS.get(q.get("id")); return self.send(j or dict(state="error", error="That task is gone. Try again."))
            if path == "/api/reels": return self.send(reels())
            if path == "/api/trends": import trends; return self.send(trends.board(ydl, is_english, IDEAS, q.get("mode")))
            if path == "/api/sets": return self.send(old_sets())
            if path.startswith("/media/"): return self.file(CACHE, path[7:])
            if path.startswith("/reels/"): return self.file(OUT, path[7:], "download" in q)
            return self.file(STATIC, "index.html" if path == "/" else path.lstrip("/"))
        except (ConnectionError, TimeoutError): pass
        except Oops as e: self.send(dict(error=str(e)), 400)

    def do_POST(self):
        global last_ping
        if not self.safe_host() or self.headers.get("X-Reel-Maker") != "1": self.close_connection = True; return self.send(dict(error="Not allowed"), 403)
        last_ping = time.time(); u = urllib.parse.urlparse(self.path); n = int(self.headers.get("Content-Length") or 0)
        try:
            if u.path in ("/api/upload", "/api/music"):
                name = urllib.parse.parse_qs(u.query).get("name", ["video.mp4"])[0]; ext = Path(name).suffix.lower(); music = u.path.endswith("music")
                if ext not in ((".mp3", ".wav", ".m4a", ".aac", ".ogg") if music else (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi")): self.close_connection = True; raise Oops("That file type is not supported.")
                sid = hashlib.sha1(os.urandom(16)).hexdigest()[:12]; d = CACHE / ("music" if music else sid); d.mkdir(parents=True, exist_ok=True); f = d / (f"{sid}{ext}" if music else f"mine{ext}"); left = n
                with open(f, "wb") as o:
                    while left > 0:
                        c = self.rfile.read(min(1 << 20, left))
                        if not c: raise ConnectionError
                        o.write(c); left -= len(c)
                return self.send(dict(music=f.name, name=name) if music else dict(file=sid, name=Path(name).stem) if "long=1" in u.query else start_job(load_upload, f, name))
            if n > 80_000_000: self.close_connection = True; raise Oops("That is too much data.")
            q = json.loads(self.rfile.read(n) or b"{}")
            jobs = {"/api/load": load, "/api/analyze": analyze, "/api/shots": shots, "/api/render": render, "/api/clips": make_clips}
            if u.path in jobs: return self.send(start_job(jobs[u.path], q))
            if u.path == "/api/post": import trends; return self.send(trends.post(ydl, is_english, IDEAS, feelings, q))
            if u.path == "/api/goto": return self.send(goto(q))
            if u.path == "/api/cancel": return self.send(cancel(q.get("id")))
            if u.path == "/api/search": return self.send(search(q))
            if u.path == "/api/ideas": return self.send(ideas(q))
            if u.path == "/api/grammar": return self.send(grammar(q))
            if u.path == "/api/update": return self.send(start_job(update_downloader))
            if u.path == "/api/folder": OUT.mkdir(exist_ok=True); os.startfile(OUT); return self.send(dict(ok=True))
            self.send(dict(error="Not found"), 404)
        except (ConnectionError, TimeoutError): pass
        except Oops as e: self.send(dict(error=str(e)), 400)
        except Exception as e: traceback.print_exc(); self.send(dict(error=f"Something went wrong: {str(e)[:200]}"), 500)


def open_window():
    url = f"http://127.0.0.1:{PORT}/"
    for exe in (Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe", Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe"):
        if exe.exists(): subprocess.Popen([str(exe), f"--app={url}", "--window-size=1440,920"]); return
    webbrowser.open(url)


def watchdog(srv):
    while True:         # close by itself a few minutes after the window is closed
        time.sleep(15)
        if time.time() - last_ping > 300 and not any(j["state"] == "running" for j in list(JOBS.values())): srv.shutdown(); return


def main():
    show = "--no-window" not in sys.argv
    if sys.stdout is None or sys.stderr is None or "pythonw" in sys.executable.lower():
        CACHE.mkdir(exist_ok=True); sys.stdout = sys.stderr = open(CACHE / "log.txt", "a", encoding="utf-8", buffering=1)
    try:
        if get_json(f"http://127.0.0.1:{PORT}/api/ping", 2).get("app") == "reel-maker":
            if show: open_window()
            return
    except Exception: pass
    CACHE.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True); clean_cache(); threading.Thread(target=warm_up, daemon=True).start()
    ThreadingHTTPServer.allow_reuse_address = False; ThreadingHTTPServer.handle_error = lambda self, req, addr: None if isinstance(sys.exc_info()[1], OSError) else traceback.print_exc()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), App); srv.daemon_threads = True
    if show: open_window()
    threading.Thread(target=watchdog, args=(srv,), daemon=True).start(); print(f"Reel Maker is running at http://127.0.0.1:{PORT}/", flush=True); srv.serve_forever()


if __name__ == "__main__": main()

"""What is trending right now, what to make from it, and the caption, title, description and hashtags to post with it.
Live sources: YouTube's most watched videos of the last 7 days, and Google's trending searches in the US.
"""
import base64, collections, datetime, html, json, random, re, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

YEAR = datetime.date.today().year
WEEK = {
    "reel": [("Movies", f"official trailer {YEAR}", 0), ("Movies", "movie clip official", 0), ("TV shows", "official clip new series", 0), ("TV shows", "Saturday Night Live", 0), ("TV shows", "Netflix official trailer", 0), ("Viral", "funniest moments this week", 0), ("Viral", "caught on camera funny", 0), ("Talk shows", "Tonight Show Jimmy Fallon", 0)],
    "clip": [("Podcasts", "Theo Von podcast", 2), ("Podcasts", "Joe Rogan Experience", 2), ("Podcasts", "Diary of a CEO", 2), ("Comedy", "Kill Tony full episode", 2), ("Comedy", "stand up comedy full special", 2), ("Interviews", "full interview actor", 2), ("Podcasts", "Good Hang Amy Poehler OR SmartLess OR New Heights", 2), ("Streams", "Kai Cenat full stream", 2)],
}
NOT_EN = re.compile(r"\b(yang|aku|kamu|nya|dan|untuk|dengan|jangan|bikin|ngopenk|ujung|gua|gue|dari|pra|com|que|para|una|los|las|del|por|mas|como|não|uma|filme|película|pelicula|der|die|das|und|ist|le|les|des|une|est|et|bir|ve|nhạc|phim|curhat|yogi|ka|ke|ki|hai|bhai|jailer|allu|prabhas|pushpa|ntr|vijay|rajinikanth|salman|aamir|shah rukh|prime video india|knight riders|pvr|inox|nbk|kapoor|khan|kumar|singh|sharma|krrish|golmaal|kajal|manchu|pranit|meera|pearle|rakesh|roshan|dhairya|tirta|corbuzier|penitencia|lakh|crore|desi|stand-?up comedy \| crowd)\b", re.I)
SPAM = set("shorts short fyp foryou foryoupage viral trending tiktok reels reel youtube youtubeshorts video videos ytshorts explore viralvideo usa new like subscribe edit capcut".split())
_cache = {}


def cached(key, hours, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < hours * 3600: return hit[1]
    v = fn()
    if v: _cache[key] = (time.time(), v)
    return v


def week_search(ydl, is_english, query, dur=0, n=20):
    """Most viewed uploads of the last 7 days."""
    f = bytes([8, 3, 16, 1]) + (bytes([24, dur]) if dur else b""); sp = base64.b64encode(bytes([8, 3, 18, len(f)]) + f).decode()
    url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": query, "sp": sp, "gl": "US", "hl": "en"})
    try: es = ydl(extract_flat=True, playlistend=n).extract_info(url, download=False).get("entries") or []
    except Exception as e: print("trend search:", str(e)[:120]); return []
    return [dict(url=f"https://www.youtube.com/watch?v={e['id']}", title=e.get("title") or "", channel=e.get("channel") or "", dur=e["duration"], views=e.get("view_count") or 0, thumb=f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg")
            for e in es if e and e.get("duration") and e.get("view_count") and is_english(e) and not NOT_EN.search(f"{e.get('title')} {e.get('channel')}")]


def google():
    req = urllib.request.Request("https://trends.google.com/trending/rss?geo=US", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r: x = r.read().decode("utf-8", "replace")
    out = []
    for it in re.findall(r"<item>(.*?)</item>", x, re.S):
        g = lambda t: html.unescape((re.search(rf"<{t}>(.*?)</{t}>", it, re.S) or [0, ""])[1]).strip(); out.append(dict(word=g("title"), traffic=g("ht:approx_traffic"), news=g("ht:news_item_title")))
    out.sort(key=lambda t: -int(re.sub(r"\D", "", t["traffic"]) or 0)); return [t for t in out if not re.search(r"schedule|prediction|\bvs\b|score|lottery|weather", t["word"], re.I)][:14]


def season(d=None):
    """What people have on their mind today."""
    d = d or datetime.date.today(); md = (d.month, d.day)
    for a, b, name, topics, words in [((12, 27), (12, 31), "New Year's", ["holidays", "gym", "friends"], "new year|party|resolution"), ((1, 1), (1, 20), "New Year's resolutions", ["gym", "money", "work"], "gym|diet|january|year"), ((2, 5), (2, 14), "Valentine's Day", ["dating"], "date|gift|love|anniversary"), ((3, 10), (3, 17), "St. Patrick's Day", ["friends", "food"], "drink|party"), ((4, 1), (4, 15), "tax season", ["money", "work"], "money|bank|bill"),
                                      ((5, 5), (5, 12), "Mother's Day", ["family"], "mom"), ((6, 10), (6, 21), "Father's Day", ["family"], "dad"), ((7, 1), (7, 4), "the Fourth of July", ["friends", "food", "family"], "grill|party"), ((8, 10), (9, 5), "back to school", ["school"], "school|class|exam"), ((10, 15), (10, 31), "Halloween", ["friends", "social"], "party|costume"), ((11, 18), (11, 28), "Thanksgiving", ["family", "food"], "family|food|dinner"), ((12, 10), (12, 26), "Christmas", ["holidays", "family", "money", "food"], "christmas|gift|family|dinner|holiday")]:
        if a <= md <= b: return dict(name=name, topics=topics, words=words)
    return [dict(name="Monday", topics=["work", "sleep"], words="meeting|boss|monday"), dict(name="the workweek", topics=["work", "money"], words="work|email"), dict(name="midweek", topics=["work", "dating"], words="work"), dict(name="almost Friday", topics=["work", "friends"], words="weekend|plans"), dict(name="Friday", topics=["friends", "money", "food"], words="weekend|payday|party"), dict(name="the weekend", topics=["friends", "dating", "food"], words="party|date"), dict(name="Sunday", topics=["sleep", "home", "family"], words="sleep|nap")][d.weekday()]


def board(ydl, is_english, ideas, mode):
    """Everything for the suggestions panel."""
    mode = "clip" if mode == "clip" else "reel"
    def videos():
        with ThreadPoolExecutor(4) as x: rows = list(x.map(lambda w: [dict(v, kind=w[0]) for v in week_search(ydl, is_english, w[1], w[2])], WEEK[mode]))
        seen, ch, out = set(), collections.Counter(), []
        for v in sorted((v for r in rows for v in r), key=lambda v: -v["views"]):
            if v["url"] in seen or ch[v["channel"]] >= 2 or (mode == "clip" and v["dur"] < 1200) or (mode == "reel" and not 15 <= v["dur"] <= 900): continue
            seen.add(v["url"]); ch[v["channel"]] += 1; out.append(v)
        return out[:18]
    vids = cached("v" + mode, 2, videos) or []; now = season()
    try: words = cached("google", 1, google) or []
    except Exception as e: print("google trends:", str(e)[:100]); words = []
    pool = [i for i in ideas if set(i["topics"]) & set(now["topics"])]; hot = [i for i in pool if re.search(now["words"], i["hook"] + i["caption"], re.I)] or pool or ideas
    if now["name"] != "Christmas": hot = [i for i in hot if "christmas" not in i["hook"].lower() or now["name"] == "New Year's"] or pool
    random.shuffle(hot); out = []
    for k, v in enumerate(vids):
        i = hot[k % len(hot)]; hit = next((w["word"] for w in words if len(w["word"]) > 4 and w["word"].lower() in v["title"].lower()), "")
        why = [f"{short(v['views'])} views this week"] + (["People are searching for it now"] if hit else []) + ([f"Text idea for {now['name']}"] if mode == "reel" else [f"{round(v['dur'] / 60)} minutes to clip"])
        out.append(dict(v, hook=i["hook"], caption=i["caption"], why=why))
    out.sort(key=lambda v: -(v["views"] * (3 if any("searching" in w for w in v["why"]) else 1)))
    return dict(videos=out, words=words, season=now["name"], at=time.strftime("%I:%M %p").lstrip("0"))


def short(n): return f"{n / 1e6:.1f}M".replace(".0M", "M") if n >= 1e6 else f"{round(n / 1e3)}K" if n >= 1e3 else str(n)


# ---------------------------------------------------------------- captions, titles, hashtags
TAGS = {"movies": ["movies", "movieclips", "film", "cinema"], "tv": ["tvshows", "tvseries", "tvclips"], "podcast": ["podcast", "podcastclips", "interview"], "comedy": ["comedy", "funny", "humor"], "dating": ["relationships", "datinghumor", "couples"], "family": ["family", "familyhumor", "parents"], "friends": ["bestfriends", "friendship", "groupchat"], "work": ["worklife", "officehumor", "corporatehumor"], "money": ["money", "broke", "payday"], "gym": ["gym", "gymhumor", "fitness"],
        "food": ["food", "foodie", "snacks"], "school": ["school", "studentlife", "college"], "holidays": ["holidays", "christmas", "holidayseason"], "sleep": ["sleep", "tired", "nightowl"], "pets": ["pets", "dogs", "cats"], "travel": ["travel", "roadtrip", "vacation"], "phone": ["texting", "phone", "screentime"], "home": ["homelife", "adulting"], "social": ["introvert", "socialanxiety"], "cartoon": ["animation", "cartoon", "pixar"], "sports": ["sports", "nfl", "nba"], "advice": ["motivation", "mindset", "lifeadvice"], "story": ["storytime", "truestory"], "health": ["health", "wellness"]}
FIND = {"dating": r"\b(he|she|him|her|boyfriend|girlfriend|wife|husband|ex|date|dating|anniversary|marriage|married|crush)\b", "family": r"\b(mom|dad|family|sibling|brother|sister|grandma|parents|kids?|aunt|uncle)\b", "friends": r"\b(friends?|group chat|the boys|party)\b", "work": r"\b(work|boss|meeting|email|job|office|coworker|monday)\b", "money": r"\b(money|bank|card|payday|broke|rich|dollars?|million|cart|bill)\b", "gym": r"\b(gym|workout|leg day|lift|push-?up|trainer|diet)\b", "food": r"\b(food|eat|dinner|snack|fridge|pizza|hungry|cook\w*|restaurant|dessert)\b",
        "school": r"\b(school|exam|teacher|class|assignment|homework|college)\b", "holidays": r"\b(christmas|holiday|gifts?|new year'?s?|thanksgiving|halloween)\b", "sleep": r"\b(sleep\w*|nap|snooze|2 a\.?m|3 a\.?m|alarm|bed|melatonin)\b", "pets": r"\b(dog|cat|puppy|pet)\b", "travel": r"\b(airport|trip|vacation|car|parking|gps|flight)\b", "movies": r"\b(trailer|movie|film|cinema|marvel|pixar|studios|pictures|disney|warner|sony|20th century)\b", "tv": r"\b(season|series|episode|netflix|hbo|the office|friends|snl|saturday night live|peacock|sitcom)\b",
        "podcast": r"\b(podcast|w/|ep\.?|interview|experience|#\d{2,4}|weekend|show with)\b", "comedy": r"\b(comedy|comedian|stand.?up|funny|kill tony|laugh\w*|hilarious)\b", "cartoon": r"\b(minions?|shrek|pixar|spongebob|cartoon|animat\w+|toy story)\b", "advice": r"\b(should|habit|success|discipline|mindset|mistake|advice)\b", "story": r"\b(one time|when i was|i was|years ago|happened)\b", "health": r"\b(sleep|doctor|health|brain|magnesium|vitamin|body)\b"}
LINES = {"panic": ["the way my heart rate matches this.", "nobody move. nobody panic. i'm panicking."], "angry": ["taking a deep breath. it's not working.", "i'd like to speak to literally anyone in charge."], "sad": ["laughing so i don't have to deal with it.", "it's fine. it's not fine. it's fine."], "awkward": ["i left my body for a second.", "i will think about this at 2 a.m. for years."], "love": ["okay this one got me.", "saving this for when i pretend i don't have feelings."], "proud": ["put this on my resume.", "main character for eleven seconds."], "tired": ["i need a nap and a new personality.", "running on coffee and bad decisions."], "confused": ["i've watched it four times and i still have questions.", "my brain buffered."], "judging": ["the look says everything.", "not saying anything. just raising one eyebrow."], "happy": ["this fixed my whole day.", "i've watched this way too many times."], "money": ["my bank account would like a word.", "rich in spirit only."], "food": ["now i'm hungry.", "this is a safe space for snacks."], "": ["send this to someone who needs it today.", "i felt this in my soul.", "why is this so accurate?", "tag the person this is about. or don't. they know.", "the accuracy is rude."]}
CLIP_LINES = ["wait for the last line.", "i did not see that ending coming.", "had to clip this.", "this part deserves its own episode.", "the way they said it so casually.", "i've been thinking about this all day.", "pause what you're doing. listen to this.", "agree or disagree?"]
JUNK = re.compile(r"\b(official|final|new|full|teaser|trailer|clip|clips|scene|scenes|video|hd|4k|uhd|in theaters.*|in cinemas.*|only in.*|season \d+|episode \d+|ep\.? ?\d+|part \d+|exclusive|extended|best|funniest|funny|moments?|us|get tickets.*|\d{4}|podcast|with|w/|feat\.?|ft\.?)\b|[#@]\w*|[^\w\s'&:.-]", re.I)


def names(title, channel):
    """Show, movie and guest names worth using as hashtags."""
    out = []
    for part in re.split(r"\s*[|｜–—]\s*|\s+-\s+|\s+w/\s+|\s+with\s+|:\s", f"{title} | {channel}"):
        p = re.sub(r"\s+", " ", JUNK.sub(" ", part)).strip(" .:-&'"); ws = p.split()
        if 1 <= len(ws) <= 6 and len(p) > 2 and any(w[0].isupper() for w in ws if w) and p.lower() not in [o.lower() for o in out] and not (p == channel and re.search(r"studios|pictures|netflix|entertainment|movies|marvel|hbo|official", p, re.I) and out) and not re.search(r"\b(and|more|my file|of what|you|your|if|how|why|what|will|do not|is a|are)\b", p, re.I): out.append(p)
    return out[:4]


def tag(t): return re.sub(r"[^a-z0-9]", "", t.lower())


def topics(text): return [k for k, p in FIND.items() if re.search(p, text, re.I)]


COMMON = set("this that with have from they what your just like know about there them then than been will would could should really think right going because people thing things something want were when where which who whom whose how some more very much many well okay yeah said say says tell told mean look make made does doing done dont didnt cant wont isnt thats youre theyre were gonna wanna gotta lot kind sort actually basically literally always never every everybody anybody someone somebody first second last next still even also only into over back down after before again against other another around being come came goes went good great best better bad worst little long years year days time times today happen happened happens threat minute minutes started really thought guess maybe talk talking question watch show episode podcast interview full part number point stuff guys dude human life world work must morning night hours hour start stop work take took give gave keep find found call called need feel felt love hate believe understand remember move different whole entire anything everything nothing important public system order country countries person someone moment problem reason answer story name place water head hand eyes body house most wrong each their states seven eight nine three four five hard less allow peak cycles code tune professor billion million thousand logic book books history true false high side case idea ideas sense level kinds amount using used between without within during while until since such those these does able same high low half whole rest best able exactly probably absolutely definitely certain sure likely example basically quite rather almost already though although however including based around about toward etcetera".split())


def subjects(said, title):
    """What the clip is really about: words said again and again, or said once and also in the title."""
    ws = [re.sub(r"'s$", "", w) for w in re.findall(r"[a-z][a-z']{3,}", said.lower())]; inn = set(re.findall(r"[a-z]{4,}", title.lower())); c = collections.Counter(w for w in ws if w.replace("'", "") not in COMMON)
    for w in list(c): c[w] += 1.5 * (w in inn)
    names_ = {w.lower() for w in re.findall(r"(?<=[a-z,] )[A-Z][a-z]{3,}", said)}
    for w in list(c): c[w] += .8 * (w in names_)
    return [w for w, n in c.most_common(12) if n >= 2.6 and not re.search(r"(ing|ly|ed)$", w)][:3]


USED = collections.deque(maxlen=6)


def hot_tags(ydl, is_english, word):
    """Hashtags used by this week's most viewed short videos about the same thing."""
    def look():
        c = collections.Counter()
        for v in week_search(ydl, is_english, f"#shorts {word}", 1, 30):
            for t in {x.lower() for x in re.findall(r"#([A-Za-z][A-Za-z0-9]{2,22})", v["title"])} - SPAM: c[t] += 1
        return [t for t, n in c.most_common(8) if n > 2 and not re.search(r"short|viral|vlog|volg|trend|feed|video|top", t)]
    return cached("t" + word, 12, look) or []


def post(ydl, is_english, ideas, feelings, q):
    """Caption choices, hashtags and ready text for each platform."""
    hook, title, channel, said = (str(q.get(k) or "").replace("*", "").strip() for k in ("hook", "title", "channel", "text")); clip = bool(q.get("clip")); feel = feelings(hook + " " + said)
    who = names(title, channel); tp = topics(hook) + [t for t in topics(f"{title} {channel}") if t in ("movies", "tv", "podcast", "comedy", "cartoon", "health")] + ([t for t in topics(said) if t in ("money", "dating", "work", "story", "advice", "sleep", "health", "food")] if clip else []); media = [t for t in ("podcast", "movies", "tv", "cartoon", "comedy") if t in tp][:1]; tp = list(dict.fromkeys(media + tp)) or ["comedy"]
    about_ = []
    if clip:                                # tags must match what is said, not single words like "he"
        about_ = subjects(said, title); tp = media + [t for t in tp if t not in media and t != "dating" and len(re.findall(FIND[t], said, re.I)) >= 3]; tp = tp or ["podcast"]
    own = next((i["caption"] for i in ideas if i["hook"].lower() == hook.lower()), ""); pool = [l for f in feel for l in LINES.get(f, [])] + LINES[""]; random.shuffle(pool); extra = CLIP_LINES[:]; random.shuffle(extra)
    fresh = lambda L: [x for x in L if x not in USED] or L; extra, pool = fresh(extra), fresh(pool); caps = list(dict.fromkeys([c for c in [own, *((extra[:3] + pool[-2:]) if clip else LINES[""][:0] + random.sample(LINES[""], 2) + pool[:2])] if c]))[:5]
    if caps: USED.append(caps[0])
    main = ([tag(who[0])] if who else []) + ([tag(channel)] if clip and channel and channel != "My file" else [tag(w) for w in who[1:2]]) + [tag(w) for w in about_]; about = [t for k in tp[:3] for t in TAGS.get(k, [])[:2]]; live = []
    try: live = [t for t in hot_tags(ydl, is_english, about_[0] if about_ else {"movies": "movie", "tv": "tv show"}.get(tp[0], tp[0])) if t not in main]
    except Exception as e: print("tags:", str(e)[:100])
    tags = list(dict.fromkeys([t for t in main + about[:2] + live[:2] + about[2:] + live[2:] + ["funny" if not clip else "clips"] if 2 < len(t) < 26]))[:8]
    head = hook or (said.split(". ")[0][:70] if said else title[:70]); src = f"Source: {who[0] if who else title}" + (f" ({channel})" if channel and channel != "My file" and channel.lower() not in (who[0].lower() if who else title.lower()) else "")
    return dict(captions=caps, tags=tags, live=live[:4], names=who, source=src, youtube_title=(head[:88].rsplit(" ", 1)[0] if len(head) > 88 else head) + " #Shorts")

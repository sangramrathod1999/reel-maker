"""Finds the best short clips inside a long video, judging them the way a clip editor would:
a strong first line, one complete idea, energy, a payoff at the end, and proof that viewers cared (most replayed).
Works only on data (words, replay curve, loudness), so hours of video take a second or two.
"""
import re

LENGTHS = {"short": (12, 30, 21), "medium": (25, 60, 40), "long": (50, 95, 70), "auto": (14, 65, 34)}

OPENERS = [r"\b(i'll|i will|i'd|i) never (forget|told|seen|done)", r"\bone time\b", r"\blet me tell you\b", r"\bhere's (the thing|what|why|how)", r"\bthe (craziest|worst|best|funniest|weirdest|hardest|biggest|first time|truth|reason|problem|scariest|wildest)", r"\b(nobody|no one|everybody|everyone|most people)\b",
           r"\bwhat (if|happened|was it like|would you|do you|did you|is the)", r"\bhow (did|do|much|many|come|would)", r"\bwhy (did|do|is|are|would|don't)", r"\bhave you ever\b", r"\bdid you (know|ever|see|hear)", r"\bdo you (think|know|ever|remember|believe)", r"\bi (was|got|had|thought|remember|swear|hate|love|realized|almost|lost|quit|met)\b",
           r"\bimagine\b", r"\bwhen i was\b", r"\bis it true\b", r"\bso i('m| was| go| went)\b", r"\bthis (guy|dude|lady|kid|girl|man|woman)\b", r"\byou (can't|don't|need|have to|should|know what)\b", r"\bif you\b", r"\b\d+ (years|dollars|million|thousand|people|times|days|hours)"]
WEAK = r"^(and|but|or|because|cause|which|then|also|like|um|uh|yeah|yep|right|okay|ok|well|mm|hmm|he|she|they|it|it's|that|that's|there|those|these|him|her|of|to|for|with|in|on|at|as|than|is|was|are|were|be)$"
STORY = r"\b(one time|then|so i|and i'm like|he's like|she's like|turns out|ended up|all of a sudden|suddenly|next thing|finally|and he goes|and she goes|the whole time|years later|that night|the next day)\b"
FEEL = set("crazy insane wild hilarious funny laugh cry crying scared terrified angry mad love hate amazing incredible unbelievable shocked ridiculous stupid dumb idiot genius worst best dead die died killed fight police jail money rich broke million famous secret lie lied truth weird gross awkward embarrassing nervous drunk wedding divorce married girlfriend boyfriend wife husband mom dad kid baby naked dream god hell damn freaking bro dude".split())
STYLES = {
    "funny": set("funny hilarious laugh joke drunk naked stupid weird awkward embarrassing gross idiot fart butt crazy ridiculous dude bro mom dad".split()),
    "story": set("time then night day remember happened walked told said went came suddenly finally ended years story first".split()),
    "advice": set("should need never always because reason habit learn mistake goal success discipline money time work focus mindset important advice key rule people better start stop fear confidence".split()),
    "drama": set("lie lied fight angry mad cheated divorce truth secret betrayed police jail sued fired hate never dead cry wrong exposed".split()),
    "facts": set("percent million billion study science brain history actually discovered years people world research fact reason because called".split()),
}
AD = re.compile(r"\b(sponsor\w*|promo code|use (the )?code|discount|percent off|free trial|brought to you|link in (the|my) (bio|description)|sign up (at|for|today)|dot com|check (them|it) out at|subscribe|hit the (bell|like)|patreon|merch|tour dates|tickets (at|on)|terms and conditions|better ?help|draft ?kings|prize ?picks|shipping|new customers|download the app|manscaped|nether regions|lawn ?mower \d|hello ?fresh|nord ?vpn|squarespace|raycon|blue ?chew|athletic greens|liquid iv|shopify|mint mobile|rocket money|seat ?geek|today's (episode|video|show) is|this (episode|video|show) is (brought|sponsored|supported)|percent (off|discount)|head (over )?to \w+ ?\.?com)\b", re.I)
RISKY = re.compile(r"\b(jew\w*|muslim\w*|islam\w*|christians?|semit\w*|nazi\w*|hitler|holocaust|racist|racism|black (people|guy|guys|dude|woman)|white (people|guy|guys|dude|woman)|gay|trans(gender)?|retard\w*|rape\w*|suicid\w*|terroris\w*|abortion|trump|biden|israel\w*|palestin\w*|gaza|faggot|n word|slur|molest\w*|pedo\w*|shooting|cocaine|heroin)\b", re.I)
SOUND = re.compile(r"\[(laughter|laughing|applause|cheering|cheers)\]", re.I)
STOP = set("the a an and or but if so of to in on at for with as is was are were be been it its it's that this i you he she we they me him her them my your his our their not no yes do did does have has had just like know yeah oh um uh what when how why who there here then than about up out all can could would will got get go going one don't i'm that's you're really think right some more".split())


def units(words):
    """Group words into spoken lines. Handles automatic captions, which have no punctuation."""
    out, cur = [], []
    for i, w in enumerate(words):
        if SOUND.search(w[2]):
            if cur: out.append(cur); cur = []
            out.append([w]); continue
        if re.fullmatch(r"\[.*\]|>+", w[2]): continue
        cur.append(w); nx = words[i + 1] if i + 1 < len(words) else None; gap = nx[0] - w[1] if nx else 9
        if re.search(r"[.!?]$", w[2]) or gap > .55 or len(cur) >= 24 and (gap > .22 or re.match(r"(and|but|so|because)$", nx[2], re.I)) or len(cur) >= 34: out.append(cur); cur = []
    if cur: out.append(cur)
    return [dict(a=u[0][0], b=u[-1][1], t=" ".join(x[2] for x in u), n=len(u), sound=bool(SOUND.search(u[0][2]))) for u in out]


def curve(points, total):
    """Turn a replay curve or loudness list [(start, end, value)] into rank(a, b) from 0 to 1."""
    if not points: return None
    vals = sorted(p[2] for p in points if p[0] > total * .02) or [0]; lo, hi = vals[int(len(vals) * .1)], vals[int(len(vals) * .98)]
    def at(a, b):
        got = [(min(b, e) - max(a, s), v) for s, e, v in points if e > a and s < b]; w = sum(x for x, _ in got)
        return max(0, min(1, (sum(x * v for x, v in got) / w - lo) / (hi - lo or 1))) if w else 0
    return at


def content(t): return [w for w in re.findall(r"[a-z']{3,}", t.lower()) if w not in STOP]


def opening(t):
    ws = re.findall(r"[a-z0-9']+", t.lower())[:16]; head = " ".join(ws)
    if not ws: return 0
    s = .3 + .26 * min(2, sum(bool(re.search(p, head)) for p in OPENERS)) + (.12 if "?" in t[:110] else 0) + (.08 if re.search(r"\byou\b", head) else 0) + .05 * min(2, len(FEEL & set(ws)))
    if re.match(WEAK, ws[0]): s -= .3
    if len(ws) < 3: s -= .15
    return max(0, min(1, s))


def find(words, total, count=10, length="auto", style="any", topic="", replay=None, loud=None, chapters=()):
    U = units(words); lo, hi, ideal = LENGTHS.get(length, LENGTHS["auto"]); rep, vol = curve(replay, total), curve(loud, total); tw = set(content(topic)); lex = STYLES.get(style, set())
    for u in U:                             # judge every line once, then add up
        low = u["t"].lower(); u["cw"] = content(low); u["ad"] = len(AD.findall(u["t"])); u["risk"] = len(RISKY.findall(u["t"])); u["st"] = len(re.findall(STORY, low)); u["ex"] = len(re.findall(r"[!?]", u["t"]))
    talk = [u for u in U if not u["sound"]]; pace = sum(u["n"] for u in talk) / max(1, sum(u["b"] - u["a"] for u in talk)); marks = [c for c in chapters if c > 1]; cand = []
    for i, u in enumerate(U):
        if u["sound"] or total > 600 and (u["a"] < 20 or u["a"] > total - 25): continue
        op = opening(u["t"]); txt, n, laughs, best, cw, ads, risk, stories, ex = [], 0, 0, None, [], 0, 0, 0, 0
        if op < .18 and not tw: continue
        for j in range(i, len(U)):
            v = U[j]
            if j > i and v["a"] - U[j - 1]["b"] > 6: break
            if v["b"] - u["a"] > hi: break
            if v["sound"]: laughs += 1; continue
            txt.append(v["t"]); cw = cw + v["cw"]; ads += v["ad"]; risk += v["risk"]; stories += v["st"]; ex += v["ex"]; n += v["n"]; d = v["b"] - u["a"]
            if d < lo: continue
            nx = U[j + 1] if j + 1 < len(U) else None; pause = (nx["a"] - v["b"]) if nx else 2; laugh_end = bool(nx and nx["sound"] and pause < 2.5)
            half = len(cw) // 2; a_, b_ = set(cw[:half]), set(cw[half:])
            end = (.45 if laugh_end else 0) + min(pause, 1.4) / 1.4 * .4 + (.25 if re.search(r"[.!?]$", v["t"]) else 0) - (.35 if re.search(r"\b(and|but|or|so|because|the|a|to|of|my|like|if|that)$", v["t"].lower()) else 0)
            focus = min(1, len(a_ & b_) / 4); energy = min(1, .16 * len([w for w in cw if w in FEEL]) + .3 * min(2, laughs + laugh_end) + .25 * max(0, min(1, (n / d) / pace - .75)) + .08 * min(4, ex))
            story = min(1, stories / 4); parts = dict(replay=rep(u["a"], v["b"]) if rep else None, loud=vol(u["a"], v["b"]) if vol else None, open=op, end=max(0, min(1, end)), energy=energy, story=story, focus=focus)
            s = 24 * op + 20 * parts["end"] + 17 * energy + 9 * story + 8 * focus + 6 * (1 - min(1, abs(d - ideal) / ideal)); mx = 84
            if rep: s += 26 * parts["replay"]; mx += 26
            if vol: s += 12 * parts["loud"]; mx += 12
            if lex: s += 16 * min(1, len([w for w in cw if w in lex]) / max(4, d / 7)); mx += 16
            if style == "funny": s += 8 * min(1, laughs + laugh_end)
            s = 100 * s / mx
            if any(u["a"] - 1 < c < v["b"] - 4 and c - u["a"] > 5 for c in marks): s -= 15           # runs across two subjects
            if any(-2 < u["a"] - c < 12 for c in marks): s += 6
            s -= 30 * min(2, ads) + 5 * min(3, risk)
            if tw: hit = sum(any(w.startswith(k[:5]) for w in cw) for k in tw) / len(tw); s = s * (.35 + .65 * hit) + 30 * hit
            if best is None or s > best[0]: best = (s, u["a"], v["b"], " ".join(txt), parts, laugh_end, laughs)
        if best: cand.append(best)
    cand.sort(key=lambda c: -c[0]); picks = []; need = count
    for gap in (max(20, total / (count * 6)), 6, 0):                             # spread clips over the whole video first
        for c in cand:
            if len(picks) >= need: break
            if any(min(c[2], p[2]) - max(c[1], p[1]) > -gap for p in picks): continue
            mine = set(content(c[3]))
            if any(len(mine & set(content(p[3]))) > .55 * max(6, len(mine)) for p in picks): continue
            picks.append(c)
    picks.sort(key=lambda c: -c[0]); top = picks[0][0] if picks else 1
    return [dict(a=round(a, 2), b=round(b, 2), text=t, score=max(40, min(99, round(58 + (s / top) * 40 - 0 if s >= .6 * top else 40 + 50 * s / top))), why=reasons(p, le, la, tw), title=title(t)) for s, a, b, t, p, le, la in picks]


def reasons(p, laugh_end, laughs, topic):
    r = []
    if topic: r.append("Matches your topic")
    if (p["replay"] or 0) > .6: r.append("Most replayed part")
    if p["open"] > .62: r.append("Strong first line")
    if laugh_end: r.append("Ends on a laugh")
    elif laughs: r.append("Gets laughs")
    if p["end"] > .6 and not laugh_end: r.append("Clean ending")
    if p["story"] > .45: r.append("Tells a story")
    if p["energy"] > .55: r.append("High energy")
    if (p["loud"] or 0) > .7: r.append("Big reaction")
    if p["focus"] > .7 and len(r) < 3: r.append("One clear idea")
    return r[:3] or ["Good moment"]


FILL = re.compile(r"\b(um+|uh+),?\s*|(?<=,)\s*(you know|i mean|like),|^(you know|i mean),\s*", re.I)


def title(text, limit=62):
    """The most striking line said in the clip, short enough to be the text on screen."""
    text = re.sub(r"\[[^\]]*\]|>>", " ", text); sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if len(sents) < 2:                      # no punctuation: cut where a new thought starts
        sents = [s.strip() for s in re.split(r"\s+(?=(?:and then|but|so|because|and i|and he|and she)\b)", text) if s.strip()]
    def rate(k, s):
        n = len(s.split()); return opening(s) * 1.3 + (.35 if s.endswith("?") else 0) + .1 * min(3, len(FEEL & set(content(s)))) - abs(n - 9) * .035 - (1 if RISKY.search(s) else 0) - (.5 if n < 4 else 0) - (.4 if re.search(r"(\w+),? \1\b|, \w+\.$", s) else 0) - (0 if re.search(r"[.!?]$", s) else .2) + (.2 if k == 0 else 0) - (.3 if re.match(WEAK, (s.split() or [""])[0].lower().strip(",.")) else 0)
    best = max(enumerate(sents), key=lambda x: rate(*x), default=(0, text))[1]; best = re.sub(r"\s+", " ", FILL.sub("", best)).strip(" ,-")
    best = re.sub(r"^(and|but|so|because|well|yeah|okay|like),?\s+", "", best, flags=re.I)
    if len(best) > limit:
        cut = best[:limit].rsplit(" ", 1)[0]; best = re.sub(r"\s+(and|but|or|so|the|a|an|to|of|in|on|my|with|that|if|is|was|i|for)$", "", cut, flags=re.I).rstrip(" ,") + "..."
    best = re.sub(r"\bi\b", "I", best); best = re.sub(r"\bi('m|'ve|'ll|'d)\b", r"I\1", best)
    return (best[:1].upper() + best[1:]).rstrip(",;")


def lines(words):
    """Complete sentences from freshly heard words: (first word, last word, text)."""
    out, s = [], 0
    for i, w in enumerate(words):
        nx = words[i + 1] if i + 1 < len(words) else None
        if nx is None or re.search(r"[.!?]$", w[2]) or nx[0] - w[1] > 1.1: out.append((s, i, " ".join(x[2] for x in words[s:i + 1]))); s = i + 1
    return out


def align(words, text, a, b, pad):
    """Re-cut a clip like an editor: pick the strongest sentence near the start and the cleanest sentence to end on."""
    if not words: return a, b
    L = lines(words); lead = lambda t: re.sub(r"^((um+|uh+|and|but|so|like|yeah|well|okay|right|dude|bro)[,.]?\s+)+", "", t, flags=re.I)
    def start_value(l):
        t = lead(l[2]); n = len(t.split()); at = words[l[0]][0]
        return opening(t) * 1.5 - abs(at - a) * .07 - (.5 if n < 3 else 0) + (.2 if l[0] and words[l[0]][0] - words[l[0] - 1][1] > .5 else 0) - (.6 if not re.search(r"[.!?]$", l[2]) else 0)
    first = max((l for l in L if a - 3.5 <= words[l[0]][0] <= a + min(9, (b - a) * .3)), key=start_value, default=None) or min(L, key=lambda l: abs(words[l[0]][0] - a))
    st = words[first[0]][0]
    def end_value(l):
        i = l[1]; en = words[i][1]; pause = words[i + 1][0] - en if i + 1 < len(words) else .8; n = len(l[2].split())
        return min(pause, 1.5) * .8 - abs(en - b) * .07 + (.3 if l[2].endswith("!") else -.75 if l[2].endswith("?") else 0) + (.3 if FEEL & set(content(l[2])) else 0) - (4 if not re.search(r"[.!?]$", l[2]) else 0) - (.35 if n < 3 else 0) - (.5 if i + 1 < len(words) and re.match(r"(because|and|but|so|which|or)$", re.sub(r"\W", "", words[i + 1][2]), re.I) and pause < .4 else 0)
    last = max((l for l in L if max(st + 8, b - 10) <= words[l[1]][1] <= b + 6.5), key=end_value, default=None) or min((l for l in L if l[1] > first[0]), key=lambda l: abs(words[l[1]][1] - b), default=first)
    s = first[0]
    while s < first[1] and re.match(r"(um+|uh+|and|but|so|like|yeah|well|okay|right)[,.]?$", words[s][2], re.I): s += 1       # start on the strong word
    e = last[1]; begin = max(words[s - 1][1] if s else 0, words[s][0] - .18); end = words[e][1] + .5
    if e + 1 < len(words): end = min(end, max(words[e][1] + .06, words[e + 1][0] - .04))
    return max(0, begin), end


def rescore(old, text, why):
    """Judge the finished clip once more, now that the exact words are known."""
    L = [s for s in re.split(r"(?<=[.!?])\s+", text) if s]; first = opening(L[0]) if L else 0; tail = L[-1] if L else ""
    s = old * .8 + 20 * (.55 * first + .25 * bool(re.search(r"[.!?]$", tail)) + .2 * min(1, len(FEEL & set(content(text))) / 3)); why = [w for w in why if w != "Strong first line"]
    if first > .6: why.insert(0, "Strong first line")
    return max(40, min(99, round(s))), why[:3] or ["Good moment"]
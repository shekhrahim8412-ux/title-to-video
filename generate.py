"""Title -> narrated video. A new angle, script, look and voice on every run."""
import os, io, re, json, math, time, random, asyncio, subprocess, hashlib, textwrap
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H, FPS = 1280, 720, 24
TITLE = os.environ.get("TITLE", "").strip()
MINUTES = max(1, min(15, int(os.environ.get("MINUTES") or 8)))
FAKE = os.environ.get("FAKE") == "1"          # offline test: no API, no TTS
UA = {"User-Agent": "title-to-video/1.0 (GitHub Actions; %s)" % os.environ.get("GITHUB_REPOSITORY", "local")}
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash",
                      "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"] if m]
VOICES = ["en-US-GuyNeural", "en-US-ChristopherNeural", "en-US-EricNeural",
          "en-US-AndrewNeural", "en-US-BrianNeural", "en-GB-RyanNeural", "en-GB-ThomasNeural"]
ANGLES = ["a what-if journey", "a countdown ranking", "a detective investigation",
          "a day-in-the-life story", "myths versus facts", "a timeline from the very beginning",
          "a head-to-head contest", "the untold side", "start at the ending, then rewind",
          "five surprising questions", "a survival challenge", "explained through huge numbers"]
PALETTES = [("#071a2b", "#f2b134"), ("#160b25", "#ff6b8a"), ("#08201a", "#5ee6a8"),
            ("#201008", "#ff9b42"), ("#0b0f2e", "#6fc3ff"), ("#1c1c1c", "#f5e663"),
            ("#24070b", "#ff5a4f"), ("#062226", "#4de1e8")]
rng = random.SystemRandom()

def load_history():
    try:
        with open("history.json", encoding="utf-8") as f: return json.load(f)
    except (FileNotFoundError, ValueError): return {}

def ask_gemini(prompt):
    last = ""
    for model in MODELS:
        for attempt in range(3):
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=300,
                json={"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"temperature": 1.3, "responseMimeType": "application/json"}})
            if r.ok:
                try:
                    text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
                    data = json.loads(text)
                    assert len(data["scenes"]) >= 3 and all(s.get("narration") for s in data["scenes"])
                    return data
                except Exception as e:
                    last = f"{model}: bad reply ({e})"
            else:
                last = f"{model}: HTTP {r.status_code} {r.text[:200]}"
                if r.status_code in (400, 401, 403, 404): break
            time.sleep(20 * (attempt + 1))
    raise SystemExit("Script generation failed. " + last)

def write_script(old):
    angle = rng.choice([a for a in ANGLES if a not in [o["angle"] for o in old]] or ANGLES)
    if FAKE:
        kinds = ["title", "image", "number", "compare", "list", "image"]
        return angle, {"youtube_title": TITLE, "description": "test", "tags": ["test"], "scenes": [
            {"type": k, "heading": f"Test {k}", "narration": "This is a test narration line. " * 3,
             "image_query": "ocean", "number": "500", "unit": "million years",
             "items": [{"label": "Alpha", "value": 8}, {"label": "Beta", "value": 18}]} for k in kinds]}
    used = "\n".join(f"- angle: {o['angle']}; opening: {o['opening']}; sections: {o['headings']}" for o in old[-10:])
    prompt = f"""Write an English YouTube video script about: "{TITLE}".
Narrative angle: {angle}. About {MINUTES * 150} narration words in total, spoken by one male narrator.
Be factually accurate; say so when something is uncertain or speculative. Invent no quotes or statistics.
Variation code {rng.getrandbits(48):x}.
Earlier videos on this title (use a different hook, structure, examples and wording):
{used or 'none'}
Return JSON: {{"youtube_title": str, "description": str, "tags": [str],
"scenes": [{{"type": "title|image|number|compare|list", "heading": str (max 6 words),
"narration": str (40-80 words), "image_query": str (2-3 plain words to find a photo on Wikimedia Commons),
"number": str, "unit": str, "items": [{{"label": str, "value": number}}]}}]}}
First scene is "title". Mix the other types. "number" scenes need number and unit.
"compare" items are 2-5 real comparable quantities in one unit (put the unit in "unit").
"list" items are 3-5 short points (value 0)."""
    return angle, ask_gemini(prompt)

def find_images(query, seen):
    """Freely licensed photos from Wikimedia Commons, with credits."""
    if FAKE: return []
    try:
        r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=30, params={
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
            "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": 20, "prop": "imageinfo",
            "iiprop": "url|extmetadata|size", "iiurlwidth": 1920})
        pages = list(r.json().get("query", {}).get("pages", {}).values())
    except Exception:
        return []
    rng.shuffle(pages)
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "")
        if p["title"] in seen or info.get("width", 0) < 900: continue
        if not re.match(r"(CC0|CC BY|Public domain)", lic, re.I) or re.search(r"\bN[CD]\b", lic): continue
        try:
            raw = requests.get(info.get("thumburl") or info["url"], headers=UA, timeout=60).content
            img = Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception:
            continue
        seen.add(p["title"])
        artist = re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "unknown")).strip()
        out.append((img, f"{p['title'][5:]} by {artist} ({lic}) {info.get('descriptionurl', '')}"))
        if len(out) == 3: break
    return out

def speak(text, voice, rate, path):
    if FAKE:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                        "-t", "4", path], check=True)
        return [(0.0, 4.0, text)]
    import edge_tts
    async def run():
        words = []
        com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
        with open(path, "wb") as f:
            async for c in com.stream():
                if c["type"] == "audio": f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    s = c["offset"] / 1e7
                    words.append((s, s + c["duration"] / 1e7, c["text"]))
        return words
    for attempt in range(4):
        try:
            words = asyncio.run(run())
            caps = []
            for i in range(0, len(words), 8):
                g = words[i:i + 8]
                caps.append((g[0][0], g[-1][1], " ".join(w[2] for w in g)))
            return caps
        except Exception as e:
            err = e
            time.sleep(10 * (attempt + 1))
    raise SystemExit(f"Voiceover failed: {err}")

def duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of", "csv=p=0", path]))

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_fonts = {}
def font(n):
    if n not in _fonts:
        try: _fonts[n] = ImageFont.truetype(FONT, n)
        except OSError: _fonts[n] = ImageFont.load_default(n)
    return _fonts[n]

def put(d, text, y, size, fill="white", width=30, x=W // 2, anchor="ma"):
    for line in textwrap.wrap(str(text), width):
        d.text((x, y), line, font=font(size), fill=fill, anchor=anchor, stroke_width=3, stroke_fill="black")
        y += int(size * 1.25)

def backdrop(base, accent):
    """Generated background, used when no photo is found."""
    img = Image.new("RGB", (1600, 900), base)
    d = ImageDraw.Draw(img, "RGBA")
    rgb = tuple(int(accent[i:i + 2], 16) for i in (1, 3, 5))
    for _ in range(45):
        x, y, r = rng.randrange(1600), rng.randrange(900), rng.randrange(10, 170)
        if rng.random() < .5: d.ellipse((x - r, y - r, x + r, y + r), outline=rgb + (70,), width=3)
        else: d.line((x, y, x + r * 2, y - r), fill=rgb + (55,), width=4)
    return img

def ease(x): return 1 - (1 - max(0, min(1, x))) ** 3

def draw_scene(scene, bgs, t, dur, style, caps):
    base, accent, move, align = style
    n = min(len(bgs) - 1, int(t / 5))               # new picture or move every 5 s
    p = (t % 5) / 5
    z = 1.04 + .12 * (p if (int(t / 5) + move) % 2 else 1 - p)
    bg = bgs[n]
    cw, ch = int(bg.width / z), int(bg.height / z)
    fx = [.5, p, 1 - p, .3][(move + int(t / 5)) % 4]
    x, y = (bg.width - cw) * fx, (bg.height - ch) * .5
    frame = bg.resize((W, H), Image.BILINEAR, box=(x, y, x + cw, y + ch))
    kind = scene.get("type", "image")
    shade = 70 if kind == "image" else 165
    frame = Image.blend(frame, Image.new("RGB", (W, H), base), shade / 255)
    d = ImageDraw.Draw(frame)
    a = ease(t / .8)
    head = scene.get("heading", "")
    items = scene.get("items") or []
    if kind == "title":
        put(d, head.upper(), 230 + (1 - a) * 80, 72, accent, 24)
    elif kind == "number":
        put(d, head, 90, 42)
        put(d, scene.get("number", ""), 220, int(60 + 90 * a), accent, 16)
        put(d, scene.get("unit", ""), 420, 44)
    elif kind == "compare" and items:
        put(d, f"{head} ({scene.get('unit', '')})", 50, 40, width=50)
        top = max(abs(float(i.get("value") or 0)) for i in items) or 1
        for k, it in enumerate(items[:5]):
            yy = 140 + k * 82
            g = ease((t - .4 - k * .5) / 1.2)
            w = 760 * abs(float(it.get("value") or 0)) / top * g
            d.text((80, yy), str(it.get("label", ""))[:34], font=font(28), fill="white")
            d.rectangle((80, yy + 40, 80 + max(4, w), yy + 66), fill=accent)
            d.text((100 + w, yy + 36), f"{it.get('value')}", font=font(28), fill=accent)
    elif kind == "list" and items:
        put(d, head, 70, 48, accent, 34)
        for k, it in enumerate(items[:5]):
            g = ease((t - 1 - k * (dur - 3) / 6) / .6)
            if g > 0:
                d.text((140 - 500 * (1 - g), 190 + k * 70), "• " + str(it.get("label", ""))[:52],
                       font=font(34), fill="white", stroke_width=2, stroke_fill="black")
    else:
        if align: put(d, head, 50, 44, accent, 34)
        else: d.text((50 - 600 * (1 - a), 50), head, font=font(44), fill=accent, stroke_width=3, stroke_fill="black")
    for s, e, text in caps:
        if s <= t <= e + .25:
            put(d, text, 590, 34, width=52)
    d.rectangle((0, H - 6, W * t / dur, H), fill=accent)
    fade = min(1, t / .35, (dur - t) / .35)
    if fade < 1: frame = Image.blend(Image.new("RGB", (W, H), "black"), frame, max(0, fade))
    return frame

def render_scene(i, scene, bgs, style, voice, rate):
    audio = f"work/{i}.mp3"
    caps = speak(scene["narration"], voice, rate, audio)
    dur = duration(audio) + .6
    frames = int(dur * FPS)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio, "-af", "apad", "-t", str(frames / FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", f"work/{i}.mp4"], stdin=subprocess.PIPE)
    for n in range(frames):
        ff.stdin.write(draw_scene(scene, bgs, n / FPS, frames / FPS, style, caps).tobytes())
    ff.stdin.close()
    if ff.wait(): raise SystemExit(f"ffmpeg failed on scene {i}")
    return frames / FPS

def main():
    if not TITLE: raise SystemExit("TITLE is empty")
    os.makedirs("work", exist_ok=True); os.makedirs("output", exist_ok=True)
    history = load_history()
    key = hashlib.sha1(" ".join(TITLE.lower().split()).encode()).hexdigest()[:12]
    old = history.get(key, [])
    angle, script = write_script(old)
    base, accent = rng.choice(PALETTES)
    voice = rng.choice([v for v in VOICES if not old or v != old[-1].get("voice")])
    rate = f"{rng.randrange(-3, 8):+d}%"
    seen = {s for o in old for s in o.get("images", [])}
    credits, chapters, clock = [], [], 0.0
    for i, scene in enumerate(script["scenes"]):
        found = find_images(scene.get("image_query") or TITLE, seen)
        credits += [c for _, c in found]
        bgs = [ImageOps.fit(im, (1600, 900)) for im, _ in found] or [backdrop(base, accent)]
        style = (base, accent, rng.randrange(4), rng.randrange(2))
        chapters.append(f"{int(clock // 60)}:{int(clock % 60):02d} {scene.get('heading', '')}")
        clock += render_scene(i, scene, bgs, style, voice, rate)
        if i == 0:
            thumb = draw_scene(dict(scene, type="title"), bgs, 2, 10, style, [])
            thumb.save("output/thumbnail.jpg", quality=92)
        print(f"scene {i + 1}/{len(script['scenes'])} done", flush=True)
    with open("work/list.txt", "w") as f:
        f.writelines(f"file '{i}.mp4'\n" for i in range(len(script["scenes"])))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", "work/list.txt",
                    "-c", "copy", "-movflags", "+faststart", "output/video.mp4"], check=True)
    with open("output/youtube.txt", "w", encoding="utf-8") as f:
        f.write("TITLE\n%s\n\nDESCRIPTION\n%s\n\nCHAPTERS\n%s\n\nIMAGE CREDITS\n%s\n\nTAGS\n%s\n" % (
            script.get("youtube_title", TITLE), script.get("description", ""), "\n".join(chapters),
            "\n".join(credits) or "none", ", ".join(script.get("tags", []))))
    history[key] = old + [{"angle": angle, "voice": voice, "images": sorted(seen)[-200:],
        "opening": script["scenes"][0]["narration"][:160],
        "headings": " | ".join(s.get("heading", "") for s in script["scenes"])}]
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()

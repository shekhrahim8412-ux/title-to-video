"""Title -> dark cinematic English documentary video (Depth-Theory style) using real Pexels HD footage + Wikimedia fallback, dark grading, sonar/depth HUD, ASS subtitles, environmental SFX, and monochrome+crimson thumbnail."""
import asyncio
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import subprocess
import time

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1280, 720, 24
TITLE = os.environ.get("TITLE", "").strip()
MINUTES = max(1, min(15, int(os.environ.get("MINUTES") or 5)))
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "").strip()
FAKE = os.environ.get("FAKE") == "1"  # offline test: synthetic dark ocean clips, no API, no TTS
UA = {"User-Agent": "title-to-video/2.0 (GitHub Actions; %s)" % os.environ.get("GITHUB_REPOSITORY", "local")}

MODELS = [
    m
    for m in [
        os.environ.get("GEMINI_MODEL"),
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
    ]
    if m
]

ENGLISH_VOICES = [
    "en-US-AndrewNeural",
    "en-US-ChristopherNeural",
    "en-US-BrianNeural",
    "en-US-GuyNeural",
    "en-GB-RyanNeural",
]

FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
FONT_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]

GRADES = {
    "abyss": "eq=contrast=1.14:brightness=-0.03:saturation=0.48,colorbalance=bs=0.14:bm=0.06:gs=0.03:rs=-0.05,vignette=PI/4.3",
    "mono_horror": "hue=s=0,eq=contrast=1.24:brightness=-0.02,vignette=PI/4.0",
    "deep_blue": "eq=contrast=1.12:brightness=-0.02:saturation=0.70,colorbalance=bs=0.15:bm=0.08:rs=-0.04,vignette=PI/4.8",
    "crimson_alert": "eq=contrast=1.18:brightness=-0.03:saturation=0.40,colorbalance=rs=0.10:rm=0.04:bs=0.04,vignette=PI/4.0",
}

_fonts = {}
rng = random.SystemRandom()


def pick_font_path(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


FONT_BOLD_PATH = pick_font_path(FONT_BOLD_CANDIDATES)
FONT_REG_PATH = pick_font_path(FONT_REG_CANDIDATES)


def font(n, bold=True):
    key = (n, bold)
    if key not in _fonts:
        path = FONT_BOLD_PATH if bold else FONT_REG_PATH
        try:
            _fonts[key] = ImageFont.truetype(path, n) if path else ImageFont.load_default(n)
        except OSError:
            _fonts[key] = ImageFont.load_default(n)
    return _fonts[key]


def load_history():
    try:
        with open("history.json", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def scene_count_target(minutes):
    if minutes <= 1:
        return 5
    if minutes == 2:
        return 7
    if minutes <= 5:
        return min(10, minutes + 5)
    if minutes <= 10:
        return min(14, minutes + 4)
    return min(18, minutes + 3)


def pick_voice(old):
    pool = [v for v in ENGLISH_VOICES if not old or v != old[-1].get("voice")] or ENGLISH_VOICES
    return rng.choice(pool)


def extract_json(raw_text):
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def ask_gemini(prompt):
    last = ""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is missing.")
    for model in MODELS:
        for attempt in range(3):
            print(f"Gemini request: model={model} attempt={attempt + 1}/3", flush=True)
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": api_key},
                    timeout=180,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.95,
                            "responseMimeType": "application/json",
                        },
                    },
                )
            except requests.RequestException as e:
                last = f"{model}: network/timeout error ({e})"
                print(f"  -> {last}", flush=True)
                time.sleep(8 * (attempt + 1))
                continue

            if r.ok:
                try:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    text = "".join(p.get("text", "") for p in parts)
                    data = extract_json(text)
                    scenes = data.get("scenes") or []
                    assert len(scenes) >= 3 and all((s.get("voiceover") or s.get("narration")) for s in scenes)
                    print(f"  -> success with {model} ({len(scenes)} scenes)", flush=True)
                    return data
                except Exception as e:
                    last = f"{model}: bad reply ({e})"
                    print(f"  -> {last}", flush=True)
            else:
                last = f"{model}: HTTP {r.status_code} {r.text[:220]}"
                print(f"  -> {last}", flush=True)
                if r.status_code in (400, 401, 403, 404):
                    break
            time.sleep(10 * (attempt + 1))
    raise SystemExit("Script generation failed. " + last)


def build_prompt(old):
    target_words = MINUTES * 140
    target_scenes = scene_count_target(MINUTES)
    words_per_scene = max(24, target_words // target_scenes)
    used = "\n".join(
        f"- opening: {o.get('opening', '')}; headings: {o.get('headings', '')}"
        for o in old[-8:]
    )
    return f"""[ DARK CINEMATIC DOCUMENTARY SCRIPT GENERATOR ]

Act as a master documentary writer, marine/science storyteller, and director inspired by dark, high-retention cinematic ocean documentaries like Depth Theory.

TOPIC: {TITLE}

VIDEO SETTINGS
- Duration: {MINUTES} minute(s) (approximately {target_words} spoken English narration words total across {target_scenes} sequential scenes, ~{words_per_scene} words per scene).
- Language: English strictly.
- Narration: Calm, suspenseful, grounded English male voice with deliberate pauses. Use up to 2 `[pause]` markers inside a scene's voiceover for dramatic tension.
- No live-action presenter. No talking-head footage. No unnecessary background music. Use appropriate environmental sound effects.

STORYTELLING RULES
- Open Scene 1 with a gripping second-person hook ("Picture this...") placing the viewer directly in the moment based on a real encounter.
- Build curiosity and suspense continuously. Every scene must flow naturally from the previous one.
- Explain scale, biology/mechanics, real documented incidents, surprising twists, and realistic survival options/conclusions using short, punchy sentences.
- Be factually accurate: never invent statistics, dates, or discoveries. Clearly flag uncertainty or hypothetical "what if" moments.
- End with a memorable takeaway and a natural question/call-to-action for viewers.

VISUAL FOOTAGE RULES (REAL HD B-ROLL FROM PEXELS)
- Do NOT generate SVG code or cartoons.
- Instead, for EVERY scene give 2–3 concrete, filmable stock-footage search queries inside "pexels_queries" (2–5 plain English words each, describing real subjects Pexels actually films: e.g. ["sperm whale underwater", "scuba diver dark ocean", "deep sea bubbles", "stormy ocean waves night"]).
- Mix "grade" across scenes for cinematic Depth-Theory pacing:
  - "abyss" (dark muted navy-teal underwater mood)
  - "mono_horror" (stark high-contrast black-and-white moments for eerie reveals)
  - "deep_blue" (rich deep ocean cinematic blue)
  - "crimson_alert" (dark tense contrast for danger/incidents)
- Choose "overlay_style" sparingly for clean motion-graphics accents:
  - "sonar" (subtle concentric sonar arcs for hunting/echolocation/detection)
  - "depth_scale" (clean minimal vertical stat/depth indicator using "depth_label", e.g. "2,000 M" or "230 dB")
  - "none" (clean full-frame footage)
- Also create a punchy thumbnail hook in "thumbnail_hook" (2–4 ALL-CAPS words like "IT HEARS YOU.." or "DON'T DIVE DEEPER..") and put 1–2 words from it into "thumbnail_red_word" to highlight in crimson red.

Variation code: {rng.getrandbits(40):x}.
Earlier runs on this topic (use a fresh hook, angle, and footage queries):
{used or "none"}

Return ONLY valid JSON matching this schema:
{{
  "youtube_title": str,
  "thumbnail_hook": str (2-4 uppercase words ending with ".."),
  "thumbnail_red_word": str (1-2 words from thumbnail_hook),
  "main_concept": str,
  "opening_hook": str,
  "description": str,
  "tags": [str],
  "conclusion": str,
  "scenes": [
    {{
      "scene_number": int,
      "timestamp": str (e.g. "0:00-0:15"),
      "chapter_label": str (2-3 uppercase words, e.g. "THE ENCOUNTER"),
      "voiceover": str (exact English narration, short gripping sentences, max 2 [pause]),
      "visual_description": str,
      "animation": str,
      "pexels_queries": [str, str],
      "grade": "abyss|mono_horror|deep_blue|crimson_alert",
      "overlay_style": "none|sonar|depth_scale",
      "depth_label": str (short metric like "2,000 M" or "230 dB", or empty string),
      "on_screen_text": str (short punchy label/fact, max 6 words),
      "sound_design": str (environmental SFX description, no unnecessary BGM),
      "sfx_type": "underwater|sonar|wind|heartbeat|rumble|whoosh|rain|pulse|none"
    }}
  ]
}}"""


def fake_script():
    return {
        "youtube_title": TITLE,
        "thumbnail_hook": "IT HEARS YOU..",
        "thumbnail_red_word": "HEARS YOU..",
        "main_concept": "Exploring the hidden scale, sound power, and eerie encounters of the deep ocean.",
        "opening_hook": "Picture this. You float in ink-black water. Then a sound hits your chest.",
        "description": "Offline Depth-Theory style documentary test render.",
        "tags": ["ocean", "documentary", "deep sea", "science"],
        "conclusion": "The deep ocean isn't hunting us—it's simply far larger than we imagine. Subscribe for more.",
        "scenes": [
            {
                "scene_number": 1,
                "timestamp": "0:00-0:10",
                "chapter_label": "THE ENCOUNTER",
                "voiceover": "Picture this. [pause] Total darkness beneath your fins. Then a low click vibrates right through your lungs.",
                "visual_description": "Dark open ocean abyss with light shafts fading into ink-black depth.",
                "animation": "Slow push into dark water with concentric sonar arcs.",
                "pexels_queries": ["deep ocean underwater dark", "scuba diver abyss"],
                "grade": "abyss",
                "overlay_style": "sonar",
                "depth_label": "1,000 M",
                "on_screen_text": "Sound Travels 4x Faster Underwater",
                "sound_design": "Deep underwater current with distant sonar pulse.",
                "sfx_type": "sonar",
            },
            {
                "scene_number": 2,
                "timestamp": "0:10-0:20",
                "chapter_label": "THE WEAPON",
                "voiceover": "Nothing down here sees clearly. [pause] So the giants evolved sound loud enough to shake bone.",
                "visual_description": "High-contrast monochrome underwater expanse with minimal depth scale.",
                "animation": "Cut between dark ocean textures with monochrome horror grade.",
                "pexels_queries": ["whale underwater ocean", "dark sea surface waves"],
                "grade": "mono_horror",
                "overlay_style": "depth_scale",
                "depth_label": "230 dB",
                "on_screen_text": "Loudest Animal On Earth",
                "sound_design": "Low sub-bass rumble fading beneath narration.",
                "sfx_type": "rumble",
            },
        ],
    }


def write_script(old):
    if FAKE:
        return fake_script()
    return ask_gemini(build_prompt(old))


def clean_narration_for_display(text):
    return re.sub(r"\s*\[pause\]\s*", " ", str(text), flags=re.I).strip()


def split_for_pauses(text):
    raw = [c.strip() for c in re.split(r"\[pause\]", str(text), flags=re.I) if re.search(r"[A-Za-z0-9]", c)]
    if not raw:
        return [clean_narration_for_display(text) or "..."]
    if len(raw) > 3:
        raw = [raw[0], raw[1], " ".join(raw[2:])]
    return raw


def probe_duration(path):
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]
        )
    )


def make_silence(path, sec):
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi",
            "-i", "anullsrc=r=24000:cl=mono", "-t", f"{sec:.3f}",
            "-c:a", "libmp3lame", "-b:a", "48k", path,
        ],
        check=True,
    )


def generate_sfx_wav(sfx_type, dur, out_wav):
    sfx = (sfx_type or "none").lower().strip()
    if sfx == "none" or dur <= 0.2:
        return None
    d = f"{dur:.3f}"
    if sfx == "underwater":
        filt = f"anoisesrc=color=brown:duration={d}:amplitude=0.14,lowpass=f=220,aecho=0.8:0.6:400:0.25"
    elif sfx == "sonar":
        filt = f"aevalsrc=0.10*sin(2*PI*520*t)*exp(-4.5*mod(t\\,4.5))*gt(mod(t\\,4.5)\\,0.4):s=24000:d={d},lowpass=f=1200"
    elif sfx == "wind":
        filt = f"anoisesrc=color=pink:duration={d}:amplitude=0.08,bandpass=f=360:width_type=h:w=220"
    elif sfx == "rain":
        filt = f"anoisesrc=color=white:duration={d}:amplitude=0.035,highpass=f=900,lowpass=f=3800"
    elif sfx == "heartbeat":
        filt = f"aevalsrc=0.18*sin(2*PI*58*t)*(exp(-18*mod(t\\,1.2))+0.65*exp(-18*mod(t+0.92\\,1.2))):s=24000:d={d},lowpass=f=140"
    elif sfx == "rumble":
        filt = f"anoisesrc=color=brown:duration={d}:amplitude=0.17,lowpass=f=95"
    elif sfx == "whoosh":
        filt = f"anoisesrc=color=pink:duration={d}:amplitude=0.09,lowpass=f=480,afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.2, dur - 0.8):.3f}:d=0.8"
    elif sfx == "pulse":
        filt = f"aevalsrc=0.06*sin(2*PI*110*t)*(0.5+0.5*sin(2*PI*0.35*t)):s=24000:d={d},lowpass=f=320"
    else:
        return None
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", filt, "-ac", "1", "-ar", "24000", out_wav],
            check=True,
        )
        return out_wav
    except Exception:
        return None


def speak_chunk(text, voice, rate, pitch, path):
    import edge_tts

    async def run():
        words = []
        com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
        with open(path, "wb") as f:
            async for c in com.stream():
                if c["type"] == "audio":
                    f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    s = c["offset"] / 1e7
                    words.append((s, s + c["duration"] / 1e7, c["text"]))
        return words

    err = None
    for attempt in range(4):
        try:
            return asyncio.run(run())
        except Exception as e:
            err = e
            time.sleep(8 * (attempt + 1))
    raise SystemExit(f"Voiceover failed: {err}")


def speak(text, voice, rate, pitch, out_path, work_prefix):
    display_text = clean_narration_for_display(text)
    if FAKE:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "5.5", out_path],
            check=True,
        )
        words = display_text.split()
        caps = []
        chunk_count = max(1, math.ceil(len(words) / 7))
        span = 5.0 / chunk_count
        for i in range(0, len(words), 7):
            idx = i // 7
            caps.append((idx * span + 0.15, (idx + 1) * span + 0.15, " ".join(words[i : i + 7])))
        return caps

    chunks = split_for_pauses(text)
    gap_sec = 0.56
    all_words = []
    concat_files = []
    offset = 0.0

    for idx, chunk in enumerate(chunks):
        cpath = f"{work_prefix}_c{idx}.mp3"
        wlist = speak_chunk(chunk, voice, rate, pitch, cpath)
        for s, e, w in wlist:
            all_words.append((s + offset, e + offset, w))
        cdur = probe_duration(cpath)
        concat_files.append(cpath)
        offset += cdur
        if idx < len(chunks) - 1:
            gpath = f"{work_prefix}_g{idx}.mp3"
            make_silence(gpath, gap_sec)
            concat_files.append(gpath)
            offset += gap_sec

    if len(concat_files) == 1:
        shutil.copyfile(concat_files[0], out_path)
    else:
        list_path = f"{work_prefix}_alist.txt"
        with open(list_path, "w", encoding="utf-8") as f:
            for p in concat_files:
                f.write(f"file '{os.path.abspath(p)}'\n")
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", list_path, "-c:a", "libmp3lame", "-b:a", "96k", out_path],
            check=True,
        )

    caps = []
    for i in range(0, len(all_words), 7):
        g = all_words[i : i + 7]
        caps.append((g[0][0], g[-1][1], " ".join(w[2] for w in g)))
    return caps


def download_file(url, dest, timeout=60):
    try:
        with requests.get(url, headers=UA, stream=True, timeout=timeout) as r:
            if not r.ok:
                return False
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
        return os.path.exists(dest) and os.path.getsize(dest) > 10_000
    except Exception:
        return False


def pick_pexels_video_file(video_files):
    landscape = [
        vf for vf in video_files
        if vf.get("file_type") == "video/mp4"
        and vf.get("width", 0) >= vf.get("height", 0)
        and vf.get("width", 0) >= 960
    ]
    if not landscape:
        landscape = [vf for vf in video_files if vf.get("file_type") == "video/mp4" and vf.get("width", 0) >= 640]
    if not landscape:
        return None
    # Prefer crisp 1280px–1920px HD without grabbing huge 4K files.
    landscape.sort(key=lambda vf: (0 if 1200 <= vf.get("width", 0) <= 1920 else 1, abs(vf.get("width", 0) - 1280)))
    return landscape[0].get("link")


def fetch_pexels_media(queries, seen_ids, out_prefix, max_items=2):
    """Fetch up to max_items real HD video clips (falling back to HD photos) from Pexels."""
    if not PEXELS_API_KEY:
        return [], []
    headers = {"Authorization": PEXELS_API_KEY}
    media, credits = [], []
    used_here = set()

    # Pass 1: real HD landscape video clips
    for q in queries:
        if len(media) >= max_items:
            break
        try:
            r = requests.get(
                "https://api.pexels.com/videos/search",
                headers=headers,
                timeout=25,
                params={"query": q, "orientation": "landscape", "size": "medium", "per_page": 15},
            )
            videos = r.json().get("videos", []) if r.ok else []
        except Exception:
            videos = []
        rng.shuffle(videos)
        for v in videos:
            vid = f"pv:{v.get('id')}"
            if vid in seen_ids or vid in used_here or v.get("duration", 0) < 4:
                continue
            link = pick_pexels_video_file(v.get("video_files") or [])
            if not link:
                continue
            dest = f"{out_prefix}_{len(media)}.mp4"
            if download_file(link, dest, timeout=90):
                used_here.add(vid)
                seen_ids.add(vid)
                author = (v.get("user") or {}).get("name", "Pexels creator")
                media.append(("video", dest))
                credits.append(f"Pexels Video: {author} ({v.get('url', '')})")
                if len(media) >= max_items:
                    break

    # Pass 2: fill remaining slots with HD landscape Pexels photos
    for q in queries:
        if len(media) >= max_items:
            break
        try:
            r = requests.get(
                "https://api.pexels.com/v1/search",
                headers=headers,
                timeout=25,
                params={"query": q, "orientation": "landscape", "size": "large", "per_page": 15},
            )
            photos = r.json().get("photos", []) if r.ok else []
        except Exception:
            photos = []
        rng.shuffle(photos)
        for ph in photos:
            pid = f"pp:{ph.get('id')}"
            if pid in seen_ids or pid in used_here or ph.get("width", 0) < 900:
                continue
            src = ph.get("src") or {}
            link = src.get("large2x") or src.get("landscape") or src.get("large")
            if not link:
                continue
            dest = f"{out_prefix}_{len(media)}.jpg"
            if download_file(link, dest, timeout=60):
                used_here.add(pid)
                seen_ids.add(pid)
                media.append(("photo", dest))
                credits.append(f"Pexels Photo: {ph.get('photographer', 'Pexels creator')} ({ph.get('url', '')})")
                if len(media) >= max_items:
                    break

    return media, credits


def pick_pixabay_video_url(videos_dict):
    """Pick best landscape HD MP4 (prefer 1280px–1920px)."""
    if not isinstance(videos_dict, dict):
        return None
    candidates = []
    for key in ("medium", "large", "small"):
        info = videos_dict.get(key) or {}
        url = info.get("url")
        w, h = info.get("width", 0), info.get("height", 0)
        if url and w >= h and w >= 640:
            candidates.append((0 if 1200 <= w <= 1920 else 1, abs(w - 1280), url))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][2]


def fetch_pixabay_media(queries, seen_ids, out_prefix, max_items=2):
    """Fetch up to max_items real HD landscape videos (falling back to HD photos) from Pixabay."""
    if not PIXABAY_API_KEY:
        return [], []
    media, credits = [], []
    used_here = set()

    # Pass 1: real HD landscape video clips
    for q in queries:
        if len(media) >= max_items:
            break
        try:
            r = requests.get(
                "https://pixabay.com/api/videos/",
                headers=UA,
                timeout=25,
                params={"key": PIXABAY_API_KEY, "q": q, "per_page": 15, "safesearch": "true"},
            )
            hits = r.json().get("hits", []) if r.ok else []
        except Exception:
            hits = []
        rng.shuffle(hits)
        for v in hits:
            vid = f"pbv:{v.get('id')}"
            if vid in seen_ids or vid in used_here or v.get("duration", 0) < 4:
                continue
            link = pick_pixabay_video_url(v.get("videos"))
            if not link:
                continue
            dest = f"{out_prefix}_pb_{len(media)}.mp4"
            if download_file(link, dest, timeout=90):
                used_here.add(vid)
                seen_ids.add(vid)
                media.append(("video", dest))
                credits.append(f"Pixabay Video: {v.get('user', 'Pixabay creator')} ({v.get('pageURL', '')})")
                if len(media) >= max_items:
                    break

    # Pass 2: fill remaining slots with horizontal HD photos
    for q in queries:
        if len(media) >= max_items:
            break
        try:
            r = requests.get(
                "https://pixabay.com/api/",
                headers=UA,
                timeout=25,
                params={
                    "key": PIXABAY_API_KEY,
                    "q": q,
                    "image_type": "photo",
                    "orientation": "horizontal",
                    "min_width": 900,
                    "per_page": 15,
                    "safesearch": "true",
                },
            )
            hits = r.json().get("hits", []) if r.ok else []
        except Exception:
            hits = []
        rng.shuffle(hits)
        for ph in hits:
            pid = f"pbp:{ph.get('id')}"
            if pid in seen_ids or pid in used_here:
                continue
            link = ph.get("largeImageURL") or ph.get("webformatURL")
            if not link:
                continue
            dest = f"{out_prefix}_pb_{len(media)}.jpg"
            if download_file(link, dest, timeout=60):
                used_here.add(pid)
                seen_ids.add(pid)
                media.append(("photo", dest))
                credits.append(f"Pixabay Photo: {ph.get('user', 'Pixabay creator')} ({ph.get('pageURL', '')})")
                if len(media) >= max_items:
                    break

    return media, credits


def fetch_wikimedia_fallback(queries, seen_ids, out_prefix, max_items=2):
    """Fallback real photography from Wikimedia Commons when Pexels key is unset or finds nothing."""
    media, credits = [], []
    for q in queries:
        if len(media) >= max_items:
            break
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers=UA,
                timeout=25,
                params={
                    "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                    "gsrsearch": f"{q} filetype:bitmap", "gsrlimit": 15, "prop": "imageinfo",
                    "iiprop": "url|extmetadata|size", "iiurlwidth": 1600,
                },
            )
            pages = list(r.json().get("query", {}).get("pages", {}).values())
        except Exception:
            pages = []
        rng.shuffle(pages)
        for p in pages:
            title = p.get("title", "")
            wid = f"wm:{title}"
            if wid in seen_ids:
                continue
            info = (p.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            lic = meta.get("LicenseShortName", {}).get("value", "")
            if info.get("width", 0) < 900:
                continue
            if not re.match(r"(CC0|CC BY|Public domain)", lic, re.I) or re.search(r"\bN[CD]\b", lic):
                continue
            url = info.get("thumburl") or info.get("url")
            if not url:
                continue
            dest = f"{out_prefix}_wm_{len(media)}.jpg"
            try:
                raw = requests.get(url, headers=UA, timeout=45).content
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                img.save(dest, quality=92)
            except Exception:
                continue
            seen_ids.add(wid)
            artist = re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "unknown")).strip()
            media.append(("photo", dest))
            credits.append(f"Wikimedia: {title[5:]} by {artist} ({lic}) {info.get('descriptionurl', '')}")
            if len(media) >= max_items:
                break
    return media, credits


def make_fake_media(out_prefix, idx):
    """Synthesize dark atmospheric ocean-like clips for offline testing."""
    colors = [("0x041424", "0x0a3048"), ("0x07121e", "0x132a3e")]
    c1, c2 = colors[idx % len(colors)]
    dest = f"{out_prefix}_fake.mp4"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", f"color=c={c1}:s={W}x{H}:r={FPS}:d=7",
            "-f", "lavfi", "-i", f"color=c={c2}:s={W}x{H}:r={FPS}:d=7",
            "-filter_complex",
            "[0:v][1:v]blend=all_expr='A*(0.4+0.35*sin(Y/120+T*0.8))+B*(0.6-0.35*sin(Y/120+T*0.8))',noise=alls=8:allf=t[v]",
            "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", dest,
        ],
        check=True,
    )
    return [("video", dest)], ["Offline synthetic clip"]


def build_scene_hud_png(scene, start_clock, out_png):
    """Transparent RGBA HUD overlay (sleek top-left badge + optional subtle sonar arcs or depth scale + marine snow)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    style = (scene.get("overlay_style") or "none").lower()
    grade = (scene.get("grade") or "abyss").lower()
    accent = (230, 57, 70) if grade == "crimson_alert" else (180, 224, 240)

    # Subtle static marine snow dust specks (blended softly over footage)
    r = random.Random(int(scene.get("scene_number") or 1) * 131 + 7)
    for _ in range(38):
        x, y = r.uniform(0, W), r.uniform(0, H)
        rad = r.uniform(1.0, 2.6)
        al = r.randint(25, 78)
        d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(235, 245, 255, al))

    # Minimalist sonar arcs (right-center/subtle)
    if style == "sonar":
        cx, cy = int(W * 0.22), int(H * 0.56)
        for rad, al in ((90, 62), (160, 48), (235, 36), (315, 24)):
            d.arc((cx - rad, cy - rad, cx + rad, cy + rad), start=300, end=60, fill=(220, 238, 248, al), width=2)

    # Minimalist depth/metric vertical ruler on right side
    elif style == "depth_scale":
        rx = W - 64
        d.line((rx, 150, rx, 510), fill=(220, 236, 246, 85), width=2)
        for yy in range(150, 511, 45):
            tl = 16 if (yy - 150) % 90 == 0 else 8
            d.line((rx - tl, yy, rx, yy), fill=(220, 236, 246, 105), width=2)
        dl = str(scene.get("depth_label") or "").strip()
        if dl:
            d.rounded_rectangle((rx - 140, 314, rx - 22, 348), radius=6, fill=(4, 10, 18, 175), outline=accent + (170,), width=1)
            d.text((rx - 81, 331), dl[:12], font=font(17), fill=(245, 248, 252, 235), anchor="mm")

    # Top-left minimal chapter badge
    mm = int(start_clock // 60)
    ss = int(start_clock % 60)
    ch = (scene.get("chapter_label") or f"SCENE {scene.get('scene_number', 1)}").upper()[:24]
    badge = f"{mm}:{ss:02d}  •  {ch}"
    bw = max(165, len(badge) * 10 + 36)
    d.rounded_rectangle((46, 32, 46 + bw, 62), radius=15, fill=(6, 10, 16, 185), outline=(225, 235, 245, 85), width=1)
    d.ellipse((59, 43, 67, 51), fill=accent + (235,))
    d.text((76, 47), badge, font=font(14), fill=(238, 244, 248, 235), anchor="lm")

    img.save(out_png)
    return out_png


def ass_time(sec):
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_escape(text):
    return str(text).replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def write_scene_ass(scene, caps, dur, out_ass):
    """Crisp cinema-grade ASS captions + subtle kinetic top-left on-screen text."""
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {W}",
        f"PlayResY: {H}",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Sub,DejaVu Sans,31,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0.4,0,1,2.8,1.2,2,90,90,42,1",
        "Style: Title,DejaVu Sans,34,&H00F8FAFC,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0.8,0,1,2.4,1.6,7,48,48,74,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    on_text = str(scene.get("on_screen_text") or "").strip()
    if on_text:
        end_t = min(dur - 0.3, max(3.6, dur * 0.65))
        lines.append(f"Dialogue: 1,{ass_time(0.25)},{ass_time(end_t)},Title,,0,0,0,,{{\\fad(450,550)}}{ass_escape(on_text)}")
    for s, e, txt in caps:
        lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e + 0.25)},Sub,,0,0,0,,{{\\fad(80,100)}}{ass_escape(txt)}")
    with open(out_ass, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out_ass


def render_subshot(item_type, path, shot_dur, grade_filter, zoom_in, out_mp4):
    """Normalize a single Pexels video clip or photo into 1280x720@24fps with Depth-Theory grading."""
    frames = max(int(round(shot_dur * FPS)), FPS)
    if item_type == "video":
        vf = (
            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
            f"setsar=1,{grade_filter},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", path,
            "-t", f"{shot_dur:.3f}", "-vf", vf, "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_mp4,
        ]
    else:
        zexpr = (
            f"min(1.0+0.0009*on\\,1.14)"
            if zoom_in
            else f"max(1.14-0.0009*on\\,1.0)"
        )
        vf = (
            f"scale=1600:-1,zoompan=z='{zexpr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={W}x{H}:fps={FPS},setsar=1,{grade_filter},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-i", path,
            "-t", f"{shot_dur:.3f}", "-vf", vf, "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_mp4,
        ]
    subprocess.run(cmd, check=True)
    return out_mp4


def render_scene_visuals(i, scene, media, exact_dur, grade_key):
    """Build scene base video from 1 or 2 real HD shots with smooth crossfade."""
    grade_filter = GRADES.get(grade_key, GRADES["abyss"])
    if not media:
        # Solid deep abyss fallback if all APIs are unreachable.
        out = f"work/{i}_base.mp4"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                "-i", f"color=c=0x050e18:s={W}x{H}:r={FPS}:d={exact_dur:.3f}",
                "-vf", f"noise=alls=6:allf=t,{grade_filter},format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", out,
            ],
            check=True,
        )
        return out

    if len(media) >= 2 and exact_dur >= 6.0:
        fade = 0.45
        d1 = exact_dur * 0.5 + fade * 0.5
        d2 = exact_dur * 0.5 + fade * 0.5
        s1 = render_subshot(media[0][0], media[0][1], d1, grade_filter, True, f"work/{i}_s1.mp4")
        s2 = render_subshot(media[1][0], media[1][1], d2, grade_filter, False, f"work/{i}_s2.mp4")
        out = f"work/{i}_base.mp4"
        offset = max(0.2, d1 - fade)
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y", "-i", s1, "-i", s2,
                "-filter_complex", f"[0:v][1:v]xfade=transition=fade:duration={fade:.2f}:offset={offset:.3f},format=yuv420p[v]",
                "-map", "[v]", "-t", f"{exact_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out,
            ],
            check=True,
        )
        return out

    return render_subshot(media[0][0], media[0][1], exact_dur, grade_filter, i % 2 == 0, f"work/{i}_base.mp4")


def render_thumbnail(script, base_mp4):
    """Depth-Theory signature thumbnail: stark monochrome contrast + marine snow + bold white & crimson hook + curved red arrow."""
    raw_jpg = "work/thumb_raw.jpg"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", "1.5", "-i", base_mp4, "-frames:v", "1", raw_jpg],
        check=True,
    )
    img = ImageOps.fit(Image.open(raw_jpg).convert("RGB"), (W, H))
    gray = ImageOps.grayscale(img)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    gray = ImageEnhance.Contrast(gray).enhance(1.32)
    gray = ImageEnhance.Brightness(gray).enhance(0.92)
    gray = gray.filter(ImageFilter.UnsharpMask(radius=1.8, percent=110, threshold=4))
    frame = gray.convert("RGBA")

    # Dark dramatic vignette + subtle marine snow + sonar arc
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    for yy in range(210):
        al = int(205 * (1 - yy / 210))
        d.line((0, yy, W, yy), fill=(0, 0, 0, al))
    r = random.Random(42)
    for _ in range(95):
        x, y = r.uniform(0, W), r.uniform(0, H)
        rad = r.uniform(1.0, 2.8)
        d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(255, 255, 255, r.randint(30, 115)))
    for rad, al in ((130, 75), (210, 58), (290, 42)):
        d.arc((220 - rad, 520 - rad, 220 + rad, 520 + rad), start=300, end=50, fill=(235, 240, 245, al), width=3)

    # Bold curved crimson arrow pointing toward lower-left diver/subject focal zone
    pts = []
    for k in range(30):
        u = k / 29.0
        # Quadratic bezier from (430, 175) -> ctrl (235, 245) -> (185, 455)
        bx = (1 - u) ** 2 * 430 + 2 * (1 - u) * u * 235 + u ** 2 * 185
        by = (1 - u) ** 2 * 175 + 2 * (1 - u) * u * 245 + u ** 2 * 455
        pts.append((bx, by))
    d.line(pts, fill=(230, 45, 58, 250), width=11, joint="curve")
    ex, ey = pts[-1]
    d.polygon([(ex, ey + 14), (ex - 22, ey - 22), (ex + 22, ey - 16)], fill=(230, 45, 58, 255))

    # Bold ALL-CAPS top hook with crimson red highlight word(s)
    hook = (script.get("thumbnail_hook") or "DON'T DIVE DEEPER..").upper().strip()
    red_part = (script.get("thumbnail_red_word") or "").upper().strip()
    f_hook = font(84)
    total_w = d.textlength(hook, font=f_hook)
    if total_w > W - 96:
        f_hook = font(66)
        total_w = d.textlength(hook, font=f_hook)
    x_cur = (W - total_w) / 2
    y_pos = 34
    if red_part and red_part in hook:
        before, _, after = hook.partition(red_part)
        for seg, col in ((before, (255, 255, 255, 255)), (red_part, (238, 46, 62, 255)), (after, (255, 255, 255, 255))):
            if seg:
                d.text((x_cur, y_pos), seg, font=f_hook, fill=col, stroke_width=6, stroke_fill=(0, 0, 0, 255))
                x_cur += d.textlength(seg, font=f_hook)
    else:
        d.text((W // 2, y_pos), hook, font=f_hook, fill=(255, 255, 255, 255), anchor="ma", stroke_width=6, stroke_fill=(0, 0, 0, 255))

    final = Image.alpha_composite(frame, ov).convert("RGB")
    final.save("output/thumbnail.jpg", quality=93)


def render_scene(i, scene, start_clock, seen_ids, voice, rate, pitch):
    queries = scene.get("pexels_queries") or [TITLE]
    if isinstance(queries, str):
        queries = [queries]
    queries = [str(q).strip() for q in queries if str(q).strip()] or [TITLE]

    if FAKE:
        media, credits = make_fake_media(f"work/{i}", i)
    else:
        media, credits = [], []
        if PIXABAY_API_KEY:
            pb_media, pb_credits = fetch_pixabay_media(queries, seen_ids, f"work/{i}_pb", max_items=2)
            media += pb_media
            credits += pb_credits
        if len(media) < 2 and PEXELS_API_KEY:
            px_media, px_credits = fetch_pexels_media(queries, seen_ids, f"work/{i}_px", max_items=2 - len(media))
            media += px_media
            credits += px_credits
        if len(media) < 1:
            wm_media, wm_credits = fetch_wikimedia_fallback(queries, seen_ids, f"work/{i}_wm", max_items=2)
            media += wm_media
            credits += wm_credits

    voiceover_text = scene.get("voiceover") or scene.get("narration") or ""
    voice_mp3 = f"work/{i}_vo.mp3"
    caps = speak(voiceover_text, voice, rate, pitch, voice_mp3, f"work/{i}")
    dur = probe_duration(voice_mp3) + 0.85
    frames = max(int(round(dur * FPS)), FPS)
    exact_dur = frames / FPS

    grade_key = (scene.get("grade") or "abyss").lower()
    base_mp4 = render_scene_visuals(i, scene, media, exact_dur, grade_key)
    hud_png = build_scene_hud_png(scene, start_clock, f"work/{i}_hud.png")
    ass_path = write_scene_ass(scene, caps, exact_dur, f"work/{i}.ass")
    sfx_wav = generate_sfx_wav(scene.get("sfx_type", "none"), exact_dur, f"work/{i}_sfx.wav")

    fade_out_st = max(0.2, exact_dur - 0.35)
    bar_col = "0xe63946" if grade_key == "crimson_alert" else "0x5ec6e0"
    esc_ass = ass_path.replace("\\", "/").replace(":", "\\:")
    vchain = (
        f"[0:v][1:v]overlay=0:0,"
        f"drawbox=x=0:y={H - 4}:w='iw*min(1,t/{exact_dur:.3f})':h=4:color={bar_col}@0.95:t=fill,"
        f"ass='{esc_ass}',"
        f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_st:.3f}:d=0.35,format=yuv420p[vout]"
    )

    out_mp4 = f"work/{i}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", base_mp4, "-i", hud_png, "-i", voice_mp3]
    if sfx_wav:
        cmd += [
            "-i", sfx_wav,
            "-filter_complex",
            f"{vchain};[2:a]apad[vo];[3:a]volume=0.14[fx];[vo][fx]amix=inputs=2:duration=first:dropout_transition=0[aout]",
            "-map", "[vout]", "-map", "[aout]",
        ]
    else:
        cmd += ["-filter_complex", f"{vchain};[2:a]apad[aout]", "-map", "[vout]", "-map", "[aout]"]
    cmd += [
        "-t", f"{exact_dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2",
        out_mp4,
    ]
    subprocess.run(cmd, check=True)
    src_summary = "+".join(m[0] for m in media) if media else "abyss-fallback"
    print(f"scene {i + 1} [{src_summary} | grade={grade_key} | sfx={scene.get('sfx_type', 'none')}] done ({exact_dur:.1f}s)", flush=True)
    return exact_dur, credits, base_mp4


def format_youtube_txt(script, chapters, credits, clock):
    scene_blocks = []
    for s in script.get("scenes", []):
        num = s.get("scene_number", "?")
        ts = s.get("timestamp", "")
        scene_blocks.append(
            "\n".join(
                [
                    f"### SCENE {num} ({ts}) — {s.get('chapter_label', '')}",
                    f"VOICEOVER:\n{s.get('voiceover') or s.get('narration') or ''}",
                    f"VISUAL DESCRIPTION:\n{s.get('visual_description', '')}",
                    f"PEXELS QUERIES: {', '.join(s.get('pexels_queries') or [])}",
                    f"GRADE / OVERLAY: {s.get('grade', 'abyss')} / {s.get('overlay_style', 'none')}",
                    f"ON-SCREEN TEXT:\n{s.get('on_screen_text', '')}",
                    f"SOUND DESIGN:\n{s.get('sound_design', '')} [sfx: {s.get('sfx_type', 'none')}]",
                ]
            )
        )
    return (
        f"1. DOCUMENTARY TITLE\n{script.get('youtube_title', TITLE)}\n\n"
        f"THUMBNAIL HOOK\n{script.get('thumbnail_hook', '')} (red: {script.get('thumbnail_red_word', '')})\n\n"
        f"2. MAIN CONCEPT\n{script.get('main_concept', '')}\n\n"
        f"3. OPENING HOOK\n{script.get('opening_hook', '')}\n\n"
        f"YOUTUBE DESCRIPTION\n{script.get('description', '')}\n\n"
        f"CHAPTERS (Total: {int(clock // 60)}:{int(clock % 60):02d})\n" + "\n".join(chapters) + "\n\n"
        f"FOOTAGE CREDITS\n" + ("\n".join(credits) or "none") + "\n\n"
        f"SCENE-BY-SCENE SCRIPT\n\n" + "\n\n".join(scene_blocks) + "\n\n"
        f"FINAL CONCLUSION\n{script.get('conclusion', '')}\n\n"
        f"TAGS\n" + ", ".join(script.get("tags", [])) + "\n"
    )


def main():
    if not TITLE:
        raise SystemExit("TITLE is empty")
    os.makedirs("work", exist_ok=True)
    os.makedirs("output", exist_ok=True)
    if not FAKE and not PIXABAY_API_KEY and not PEXELS_API_KEY:
        print("WARNING: Neither PIXABAY_API_KEY nor PEXELS_API_KEY is set — falling back to Wikimedia Commons photos. Add free PIXABAY_API_KEY secret for real HD B-roll video!", flush=True)

    history = load_history()
    key = hashlib.sha1(" ".join(TITLE.lower().split()).encode()).hexdigest()[:12]
    old = history.get(key, [])
    seen_ids = {m for o in old for m in o.get("media", [])}

    script = write_script(old)
    with open("output/script.json", "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=2)

    voice = pick_voice(old)
    rate = f"{rng.randrange(-8, -3):+d}%"
    pitch = "-2Hz"
    print(f"Voice: {voice} (rate={rate}, pitch={pitch}) | Target: {MINUTES}m", flush=True)

    chapters, credits, clock = [], [], 0.0
    scenes = script["scenes"]
    thumb_base = None
    for i, scene in enumerate(scenes):
        ts = f"{int(clock // 60)}:{int(clock % 60):02d}"
        lbl = (scene.get("chapter_label") or f"Scene {i + 1}").strip()
        chapters.append(f"{ts} {lbl}")
        elapsed, scene_credits, base_mp4 = render_scene(i, scene, clock, seen_ids, voice, rate, pitch)
        if i == 0:
            thumb_base = base_mp4
        credits += scene_credits
        clock += elapsed

    if thumb_base:
        render_thumbnail(script, thumb_base)

    with open("work/list.txt", "w", encoding="utf-8") as f:
        f.writelines(f"file '{i}.mp4'\n" for i in range(len(scenes)))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", "work/list.txt", "-c", "copy", "-movflags", "+faststart", "output/video.mp4"],
        check=True,
    )

    with open("output/youtube.txt", "w", encoding="utf-8") as f:
        f.write(format_youtube_txt(script, chapters, credits, clock))

    history[key] = old + [
        {
            "voice": voice,
            "minutes": MINUTES,
            "media": sorted(seen_ids)[-200:],
            "opening": clean_narration_for_display(scenes[0].get("voiceover") or scenes[0].get("narration") or "")[:160],
            "headings": " | ".join(str(s.get("on_screen_text", "")) for s in scenes),
        }
    ]
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=1)

    print(f"Done! Duration: {clock:.1f}s, Footage credits: {len(credits)}", flush=True)


if __name__ == "__main__":
    main()

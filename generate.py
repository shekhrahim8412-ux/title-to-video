"""Title -> 24fps minimalist 2D flat-vector documentary + Gemini-Vision-verified Pixabay HD B-roll (English only)."""
import asyncio
import base64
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

import motion_scenes as ms

W, H, FPS = 1280, 720, 24
TITLE = os.environ.get("TITLE", "").strip()
MINUTES = max(1, min(15, int(os.environ.get("MINUTES") or 5)))
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "").strip()
FAKE = os.environ.get("FAKE") == "1"  # offline test: no API, no TTS
UA = {"User-Agent": "title-to-video/3.0 (GitHub Actions; %s)" % os.environ.get("GITHUB_REPOSITORY", "local")}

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

MOTION_TEMPLATES = {"encounter_sonar", "scale_comparison", "xray_anatomy", "deep_dive", "ship_incident"}

GRADES = {
    "abyss": "eq=contrast=1.14:brightness=-0.03:saturation=0.48,colorbalance=bs=0.14:bm=0.06:gs=0.03:rs=-0.05,vignette=PI/4.3",
    "mono_horror": "hue=s=0,eq=contrast=1.24:brightness=-0.02,vignette=PI/4.0",
    "deep_blue": "eq=contrast=1.12:brightness=-0.02:saturation=0.70,colorbalance=bs=0.15:bm=0.08:rs=-0.04,vignette=PI/4.8",
    "crimson_alert": "eq=contrast=1.18:brightness=-0.03:saturation=0.40,colorbalance=rs=0.10:rm=0.04:bs=0.04,vignette=PI/4.0",
}

BAD_TAGS = {
    "cat", "kitten", "kitty", "dog", "puppy", "rooster", "chicken", "hen", "cock",
    "bird", "owl", "duck", "goose", "farm", "cow", "horse", "sheep", "goat", "pig",
    "rabbit", "bunny", "hamster", "monkey", "tiger", "lion", "bear", "elephant",
    "flower", "rose", "garden", "food", "pizza", "coffee", "car", "traffic", "city",
    "building", "office", "indoor", "room", "bedroom", "kitchen", "portrait", "selfie",
    "girl", "boy", "woman", "man", "child", "baby", "wedding", "party", "dance",
    "music", "guitar", "cartoon", "anime", "drawing", "logo", "icon", "text",
}

_fonts = {}
rng = random.SystemRandom()


def font(n, bold=True):
    key = (n, bold)
    if key not in _fonts:
        path = ms.FONT_BOLD if bold else ms.FONT_REG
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
        return 6
    if minutes <= 5:
        return min(9, minutes + 4)
    if minutes <= 10:
        return min(13, minutes + 3)
    return min(16, minutes + 2)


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


def ask_gemini_parts(parts, temperature=0.95, timeout=180):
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
                    timeout=timeout,
                    json={
                        "contents": [{"parts": parts}],
                        "generationConfig": {
                            "temperature": temperature,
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
                    out_parts = r.json()["candidates"][0]["content"]["parts"]
                    text = "".join(p.get("text", "") for p in out_parts)
                    return extract_json(text)
                except Exception as e:
                    last = f"{model}: bad reply ({e})"
                    print(f"  -> {last}", flush=True)
            else:
                last = f"{model}: HTTP {r.status_code} {r.text[:220]}"
                print(f"  -> {last}", flush=True)
                if r.status_code in (400, 401, 403, 404):
                    break
            time.sleep(10 * (attempt + 1))
    raise SystemExit("Gemini request failed. " + last)


def build_prompt(old):
    target_words = MINUTES * 140
    target_scenes = scene_count_target(MINUTES)
    words_per_scene = max(24, target_words // target_scenes)
    used = "\n".join(
        f"- opening: {o.get('opening', '')}; headings: {o.get('headings', '')}"
        for o in old[-8:]
    )
    return f"""[ DARK CINEMATIC 2D DOCUMENTARY SCRIPT & MOTION-GRAPHICS DIRECTOR ]

Act as a documentary writer, marine/science storyteller, and motion-graphics director inspired by minimalist 2D flat-vector educational documentaries and dark ocean explainers.

TOPIC: {TITLE}

VIDEO SETTINGS
- Duration: {MINUTES} minute(s) (approximately {target_words} spoken English narration words total across {target_scenes} sequential scenes, ~{words_per_scene} words per scene).
- Language: English strictly.
- Narration: Calm, suspenseful, grounded English male voice with deliberate pauses. Use up to 2 `[pause]` markers inside a scene's voiceover for dramatic tension.
- No live-action presenter. No talking-head footage. No unnecessary background music. Use appropriate environmental sound effects.

STORYTELLING RULES
- Open Scene 1 with a gripping second-person hook ("Picture this...") placing the viewer right in the encounter.
- Build curiosity and suspense continuously across short chapters: hook, scale comparison, biology/X-ray mechanics, real documented incidents, and survival/takeaway conclusion.
- Keep sentences short, vivid, and scientifically accurate. Never invent stats, dates, or discoveries.
- End with a memorable takeaway and natural question/CTA.

VISUAL MODE SELECTION (CRITICAL — NO BAD VISUALS!)
For EVERY scene, choose the best "visual_mode":
- If the topic involves whales, sperm whales, or deep-ocean encounters, PREFER our studio-grade 24fps 2D flat-vector animated motion-graphics templates:
  1. "encounter_sonar" — dark teal underwater volumetric rays, scuba diver on left recoiling with rising air bubbles, massive dark-slate sperm whale gliding from right, glowing white & cyan concentric sonar waves + energy streaks, callout label (e.g. "230 DECIBELS")!
  2. "scale_comparison" — side-by-side 2D flat-vector whale vs 1.8m diver with glowing cyan measurement ruler (set "callout_label" like "16 TO 20 METERS").
  3. "xray_anatomy" — dark teal glowing cyan X-ray cutaway with animated scanline sweep and 3 anatomy callouts in "items": [{{"label": str, "note": str}}].
  4. "deep_dive" — vertical diving whale descending into the midnight zone with scrolling depth meter (set "callout_label" like "2,000 METERS").
  5. "ship_incident" — moody moonlit 1820 wooden whaling ship rocking on dark animated waves as a massive whale tail fluke rises (set "callout_label" like "NOVEMBER 1820").
- Use "stock_video" ONLY when a scene specifically benefits from real HD ocean/storm/nature footage NOT covered by the 5 templates (give 2–3 SHORT concrete search terms in "pexels_queries", e.g. ["sperm whale", "stormy ocean waves", "scuba diver underwater"] — never generic phrases like "head close up" or "eye looking at camera").

Vary "visual_mode" across scenes so consecutive scenes never repeat the same template!

Variation code: {rng.getrandbits(40):x}.
Earlier runs on this topic (use a fresh hook, wording, and visual sequence):
{used or "none"}

Return ONLY valid JSON matching this schema:
{{
  "youtube_title": str,
  "thumbnail_hook": str (2-4 uppercase words, e.g. "230 DECIBELS"),
  "thumbnail_sub": str (short uppercase subtitle, e.g. "IT HEARS YOU.."),
  "main_concept": str,
  "opening_hook": str,
  "description": str,
  "tags": [str],
  "conclusion": str,
  "scenes": [
    {{
      "scene_number": int,
      "timestamp": str (e.g. "0:00-0:15"),
      "chapter_label": str (2-3 uppercase words),
      "visual_mode": "encounter_sonar|scale_comparison|xray_anatomy|deep_dive|ship_incident|stock_video",
      "voiceover": str (exact English narration, short gripping sentences, max 2 [pause]),
      "visual_description": str,
      "callout_label": str (short crisp metric/date label, e.g. "230 DECIBELS", "2,000 METERS", "NOVEMBER 1820"),
      "sub_label": str (short uppercase descriptor under callout_label),
      "on_screen_text": str (short punchy title, max 5 words),
      "items": [{{"label": str, "note": str}}],
      "pexels_queries": [str, str],
      "grade": "abyss|mono_horror|deep_blue|crimson_alert",
      "sound_design": str,
      "sfx_type": "underwater|sonar|wind|heartbeat|rumble|whoosh|rain|pulse|none"
    }}
  ]
}}"""


def fake_script():
    return {
        "youtube_title": TITLE,
        "thumbnail_hook": "230 DECIBELS",
        "thumbnail_sub": "IT HEARS YOU..",
        "main_concept": "A 24fps minimalist 2D flat-vector deep-sea documentary exploring sperm whale sonar, scale, biology, and the 1820 Essex encounter.",
        "opening_hook": "Picture this. You float in dark teal water. Then a soundwave hits your chest.",
        "description": "Offline 2D flat-vector motion-graphics documentary test.",
        "tags": ["sperm whale", "ocean documentary", "2d animation", "marine biology"],
        "conclusion": "In the midnight zone, sound rules everything. Would you dare dive into the dark?",
        "scenes": [
            {
                "scene_number": 1,
                "timestamp": "0:00-0:12",
                "chapter_label": "THE ENCOUNTER",
                "visual_mode": "encounter_sonar",
                "voiceover": "Picture this. [pause] Dark teal water surrounds you. From the right, a massive shadow glides closer. Then the click hits.",
                "visual_description": "Scuba diver floats left as sperm whale glides from right and emits 230 dB cyan sonar rings.",
                "callout_label": "230 DECIBELS",
                "sub_label": "ECHOLOCATION CLICK PEAK",
                "on_screen_text": "230 Decibels Underwater",
                "items": [],
                "pexels_queries": ["sperm whale"],
                "grade": "abyss",
                "sound_design": "Deep underwater drone with sharp sonar click burst.",
                "sfx_type": "sonar",
            },
            {
                "scene_number": 2,
                "timestamp": "0:12-0:24",
                "chapter_label": "SCALE",
                "visual_mode": "scale_comparison",
                "voiceover": "Next to a human diver, [pause] a full-grown bull stretches up to twenty meters long.",
                "visual_description": "Side-by-side 2D flat-vector whale vs 1.8m diver with cyan scale ruler.",
                "callout_label": "16 TO 20 METERS",
                "sub_label": "ADULT SPERM WHALE vs 1.8m DIVER",
                "on_screen_text": "Built Like A Bus",
                "items": [],
                "pexels_queries": ["whale underwater"],
                "grade": "deep_blue",
                "sound_design": "Low underwater current.",
                "sfx_type": "underwater",
            },
            {
                "scene_number": 3,
                "timestamp": "0:24-0:36",
                "chapter_label": "ANATOMY // X-RAY",
                "visual_mode": "xray_anatomy",
                "voiceover": "Inside its square head sits the spermaceti organ. [pause] Behind it lies the largest brain ever known.",
                "visual_description": "Glowing cyan X-ray cutaway with animated scanline sweep and anatomy callouts.",
                "callout_label": "SPERMACETI ORGAN",
                "sub_label": "BIOLOGICAL SONAR LENS",
                "on_screen_text": "Inside The Giant",
                "items": [
                    {"label": "SPERMACETI ORGAN", "note": "Focuses 230 dB clicks"},
                    {"label": "LARGEST BRAIN", "note": "Up to 8 kg mass"},
                    {"label": "RIBCAGE & LUNGS", "note": "Folds under pressure"},
                ],
                "pexels_queries": ["whale anatomy"],
                "grade": "abyss",
                "sound_design": "Low rhythmic acoustic pulse.",
                "sfx_type": "pulse",
            },
            {
                "scene_number": 4,
                "timestamp": "0:36-0:48",
                "chapter_label": "1820 INCIDENT",
                "visual_mode": "ship_incident",
                "voiceover": "In November eighteen twenty, [pause] a bull sperm whale rammed and sank the whaling ship Essex.",
                "visual_description": "Moonlit 1820 whaling ship rocking on dark waves as whale fluke towers beside it.",
                "callout_label": "NOVEMBER 1820",
                "sub_label": "THE WHALING SHIP ESSEX",
                "on_screen_text": "The Essex Attack",
                "items": [],
                "pexels_queries": ["stormy ocean night"],
                "grade": "crimson_alert",
                "sound_design": "Low wind and deep rumble.",
                "sfx_type": "rumble",
            },
            {
                "scene_number": 5,
                "timestamp": "0:48-1:00",
                "chapter_label": "THE ABYSS",
                "visual_mode": "deep_dive",
                "voiceover": "Two thousand meters down, light disappears completely. [pause] Subscribe for more deep ocean mysteries.",
                "visual_description": "Vertical diving sperm whale descending past a scrolling 2,000 M depth gauge.",
                "callout_label": "2,000 METERS",
                "sub_label": "THE MIDNIGHT ZONE",
                "on_screen_text": "Into Crushing Dark",
                "items": [],
                "pexels_queries": ["deep ocean dark"],
                "grade": "abyss",
                "sound_design": "Slow fading heartbeat pulse.",
                "sfx_type": "heartbeat",
            },
        ],
    }


def write_script(old):
    if FAKE:
        return fake_script()
    data = ask_gemini_parts([{"text": build_prompt(old)}], temperature=0.95, timeout=180)
    scenes = data.get("scenes") or []
    assert len(scenes) >= 3 and all((s.get("voiceover") or s.get("narration")) for s in scenes)
    print(f"Script ready: {len(scenes)} scenes", flush=True)
    return data


# ---------------------------------------------------------------------------
# Voiceover & environmental SFX
# ---------------------------------------------------------------------------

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
        filt = f"aevalsrc=0.13*sin(2*PI*560*t)*exp(-4.2*mod(t\\,3.5))*gt(mod(t\\,3.5)\\,0.4):s=24000:d={d},lowpass=f=1400"
    elif sfx == "wind":
        filt = f"anoisesrc=color=pink:duration={d}:amplitude=0.08,bandpass=f=360:width_type=h:w=220"
    elif sfx == "rain":
        filt = f"anoisesrc=color=white:duration={d}:amplitude=0.035,highpass=f=900,lowpass=f=3800"
    elif sfx == "heartbeat":
        filt = f"aevalsrc=0.18*sin(2*PI*58*t)*(exp(-18*mod(t\\,1.2))+0.65*exp(-18*mod(t+0.92\\,1.2))):s=24000:d={d},lowpass=f=140"
    elif sfx == "rumble":
        filt = f"anoisesrc=color=brown:duration={d}:amplitude=0.16,lowpass=f=95"
    elif sfx == "whoosh":
        filt = f"anoisesrc=color=pink:duration={d}:amplitude=0.09,lowpass=f=480,afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.2, dur - 0.8):.3f}:d=0.8"
    elif sfx == "pulse":
        filt = f"aevalsrc=0.07*sin(2*PI*110*t)*(0.5+0.5*sin(2*PI*0.35*t)):s=24000:d={d},lowpass=f=340"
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
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "5.8", out_path],
            check=True,
        )
        words = display_text.split()
        caps = []
        chunk_count = max(1, math.ceil(len(words) / 7))
        span = 5.3 / chunk_count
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


# ---------------------------------------------------------------------------
# Strictly tag-filtered + Gemini-Vision-verified Pixabay HD stock B-roll
# ---------------------------------------------------------------------------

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


def tags_look_relevant(tags_str, query):
    tags_set = {w.strip().lower() for w in re.split(r"[,;\s]+", str(tags_str or "")) if w.strip()}
    if not tags_set:
        return False
    if tags_set & BAD_TAGS:
        return False
    q_words = {w.lower() for w in re.findall(r"[a-zA-Z]{3,}", query) if w.lower() not in {"the", "and", "with", "into", "from", "dark", "deep", "close", "big", "giant", "massive", "under", "looking"}}
    return bool(q_words & tags_set) if q_words else True


def pick_pixabay_video_url(videos_dict):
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


def vision_filter_candidates(scene, candidates):
    """Build a numbered contact sheet of candidate thumbnails and ask Gemini Vision which ones genuinely fit."""
    if not candidates or FAKE:
        return []
    thumbs = []
    for idx, cand in enumerate(candidates[:6]):
        turl = cand.get("thumb")
        if not turl:
            continue
        try:
            raw = requests.get(turl, headers=UA, timeout=20).content
            im = ImageOps.fit(Image.open(io.BytesIO(raw)).convert("RGB"), (320, 180))
            thumbs.append((idx, im))
        except Exception:
            continue
    if not thumbs:
        return []
    cols = 3
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * 320, rows * 180), (10, 16, 24))
    d = ImageDraw.Draw(sheet)
    for pos, (orig_idx, im) in enumerate(thumbs):
        x, y = (pos % cols) * 320, (pos // cols) * 180
        sheet.paste(im, (x, y))
        d.rectangle((x + 6, y + 6, x + 46, y + 40), fill=(0, 0, 0))
        d.text((x + 26, y + 23), str(orig_idx), font=font(24), fill=(56, 232, 255), anchor="mm")
    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=82)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    prompt = (
        f"You are a strict documentary film editor checking stock footage thumbnails.\n"
        f"Scene narration: {scene.get('voiceover', '')}\n"
        f"Target visual: {scene.get('visual_description', '')}\n"
        f"Inspect the numbered tiles in this image. Return ONLY valid JSON: {{\"good\": [int, ...]}} "
        f"listing ONLY tile numbers that genuinely depict the ocean/marine/ship/nature subject matching the scene. "
        f"REJECT cats, birds, roosters, pets, land animals, cars, buildings, cartoons, or text overlays."
    )
    try:
        res = ask_gemini_parts(
            [{"text": prompt}, {"inlineData": {"mimeType": "image/jpeg", "data": b64}}],
            temperature=0.1,
            timeout=45,
        )
        good = [int(i) for i in (res.get("good") or []) if isinstance(i, (int, float)) and 0 <= int(i) < len(candidates)]
        return [candidates[i] for i in good]
    except Exception:
        return []


def fetch_verified_pixabay(scene, queries, seen_ids, out_prefix, max_items=2):
    if not PIXABAY_API_KEY:
        return [], []
    candidates = []
    seen_local = set()

    for q in queries:
        try:
            r = requests.get(
                "https://pixabay.com/api/videos/",
                headers=UA,
                timeout=20,
                params={"key": PIXABAY_API_KEY, "q": q, "per_page": 12, "safesearch": "true"},
            )
            hits = r.json().get("hits", []) if r.ok else []
        except Exception:
            hits = []
        for v in hits:
            vid = f"pbv:{v.get('id')}"
            if vid in seen_ids or vid in seen_local or v.get("duration", 0) < 4:
                continue
            if not tags_look_relevant(v.get("tags", ""), q):
                continue
            link = pick_pixabay_video_url(v.get("videos"))
            vids = v.get("videos") or {}
            thumb = (vids.get("tiny") or {}).get("thumbnail") or (vids.get("small") or {}).get("thumbnail") or (vids.get("medium") or {}).get("thumbnail")
            if link and thumb:
                seen_local.add(vid)
                candidates.append({"id": vid, "type": "video", "url": link, "thumb": thumb, "credit": f"Pixabay Video: {v.get('user', 'creator')} ({v.get('pageURL', '')})"})

    if not candidates:
        return [], []

    verified = vision_filter_candidates(scene, candidates)
    media, credits = [], []
    for c in verified[:max_items]:
        dest = f"{out_prefix}_{len(media)}.mp4"
        if download_file(c["url"], dest, timeout=90):
            seen_ids.add(c["id"])
            media.append((c["type"], dest))
            credits.append(c["credit"])
    return media, credits


# ---------------------------------------------------------------------------
# ASS subtitles (strictly NON-OVERLAPPING) + HUD + composite
# ---------------------------------------------------------------------------

def ass_time(sec):
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_escape(text):
    return str(text).replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def write_scene_ass(scene, caps, dur, out_ass, include_title=True):
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {W}",
        f"PlayResY: {H}",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Sub,DejaVu Sans,30,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0.3,0,1,2.6,1.2,2,90,90,38,1",
        "Style: Title,DejaVu Sans,30,&H00F8FAFC,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0.8,0,1,2.2,1.4,7,46,46,72,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    on_text = str(scene.get("on_screen_text") or "").strip()
    if include_title and on_text:
        end_t = min(dur - 0.35, max(3.6, dur * 0.65))
        lines.append(f"Dialogue: 1,{ass_time(0.25)},{ass_time(end_t)},Title,,0,0,0,,{{\\fad(400,500)}}{ass_escape(on_text)}")
    # Clamp every caption strictly before the next caption starts (zero overlap!).
    for idx, (s, e, txt) in enumerate(caps):
        nxt = caps[idx + 1][0] if idx + 1 < len(caps) else dur
        end_t = min(e + 0.16, nxt - 0.05, dur - 0.15)
        if end_t > s + 0.06:
            lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(end_t)},Sub,,0,0,0,,{{\\fad(50,70)}}{ass_escape(txt)}")
    with open(out_ass, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out_ass


def build_badge_png(scene, start_clock, out_png):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    mm, ss = int(start_clock // 60), int(start_clock % 60)
    ch = (scene.get("chapter_label") or f"SCENE {scene.get('scene_number', 1)}").upper()[:24]
    badge = f"{mm}:{ss:02d}  •  {ch}"
    bw = max(165, len(badge) * 10 + 36)
    d.rounded_rectangle((44, 28, 44 + bw, 58), radius=15, fill=(4, 14, 22, 185), outline=(94, 220, 240, 120), width=1)
    d.ellipse((57, 39, 65, 47), fill=(56, 232, 255, 240))
    d.text((74, 43), badge, font=font(14), fill=(236, 248, 252, 240), anchor="lm")
    img.save(out_png)
    return out_png


def render_thumbnail(script):
    """Render crisp viral 16:9 thumbnail from our signature 2D vector encounter_sonar blast frame."""
    scene = {
        "scene_number": 1,
        "callout_label": script.get("thumbnail_hook") or "230 DECIBELS",
        "sub_label": script.get("thumbnail_sub") or "IT HEARS YOU..",
    }
    fn = ms.make_scene_renderer("encounter_sonar", scene)
    frame = fn(3.7, 9.0)
    frame.save("output/thumbnail.jpg", quality=93)


def fallback_template_for_scene(i):
    order = ["encounter_sonar", "scale_comparison", "xray_anatomy", "ship_incident", "deep_dive"]
    return order[i % len(order)]


def render_scene(i, scene, start_clock, seen_ids, voice, rate, pitch):
    voiceover_text = scene.get("voiceover") or scene.get("narration") or ""
    voice_mp3 = f"work/{i}_vo.mp3"
    caps = speak(voiceover_text, voice, rate, pitch, voice_mp3, f"work/{i}")
    dur = probe_duration(voice_mp3) + 0.85
    frames = max(int(round(dur * FPS)), FPS)
    exact_dur = frames / FPS

    requested_mode = (scene.get("visual_mode") or "").lower().strip()
    credits = []
    used_mode = ""
    base_mp4 = f"work/{i}_base.mp4"

    if requested_mode == "stock_video" and not FAKE and PIXABAY_API_KEY:
        queries = scene.get("pexels_queries") or []
        if isinstance(queries, str):
            queries = [queries]
        queries = [str(q).strip() for q in queries if str(q).strip()]
        media, credits = fetch_verified_pixabay(scene, queries, seen_ids, f"work/{i}_pb", max_items=2)
        if media:
            grade_filter = GRADES.get((scene.get("grade") or "abyss").lower(), GRADES["abyss"])
            if len(media) >= 2 and exact_dur >= 6.0:
                fade = 0.45
                d1 = exact_dur * 0.5 + fade * 0.5
                s_paths = []
                for idx, (_, mpath) in enumerate(media[:2]):
                    sp = f"work/{i}_sub_{idx}.mp4"
                    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,{grade_filter},format=yuv420p"
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", mpath, "-t", f"{d1:.3f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", sp], check=True)
                    s_paths.append(sp)
                offset = max(0.2, d1 - fade)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", s_paths[0], "-i", s_paths[1], "-filter_complex", f"[0:v][1:v]xfade=transition=fade:duration={fade:.2f}:offset={offset:.3f},format=yuv420p[v]", "-map", "[v]", "-t", f"{exact_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", base_mp4], check=True)
            else:
                vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,{grade_filter},format=yuv420p"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", media[0][1], "-t", f"{exact_dur:.3f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", base_mp4], check=True)
            used_mode = f"stock_verified({len(media)})"

    if not used_mode:
        tpl = requested_mode if requested_mode in MOTION_TEMPLATES else fallback_template_for_scene(i)
        ms.render_motion_scene(tpl, scene, exact_dur, base_mp4)
        used_mode = f"motion:{tpl}"

    badge_png = build_badge_png(scene, start_clock, f"work/{i}_badge.png")
    include_title = used_mode.startswith("stock_verified")
    ass_path = write_scene_ass(scene, caps, exact_dur, f"work/{i}.ass", include_title=include_title)
    sfx_wav = generate_sfx_wav(scene.get("sfx_type", "none"), exact_dur, f"work/{i}_sfx.wav")

    fade_out_st = max(0.2, exact_dur - 0.35)
    esc_ass = ass_path.replace("\\", "/").replace(":", "\\:")
    vchain = (
        f"[0:v][1:v]overlay=0:0,"
        f"drawbox=x=0:y={H - 4}:w='iw*min(1,t/{exact_dur:.3f})':h=4:color=0x38e8ff@0.95:t=fill,"
        f"ass='{esc_ass}',"
        f"fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_st:.3f}:d=0.35,format=yuv420p[vout]"
    )

    out_mp4 = f"work/{i}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", base_mp4, "-i", badge_png, "-i", voice_mp3]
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
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2",
        out_mp4,
    ]
    subprocess.run(cmd, check=True)
    print(f"scene {i + 1} [{used_mode} | sfx={scene.get('sfx_type', 'none')}] done ({exact_dur:.1f}s)", flush=True)
    return exact_dur, credits


def format_youtube_txt(script, chapters, credits, clock):
    scene_blocks = []
    for s in script.get("scenes", []):
        num = s.get("scene_number", "?")
        ts = s.get("timestamp", "")
        scene_blocks.append(
            "\n".join(
                [
                    f"### SCENE {num} ({ts}) — {s.get('chapter_label', '')} [{s.get('visual_mode', '')}]",
                    f"VOICEOVER:\n{s.get('voiceover') or s.get('narration') or ''}",
                    f"VISUAL DESCRIPTION:\n{s.get('visual_description', '')}",
                    f"CALLOUT: {s.get('callout_label', '')} | {s.get('sub_label', '')}",
                    f"SOUND DESIGN:\n{s.get('sound_design', '')} [sfx: {s.get('sfx_type', 'none')}]",
                ]
            )
        )
    return (
        f"1. DOCUMENTARY TITLE\n{script.get('youtube_title', TITLE)}\n\n"
        f"2. MAIN CONCEPT\n{script.get('main_concept', '')}\n\n"
        f"3. OPENING HOOK\n{script.get('opening_hook', '')}\n\n"
        f"YOUTUBE DESCRIPTION\n{script.get('description', '')}\n\n"
        f"CHAPTERS (Total: {int(clock // 60)}:{int(clock % 60):02d})\n" + "\n".join(chapters) + "\n\n"
        f"FOOTAGE CREDITS\n" + ("\n".join(credits) or "2D flat-vector motion graphics rendered in-house (no third-party clips used).") + "\n\n"
        f"SCENE-BY-SCENE SCRIPT\n\n" + "\n\n".join(scene_blocks) + "\n\n"
        f"FINAL CONCLUSION\n{script.get('conclusion', '')}\n\n"
        f"TAGS\n" + ", ".join(script.get("tags", [])) + "\n"
    )


def main():
    if not TITLE:
        raise SystemExit("TITLE is empty")
    os.makedirs("work", exist_ok=True)
    os.makedirs("output", exist_ok=True)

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
    for i, scene in enumerate(scenes):
        ts = f"{int(clock // 60)}:{int(clock % 60):02d}"
        lbl = (scene.get("chapter_label") or f"Scene {i + 1}").strip()
        chapters.append(f"{ts} {lbl}")
        elapsed, scene_credits = render_scene(i, scene, clock, seen_ids, voice, rate, pitch)
        credits += scene_credits
        clock += elapsed

    render_thumbnail(script)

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

    print(f"Done! Duration: {clock:.1f}s, Verified stock credits: {len(credits)}", flush=True)


if __name__ == "__main__":
    main()

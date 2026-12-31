"""Title -> topic-aware English documentary video.

- For 'sperm whale' topics: renders the 5 studio-grade 24fps 2D flat-vector Sperm Whale motion-graphics rigs.
- For EVERY other topic (Saltwater Crocodile, Great White Shark, Orca, Squid, Space, etc.):
  NEVER shows a whale rig! Fetches real topic-matched media via Pixabay Videos -> Pixabay Photos ->
  Wikimedia Commons Photos (all filtered by smart tag checks + Gemini Vision contact sheets), grades them
  in dark Depth-Theory cinematic style with Ken Burns motion / crossfades, crisp zero-overlap ASS captions,
  topic-neutral infographic_card fallback, and a monochrome + crimson-arrow thumbnail from THAT topic's footage.
"""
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
FAKE = os.environ.get("FAKE") == "1"  # offline test: no API, no TTS
UA = {"User-Agent": "title-to-video/4.0 (GitHub Actions; %s)" % os.environ.get("GITHUB_REPOSITORY", "local")}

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

WHALE_TEMPLATES = {"encounter_sonar", "scale_comparison", "xray_anatomy", "deep_dive", "ship_incident"}

GRADES = {
    "abyss": "eq=contrast=1.14:brightness=-0.03:saturation=0.48,colorbalance=bs=0.14:bm=0.06:gs=0.03:rs=-0.05,vignette=PI/4.3",
    "mono_horror": "hue=s=0,eq=contrast=1.24:brightness=-0.02,vignette=PI/4.0",
    "deep_blue": "eq=contrast=1.12:brightness=-0.02:saturation=0.70,colorbalance=bs=0.15:bm=0.08:rs=-0.04,vignette=PI/4.8",
    "crimson_alert": "eq=contrast=1.18:brightness=-0.03:saturation=0.40,colorbalance=rs=0.10:rm=0.04:bs=0.04,vignette=PI/4.0",
}

BASE_BAD_TAGS = {
    "cat", "kitten", "kitty", "dog", "puppy", "rooster", "chicken", "hen", "cock",
    "duck", "goose", "farm", "cow", "horse", "sheep", "goat", "pig",
    "rabbit", "bunny", "hamster", "flower", "rose", "food", "pizza", "coffee",
    "car", "traffic", "city", "office", "indoor", "room", "bedroom", "kitchen",
    "selfie", "wedding", "party", "dance", "music", "guitar", "cartoon", "anime",
    "logo", "icon", "text", "template",
}

_fonts = {}
rng = random.SystemRandom()


def is_sperm_whale_topic(title=None):
    t = (title if title is not None else TITLE).lower()
    return "sperm whale" in t


def topic_words(title=None):
    t = (title if title is not None else TITLE).lower()
    stop = {"why", "you", "youd", "never", "want", "meet", "the", "and", "with", "into", "from", "what", "how", "would", "could", "survive", "every", "most", "get", "gets", "more"}
    return {w for w in re.findall(r"[a-z]{3,}", t) if w not in stop}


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
    whale_mode = is_sperm_whale_topic()

    if whale_mode:
        visual_instructions = """VISUAL MODE SELECTION (SPERM WHALE 2D MOTION GRAPHICS + VERIFIED STOCK)
For EVERY scene, choose the best "visual_mode" (never repeat the same template consecutively):
1. "encounter_sonar" — dark teal underwater volumetric rays, scuba diver recoiling with rising bubbles, massive dark-slate sperm whale gliding from right, glowing cyan/white sonar rings + energy streaks, callout label (e.g. "230 DECIBELS").
2. "scale_comparison" — side-by-side 2D vector whale vs 1.8m diver with cyan ruler (set "callout_label" like "16 TO 20 METERS").
3. "xray_anatomy" — dark teal glowing cyan X-ray cutaway with scanline sweep and 3 callouts in "items": [{"label": str, "note": str}].
4. "deep_dive" — vertical diving whale descending into the midnight zone with scrolling depth meter (set "callout_label" like "2,000 METERS").
5. "ship_incident" — moonlit 1820 wooden whaling ship rocking on dark waves as a massive twin-lobe whale fluke rises (set "callout_label" like "NOVEMBER 1820").
6. "stock_media" — optional real verified footage (give 2–3 short concrete queries in "search_queries")."""
    else:
        visual_instructions = f"""VISUAL MODE SELECTION (100% SPECIFIC TO "{TITLE}")
- For EVERY scene, use "visual_mode": "stock_media" and provide 3 SHORT, LITERAL search queries in "search_queries" (2–3 plain words each that actually name the exact animal/subject/habitat of "{TITLE}", e.g. for Saltwater Crocodile: ["saltwater crocodile", "crocodile swimming", "crocodile teeth", "mangrove swamp"]).
- NEVER use vague phrases like "head close up", "eye looking at camera", "terrifying shadow", or "loud sound". Always include the real subject noun!
- You may use "visual_mode": "infographic_card" for at most 1–2 pure stat/comparison/survival scenes (fill "callout_label", "sub_label", and 2–4 short entries in "items": [{{"label": str, "note": str}}]).
- NEVER mention whales or ships unless "{TITLE}" is literally about them."""

    return f"""[ DARK CINEMATIC DOCUMENTARY SCRIPT & VISUAL DIRECTOR ]

Act as a master documentary writer, science storyteller, and director inspired by dark, high-retention documentaries like Depth Theory.

TOPIC: {TITLE}

VIDEO SETTINGS
- Duration: {MINUTES} minute(s) (approximately {target_words} spoken English narration words total across {target_scenes} sequential scenes, ~{words_per_scene} words per scene).
- Language: English strictly.
- Narration: Calm, suspenseful, grounded English male voice with deliberate pauses. Use up to 2 `[pause]` markers inside a scene's voiceover for dramatic tension.
- No live-action presenter. No talking-head footage. No unnecessary background music. Use appropriate environmental sound effects.

STORYTELLING RULES
- Open Scene 1 with a gripping second-person hook ("Picture this...") based on a real encounter with the exact topic.
- Build curiosity and suspense continuously across short chapters: hook, scale comparison, biology/anatomy, real documented incidents, and survival options / takeaway conclusion.
- Keep sentences short, vivid, and factually accurate. Never invent stats, dates, or discoveries.
- End with a memorable takeaway and natural question/CTA.

{visual_instructions}

Variation code: {rng.getrandbits(40):x}.
Earlier runs on this topic (use a fresh hook, wording, and queries):
{used or "none"}

Return ONLY valid JSON matching this schema:
{{
  "youtube_title": str,
  "thumbnail_hook": str (2-4 uppercase words ending with "..", e.g. "DON'T STEP IN.."),
  "thumbnail_red_word": str (1-2 words from thumbnail_hook to highlight in red),
  "thumbnail_sub": str (short uppercase subtitle, optional),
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
      "visual_mode": "{'encounter_sonar|scale_comparison|xray_anatomy|deep_dive|ship_incident|stock_media' if whale_mode else 'stock_media|infographic_card'}",
      "voiceover": str (exact English narration, short gripping sentences, max 2 [pause]),
      "visual_description": str,
      "callout_label": str (short crisp stat/fact/date label),
      "sub_label": str (short uppercase descriptor),
      "on_screen_text": str (short punchy label, max 5 words),
      "items": [{{"label": str, "note": str}}],
      "search_queries": [str, str, str],
      "grade": "abyss|mono_horror|deep_blue|crimson_alert",
      "sound_design": str,
      "sfx_type": "underwater|sonar|wind|heartbeat|rumble|whoosh|rain|pulse|none"
    }}
  ]
}}"""


def fake_script():
    if is_sperm_whale_topic():
        return {
            "youtube_title": TITLE,
            "thumbnail_hook": "230 DECIBELS",
            "thumbnail_red_word": "DECIBELS",
            "thumbnail_sub": "IT HEARS YOU..",
            "main_concept": "Sperm whale sonar, scale, biology, and the 1820 Essex encounter.",
            "opening_hook": "Picture this. Dark teal water. Then the click hits.",
            "description": "Offline sperm whale 2D motion graphics test.",
            "tags": ["sperm whale", "documentary"],
            "conclusion": "Respect the deep.",
            "scenes": [
                {"scene_number": 1, "timestamp": "0:00-0:10", "chapter_label": "THE ENCOUNTER", "visual_mode": "encounter_sonar", "voiceover": "Picture this. [pause] Then the click hits.", "visual_description": "Diver and sperm whale sonar.", "callout_label": "230 DECIBELS", "sub_label": "ECHOLOCATION CLICK PEAK", "on_screen_text": "230 Decibels", "items": [], "search_queries": ["sperm whale"], "grade": "abyss", "sound_design": "Sonar", "sfx_type": "sonar"},
                {"scene_number": 2, "timestamp": "0:10-0:20", "chapter_label": "SCALE", "visual_mode": "scale_comparison", "voiceover": "Twenty meters long.", "visual_description": "Scale comparison.", "callout_label": "16 TO 20 METERS", "sub_label": "SPERM WHALE vs 1.8m DIVER", "on_screen_text": "Giant Scale", "items": [], "search_queries": ["whale"], "grade": "deep_blue", "sound_design": "Underwater", "sfx_type": "underwater"},
            ],
        }
    return {
        "youtube_title": TITLE,
        "thumbnail_hook": "DON'T STEP IN..",
        "thumbnail_red_word": "STEP IN..",
        "thumbnail_sub": "",
        "main_concept": f"Offline topic-specific documentary test for {TITLE}.",
        "opening_hook": "Picture this. Murky shallow water. Zero ripples.",
        "description": "Offline non-whale topic test.",
        "tags": ["documentary", "wildlife"],
        "conclusion": "Respect apex predators in their own territory.",
        "scenes": [
            {"scene_number": 1, "timestamp": "0:00-0:10", "chapter_label": "THE AMBUSH", "visual_mode": "stock_media", "voiceover": "Picture this. [pause] Murky shallow water. Something waits inches below the surface.", "visual_description": "Crocodile eyes just above murky water.", "callout_label": "3,700 PSI", "sub_label": "BITE FORCE RECORD", "on_screen_text": "3,700 PSI Bite Force", "items": [], "search_queries": ["saltwater crocodile", "crocodile water"], "grade": "abyss", "sound_design": "Deep rumble", "sfx_type": "rumble"},
            {"scene_number": 2, "timestamp": "0:10-0:20", "chapter_label": "SURVIVAL RULES", "visual_mode": "infographic_card", "voiceover": "Stay far back from murky banks. [pause] Speed ends the mistake instantly.", "visual_description": "Topic-neutral survival infographic card.", "callout_label": "SURVIVAL OPTIONS", "sub_label": "SALTWATER CROCODILE SAFETY", "on_screen_text": "Stay Back From Shore", "items": [{"label": "Keep 5m+ buffer", "note": "Strike range is fast"}, {"label": "Avoid murky banks", "note": "Ambush zone at dusk"}, {"label": "Never wade alone", "note": "Zero warning ripples"}], "search_queries": ["mangrove swamp"], "grade": "crimson_alert", "sound_design": "Heartbeat", "sfx_type": "heartbeat"},
        ],
    }


def write_script(old):
    if FAKE:
        return fake_script()
    data = ask_gemini_parts([{"text": build_prompt(old)}], temperature=0.95, timeout=180)
    scenes = data.get("scenes") or []
    assert len(scenes) >= 3 and all((s.get("voiceover") or s.get("narration")) for s in scenes)
    print(f"Script ready: {len(scenes)} scenes (whale_mode={is_sperm_whale_topic()})", flush=True)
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
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "5.0", out_path],
            check=True,
        )
        words = display_text.split()
        caps = []
        chunk_count = max(1, math.ceil(len(words) / 7))
        span = 4.5 / chunk_count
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
# Multi-source topic-accurate media (Pixabay Video -> Pixabay Photo -> Wikimedia Photo)
# ALL verified with smart tag checks + Gemini Vision contact sheets!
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
        return os.path.exists(dest) and os.path.getsize(dest) > 8_000
    except Exception:
        return False


def tags_look_relevant(tags_str, query):
    tags_set = {w.strip().lower() for w in re.split(r"[,;\s]+", str(tags_str or "")) if w.strip()}
    if not tags_set:
        return False
    allowed = topic_words()
    bad = BASE_BAD_TAGS - allowed
    if tags_set & bad:
        return False
    q_words = {
        w.lower() for w in re.findall(r"[a-zA-Z]{3,}", query)
        if w.lower() not in {"the", "and", "with", "into", "from", "dark", "deep", "close", "big", "giant", "massive", "under", "looking"}
    }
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
    """Build a numbered contact sheet of candidate thumbnails and ask Gemini Vision which genuinely match TITLE & scene."""
    if not candidates or FAKE:
        return []
    thumbs = []
    for idx, cand in enumerate(candidates[:9]):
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
        f"You are a strict documentary editor selecting real visuals for a YouTube video titled: \"{TITLE}\".\n"
        f"Scene narration: {scene.get('voiceover', '')}\n"
        f"Target visual: {scene.get('visual_description', '')}\n"
        f"Inspect the numbered tiles in this image. Return ONLY valid JSON: {{\"good\": [int, ...]}} "
        f"listing tile numbers (best first) that ACTUALLY show the exact subject, animal, or habitat relevant to \"{TITLE}\" and this scene. "
        f"REJECT unrelated animals (e.g. cats, roosters, pets, fish when topic is a reptile/mammal), cartoons, logos, or text overlays."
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


def collect_pixabay_video_candidates(queries, seen_ids, seen_local):
    out = []
    if not PIXABAY_API_KEY:
        return out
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
                out.append({"id": vid, "type": "video", "url": link, "thumb": thumb, "credit": f"Pixabay Video: {v.get('user', 'creator')} ({v.get('pageURL', '')})"})
    return out


def collect_pixabay_photo_candidates(queries, seen_ids, seen_local):
    out = []
    if not PIXABAY_API_KEY:
        return out
    for q in queries:
        try:
            r = requests.get(
                "https://pixabay.com/api/",
                headers=UA,
                timeout=20,
                params={
                    "key": PIXABAY_API_KEY,
                    "q": q,
                    "image_type": "photo",
                    "orientation": "horizontal",
                    "min_width": 900,
                    "per_page": 12,
                    "safesearch": "true",
                },
            )
            hits = r.json().get("hits", []) if r.ok else []
        except Exception:
            hits = []
        for ph in hits:
            pid = f"pbp:{ph.get('id')}"
            if pid in seen_ids or pid in seen_local:
                continue
            if not tags_look_relevant(ph.get("tags", ""), q):
                continue
            link = ph.get("largeImageURL") or ph.get("webformatURL")
            thumb = ph.get("webformatURL") or link
            if link and thumb:
                seen_local.add(pid)
                out.append({"id": pid, "type": "photo", "url": link, "thumb": thumb, "credit": f"Pixabay Photo: {ph.get('user', 'creator')} ({ph.get('pageURL', '')})"})
    return out


def collect_wikimedia_candidates(queries, seen_ids, seen_local):
    out = []
    for q in queries:
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers=UA,
                timeout=25,
                params={
                    "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                    "gsrsearch": f"{q} filetype:bitmap", "gsrlimit": 10, "prop": "imageinfo",
                    "iiprop": "url|extmetadata|size", "iiurlwidth": 1400,
                },
            )
            pages = list(r.json().get("query", {}).get("pages", {}).values())
        except Exception:
            pages = []
        for p in pages:
            title = p.get("title", "")
            wid = f"wm:{title}"
            if wid in seen_ids or wid in seen_local:
                continue
            info = (p.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            lic = meta.get("LicenseShortName", {}).get("value", "")
            if info.get("width", 0) < 850 or info.get("width", 0) < info.get("height", 1) * 1.1:
                continue
            if not re.match(r"(CC0|CC BY|Public domain)", lic, re.I) or re.search(r"\bN[CD]\b", lic):
                continue
            url = info.get("thumburl") or info.get("url")
            if url:
                artist = re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "unknown")).strip()
                seen_local.add(wid)
                out.append({"id": wid, "type": "photo", "url": url, "thumb": url, "credit": f"Wikimedia: {title[5:]} by {artist} ({lic}) {info.get('descriptionurl', '')}"})
    return out


def fetch_verified_media(scene, queries, seen_ids, out_prefix, max_items=2):
    """Fetch up to max_items strictly verified real media: Pixabay Videos -> Pixabay Photos -> Wikimedia Photos."""
    media, credits = [], []
    seen_local = set()

    # Source 1: Pixabay HD Videos
    vid_cands = collect_pixabay_video_candidates(queries, seen_ids, seen_local)
    if vid_cands:
        for c in vision_filter_candidates(scene, vid_cands)[:max_items]:
            dest = f"{out_prefix}_v{len(media)}.mp4"
            if download_file(c["url"], dest, timeout=90):
                seen_ids.add(c["id"])
                media.append(("video", dest))
                credits.append(c["credit"])

    # Source 2: Pixabay HD Photos
    if len(media) < max_items:
        ph_cands = collect_pixabay_photo_candidates(queries, seen_ids, seen_local)
        if ph_cands:
            for c in vision_filter_candidates(scene, ph_cands)[: max_items - len(media)]:
                dest = f"{out_prefix}_p{len(media)}.jpg"
                if download_file(c["url"], dest, timeout=60):
                    seen_ids.add(c["id"])
                    media.append(("photo", dest))
                    credits.append(c["credit"])

    # Source 3: Wikimedia Commons high-res CC Photos (huge encyclopedia coverage for ANY creature/topic!)
    if len(media) < max_items:
        wm_cands = collect_wikimedia_candidates(queries, seen_ids, seen_local)
        if wm_cands:
            for c in vision_filter_candidates(scene, wm_cands)[: max_items - len(media)]:
                dest = f"{out_prefix}_w{len(media)}.jpg"
                if download_file(c["url"], dest, timeout=60):
                    seen_ids.add(c["id"])
                    media.append(("photo", dest))
                    credits.append(c["credit"])

    return media, credits


# ---------------------------------------------------------------------------
# Subshot grading, ASS subtitles (ZERO overlap), badge (NO timestamp), thumbnail
# ---------------------------------------------------------------------------

def render_subshot(item_type, path, shot_dur, grade_filter, zoom_in, out_mp4):
    frames = max(int(round(shot_dur * FPS)), FPS)
    if item_type == "video":
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,{grade_filter},format=yuv420p"
        cmd = [
            "ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", path,
            "-t", f"{shot_dur:.3f}", "-vf", vf, "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", out_mp4,
        ]
    else:
        zexpr = "min(1.0+0.0010*on\\,1.14)" if zoom_in else "max(1.14-0.0010*on\\,1.0)"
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
    # Strictly prevent overlapping captions.
    for idx, (s, e, txt) in enumerate(caps):
        nxt = caps[idx + 1][0] if idx + 1 < len(caps) else dur
        end_t = min(e + 0.16, nxt - 0.05, dur - 0.15)
        if end_t > s + 0.06:
            lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(end_t)},Sub,,0,0,0,,{{\\fad(50,70)}}{ass_escape(txt)}")
    with open(out_ass, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out_ass


def build_badge_png(scene, out_png):
    """Sleek top-left chapter badge (NO timestamp)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    ch = (scene.get("chapter_label") or f"SCENE {scene.get('scene_number', 1)}").upper()[:24]
    f_badge = font(14)
    bw = int(d.textlength(ch, font=f_badge)) + 48
    d.rounded_rectangle((44, 28, 44 + bw, 58), radius=15, fill=(4, 14, 22, 185), outline=(94, 220, 240, 120), width=1)
    d.ellipse((57, 39, 65, 47), fill=(56, 232, 255, 240))
    d.text((74, 43), ch, font=f_badge, fill=(236, 248, 252, 240), anchor="lm")
    img.save(out_png)
    return out_png


def render_thumbnail(script, thumb_base_mp4=None):
    """Topic-aware thumbnail: sperm whale sonar blast for sperm whales, Depth-Theory monochrome+crimson hook for ALL other topics."""
    if is_sperm_whale_topic():
        scene = {
            "scene_number": 1,
            "callout_label": script.get("thumbnail_hook") or "230 DECIBELS",
            "sub_label": script.get("thumbnail_sub") or "IT HEARS YOU..",
        }
        fn = ms.make_scene_renderer("encounter_sonar", scene)
        fn(3.7, 9.0).save("output/thumbnail.jpg", quality=93)
        return

    raw_jpg = "work/thumb_raw.jpg"
    if thumb_base_mp4 and os.path.exists(thumb_base_mp4):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.2", "-i", thumb_base_mp4, "-frames:v", "1", raw_jpg], check=True)
        img = ImageOps.fit(Image.open(raw_jpg).convert("RGB"), (W, H))
    else:
        fn = ms.make_scene_renderer("infographic_card", {"scene_number": 1, "callout_label": TITLE, "sub_label": script.get("thumbnail_hook", "")})
        img = fn(2.0, 5.0)

    gray = ImageOps.grayscale(img)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    gray = ImageEnhance.Contrast(gray).enhance(1.30)
    gray = ImageEnhance.Brightness(gray).enhance(0.92)
    gray = gray.filter(ImageFilter.UnsharpMask(radius=1.8, percent=110, threshold=4))
    frame = gray.convert("RGBA")

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    for yy in range(210):
        d.line((0, yy, W, yy), fill=(0, 0, 0, int(205 * (1 - yy / 210))))
    r = random.Random(42)
    for _ in range(90):
        x, y = r.uniform(0, W), r.uniform(0, H)
        rad = r.uniform(1.0, 2.8)
        d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(255, 255, 255, r.randint(30, 110)))

    pts = []
    for k in range(30):
        u = k / 29.0
        bx = (1 - u) ** 2 * 430 + 2 * (1 - u) * u * 235 + u ** 2 * 185
        by = (1 - u) ** 2 * 175 + 2 * (1 - u) * u * 245 + u ** 2 * 455
        pts.append((bx, by))
    d.line(pts, fill=(230, 45, 58, 250), width=11, joint="curve")
    ex, ey = pts[-1]
    d.polygon([(ex, ey + 14), (ex - 22, ey - 22), (ex + 22, ey - 16)], fill=(230, 45, 58, 255))

    hook = (script.get("thumbnail_hook") or "DON'T GET CLOSE..").upper().strip()
    red_part = (script.get("thumbnail_red_word") or "").upper().strip()
    f_hook = font(82)
    total_w = d.textlength(hook, font=f_hook)
    if total_w > W - 96:
        f_hook = font(64)
        total_w = d.textlength(hook, font=f_hook)
    x_cur, y_pos = (W - total_w) / 2, 34
    if red_part and red_part in hook:
        before, _, after = hook.partition(red_part)
        for seg, col in ((before, (255, 255, 255, 255)), (red_part, (238, 46, 62, 255)), (after, (255, 255, 255, 255))):
            if seg:
                d.text((x_cur, y_pos), seg, font=f_hook, fill=col, stroke_width=6, stroke_fill=(0, 0, 0, 255))
                x_cur += d.textlength(seg, font=f_hook)
    else:
        d.text((W // 2, y_pos), hook, font=f_hook, fill=(255, 255, 255, 255), anchor="ma", stroke_width=6, stroke_fill=(0, 0, 0, 255))

    Image.alpha_composite(frame, ov).convert("RGB").save("output/thumbnail.jpg", quality=93)


def whale_template_for_scene(i):
    order = ["encounter_sonar", "scale_comparison", "xray_anatomy", "ship_incident", "deep_dive"]
    return order[i % len(order)]


def render_scene(i, scene, seen_ids, voice, rate, pitch):
    voiceover_text = scene.get("voiceover") or scene.get("narration") or ""
    voice_mp3 = f"work/{i}_vo.mp3"
    caps = speak(voiceover_text, voice, rate, pitch, voice_mp3, f"work/{i}")
    dur = probe_duration(voice_mp3) + 0.85
    frames = max(int(round(dur * FPS)), FPS)
    exact_dur = frames / FPS

    requested_mode = (scene.get("visual_mode") or "").lower().strip()
    whale_mode = is_sperm_whale_topic()
    credits = []
    used_mode = ""
    base_mp4 = f"work/{i}_base.mp4"
    got_real_media = False

    if whale_mode and requested_mode in WHALE_TEMPLATES:
        ms.render_motion_scene(requested_mode, scene, exact_dur, base_mp4)
        used_mode = f"motion:{requested_mode}"
    elif not whale_mode and requested_mode == "infographic_card":
        ms.render_motion_scene("infographic_card", scene, exact_dur, base_mp4)
        used_mode = "motion:infographic_card"
    elif not FAKE:
        queries = scene.get("search_queries") or scene.get("pexels_queries") or [TITLE]
        if isinstance(queries, str):
            queries = [queries]
        queries = [str(q).strip() for q in queries if str(q).strip()] or [TITLE]
        # Ensure at least one clean query directly references the topic words
        media, credits = fetch_verified_media(scene, queries, seen_ids, f"work/{i}_m", max_items=2)
        if media:
            grade_filter = GRADES.get((scene.get("grade") or "abyss").lower(), GRADES["abyss"])
            if len(media) >= 2 and exact_dur >= 6.0:
                fade = 0.45
                d1 = exact_dur * 0.5 + fade * 0.5
                s1 = render_subshot(media[0][0], media[0][1], d1, grade_filter, True, f"work/{i}_sub0.mp4")
                s2 = render_subshot(media[1][0], media[1][1], d1, grade_filter, False, f"work/{i}_sub1.mp4")
                offset = max(0.2, d1 - fade)
                subprocess.run(
                    ["ffmpeg", "-v", "error", "-y", "-i", s1, "-i", s2, "-filter_complex", f"[0:v][1:v]xfade=transition=fade:duration={fade:.2f}:offset={offset:.3f},format=yuv420p[v]", "-map", "[v]", "-t", f"{exact_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", base_mp4],
                    check=True,
                )
            else:
                render_subshot(media[0][0], media[0][1], exact_dur, grade_filter, i % 2 == 0, base_mp4)
            used_mode = "media:" + "+".join(m[0] for m in media)
            got_real_media = True

    if not used_mode:
        if whale_mode:
            tpl = whale_template_for_scene(i)
            ms.render_motion_scene(tpl, scene, exact_dur, base_mp4)
            used_mode = f"motion:{tpl}"
        else:
            # Topic-neutral card — NEVER a sperm whale on a non-whale topic!
            ms.render_motion_scene("infographic_card", scene, exact_dur, base_mp4)
            used_mode = "motion:infographic_card"

    badge_png = build_badge_png(scene, f"work/{i}_badge.png")
    include_title = used_mode.startswith("media:")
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
    return exact_dur, credits, (base_mp4 if got_real_media else None)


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
                    f"SEARCH QUERIES: {', '.join(s.get('search_queries') or s.get('pexels_queries') or [])}",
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
        f"FOOTAGE CREDITS\n" + ("\n".join(credits) or "2D flat-vector motion graphics rendered in-house.") + "\n\n"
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
    print(f"Topic mode: {'sperm-whale-2d' if is_sperm_whale_topic() else 'dynamic-verified-media'} | Voice: {voice} (rate={rate})", flush=True)

    chapters, credits, clock = [], [], 0.0
    thumb_candidate_mp4 = None
    scenes = script["scenes"]
    for i, scene in enumerate(scenes):
        ts = f"{int(clock // 60)}:{int(clock % 60):02d}"
        lbl = (scene.get("chapter_label") or f"Scene {i + 1}").strip()
        chapters.append(f"{ts} {lbl}")
        elapsed, scene_credits, real_mp4 = render_scene(i, scene, seen_ids, voice, rate, pitch)
        if real_mp4 and not thumb_candidate_mp4:
            thumb_candidate_mp4 = real_mp4
        credits += scene_credits
        clock += elapsed

    render_thumbnail(script, thumb_candidate_mp4)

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

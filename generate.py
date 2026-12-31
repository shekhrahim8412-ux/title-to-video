"""Title -> calm, suspenseful documentary video with Gemini-generated script and 2D flat vector / cyan X-ray visuals."""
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
import textwrap
import time
import xml.etree.ElementTree as ET

import requests
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 24
TITLE = os.environ.get("TITLE", "").strip()
MINUTES = max(1, min(15, int(os.environ.get("MINUTES") or 8)))
FAKE = os.environ.get("FAKE") == "1"  # offline test: no API, no TTS

# Fast Flash-Lite first to avoid long thinking timeouts; fall back to smarter/older Flash models.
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

# Composed, grounded English male narrators.
VOICES = [
    "en-US-AndrewNeural",
    "en-US-ChristopherNeural",
    "en-US-BrianNeural",
    "en-US-GuyNeural",
    "en-GB-RyanNeural",
]

CHAPTER_THEMES = {
    "hook": {"label": "THE ENCOUNTER", "bg": "#04101a", "grid": "#0b2c3d", "accent": "#22e6ff", "accent2": "#f5b841"},
    "scale": {"label": "SCALE COMPARISON", "bg": "#061422", "grid": "#0d3045", "accent": "#22e6ff", "accent2": "#66b8ff"},
    "biology": {"label": "BIOLOGY  //  X-RAY", "bg": "#021018", "grid": "#083444", "accent": "#22e6ff", "accent2": "#7ef9ff"},
    "incidents": {"label": "REAL INCIDENTS", "bg": "#0e1018", "grid": "#26283a", "accent": "#ff6b57", "accent2": "#22e6ff"},
    "survival": {"label": "SURVIVAL OPTIONS", "bg": "#041716", "grid": "#0a3634", "accent": "#4ef0a5", "accent2": "#22e6ff"},
    "outro": {"label": "FINAL THOUGHT", "bg": "#04101a", "grid": "#0b2c3d", "accent": "#f5b841", "accent2": "#22e6ff"},
}

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
_fonts = {}
rng = random.SystemRandom()


def font(n, bold=True):
    key = (n, bold)
    if key not in _fonts:
        path = FONT_BOLD if bold else FONT_REG
        try:
            _fonts[key] = ImageFont.truetype(path, n)
        except OSError:
            _fonts[key] = ImageFont.load_default(n)
    return _fonts[key]


def hex_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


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
        return min(8, minutes + 4)
    if minutes <= 10:
        return min(12, minutes + 3)
    return min(15, minutes + 1)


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
                            "temperature": 1.0,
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
                    assert len(scenes) >= 3 and all(s.get("narration") for s in scenes)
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
    outro_note = (
        'Include a brief final "outro" chapter scene to wrap up calmly.'
        if MINUTES >= 3
        else "Keep it tight across the 5 core chapters."
    )
    return f"""Write a documentary-style YouTube script titled "{TITLE}" in a calm, suspenseful storytelling tone. Open with a second-person hook ("Picture this...") based on a real encounter, then break it into short chapters: scale comparison, biology, real incidents, and survival options. Keep sentences short and gripping. Add brief 2D flat vector and cyan X-ray infographic cues for each section. Voiceover style: composed, grounded English male narrator with deliberate pauses.

Target video length: approximately {MINUTES} minute(s) (~{target_words} spoken narration words total).
Create {target_scenes} scenes (~{words_per_scene} narration words per scene). {outro_note}
Mark deliberate pauses in narration with [pause] (max 2 per scene) and use short sentences.
Be factually accurate. If a detail is uncertain or speculative, state that clearly. Invent no quotes or statistics.
Variation code: {rng.getrandbits(40):x}.
Earlier videos on this title (use a fresh real encounter, different wording, structure, and visuals):
{used or "none"}

Chapter order to cover:
1. "hook" (first scene MUST start with "Picture this..." based on a real encounter)
2. "scale" (scale comparison using real comparable sizes/weights/forces)
3. "biology" (cyan X-ray anatomical breakdown / key physical mechanics)
4. "incidents" (real documented incidents / encounters)
5. "survival" (clear, realistic survival options)
(optional "outro" when length >= 3 min)

For EVERY scene, ALSO design a custom minimalist 2D flat vector or cyan X-ray infographic SVG visual inside the "svg" field:
- viewBox="0 0 1280 720" with clean flat vector geometry and crisp glowing cyan (#22e6ff) X-ray / blueprint line art.
- Background should stay transparent or match dark navy (#04101a); our renderer already draws a dark blueprint grid behind it.
- Keep ALL main artwork and labels inside the safe middle zone: x between 70 and 1210, y between 135 and 545.
  (Leave y < 135 open for the chapter badge & heading, and y > 545 open for live subtitles.)
- For "biology" scenes: draw a crisp cyan X-ray cutaway/wireframe diagram with labeled leader lines and small callout dots.
- For "scale" scenes: draw side-by-side 2D flat silhouettes (e.g. subject vs human diver / boat / bus) with cyan dimension arrows and measurement labels.
- For "incidents" scenes: draw a clean minimalist map/timeline/depth/impact vector diagram using cyan (#22e6ff) and coral alert (#ff6b57).
- For "survival" scenes: draw clean flat vector action icons/steps with mint (#4ef0a5) and cyan (#22e6ff).
- For "hook" scenes: draw a dramatic minimalist flat vector silhouette scene with cyan sonar/depth rings.
- Keep each SVG compact (12-35 simple elements: rect, circle, ellipse, line, polyline, polygon, path, text, g). Use font-family="DejaVu Sans".
- NO <script>, NO <image>, NO <foreignObject>, NO <style>, NO external URLs.

Return ONLY valid JSON matching this schema:
{{
  "youtube_title": str,
  "description": str,
  "tags": [str],
  "scenes": [
    {{
      "chapter": "hook|scale|biology|incidents|survival|outro",
      "chapter_label": str (2-3 uppercase words),
      "type": "title|scale|xray|compare|number|timeline|list|vector",
      "heading": str (max 6 words),
      "narration": str (short gripping spoken sentences, use [pause] sparingly for deliberate pauses),
      "visual_cue": str (brief 2D flat vector / cyan X-ray infographic cue for this scene),
      "svg": str (compact valid <svg viewBox="0 0 1280 720" ...>...</svg>),
      "number": str (optional key stat),
      "unit": str (optional unit for number/scale/compare),
      "items": [{{"label": str, "value": number, "note": str}}]
    }}
  ]
}}"""


def fake_script():
    return {
        "youtube_title": TITLE,
        "description": "Offline documentary test render.",
        "tags": ["documentary", "nature", "science"],
        "scenes": [
            {
                "chapter": "hook",
                "chapter_label": "THE ENCOUNTER",
                "type": "title",
                "heading": "Shadows Below The Surface",
                "narration": "Picture this. [pause] Open water. Zero visibility below ten feet. Then something massive rises beneath you.",
                "visual_cue": "2D flat vector diver silhouette above rising shadow with cyan sonar rings.",
                "svg": (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
                    '<circle cx="640" cy="360" r="190" fill="none" stroke="#22e6ff" stroke-opacity="0.25" stroke-width="2" stroke-dasharray="10 8"/>'
                    '<circle cx="640" cy="360" r="125" fill="none" stroke="#22e6ff" stroke-opacity="0.45" stroke-width="2"/>'
                    '<circle cx="640" cy="360" r="65" fill="none" stroke="#22e6ff" stroke-opacity="0.7" stroke-width="2"/>'
                    '<path d="M290 420 C420 340, 760 320, 990 400 C850 470, 480 485, 290 420 Z" fill="#0d3548" stroke="#22e6ff" stroke-width="3"/>'
                    '<circle cx="640" cy="240" r="12" fill="#f5b841"/>'
                    '<line x1="640" y1="252" x2="640" y2="300" stroke="#f5b841" stroke-width="6" stroke-linecap="round"/>'
                    '<text x="640" y="515" fill="#22e6ff" font-family="DejaVu Sans" font-size="22" text-anchor="middle">DEPTH: 12 METERS  •  SIGNAL DETECTED</text>'
                    '</svg>'
                ),
                "number": "",
                "unit": "",
                "items": [],
            },
            {
                "chapter": "scale",
                "chapter_label": "SCALE COMPARISON",
                "type": "scale",
                "heading": "Built Like A Bus",
                "narration": "Size changes everything in open water. [pause] Next to a human, the scale is unsettling.",
                "visual_cue": "Side-by-side 2D flat vector scale bars comparing human, small boat, and subject.",
                "svg": "",
                "number": "16",
                "unit": "meters",
                "items": [
                    {"label": "Human Diver", "value": 1.8, "note": "1.8 m"},
                    {"label": "Small Zodiac Boat", "value": 6.0, "note": "6.0 m"},
                    {"label": "Adult Subject", "value": 16.0, "note": "16.0 m"},
                ],
            },
            {
                "chapter": "biology",
                "chapter_label": "BIOLOGY  //  X-RAY",
                "type": "xray",
                "heading": "Cyan X-Ray Mechanics",
                "narration": "Beneath the skin lies pure hydraulic force. [pause] Every bone and muscle is tuned for power.",
                "visual_cue": "Cyan X-ray wireframe cutaway with glowing skeletal spine and callout pins.",
                "svg": (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
                    '<rect x="140" y="165" width="1000" height="350" rx="18" fill="#031a26" fill-opacity="0.7" stroke="#22e6ff" stroke-width="2" stroke-opacity="0.6"/>'
                    '<path d="M230 355 C380 215, 790 210, 1020 340 C860 445, 420 455, 230 355 Z" fill="#073142" fill-opacity="0.65" stroke="#22e6ff" stroke-width="3"/>'
                    '<line x1="295" y1="345" x2="965" y2="345" stroke="#7ef9ff" stroke-width="4" stroke-dasharray="14 8"/>'
                    '<line x1="460" y1="265" x2="460" y2="415" stroke="#22e6ff" stroke-width="2.5"/>'
                    '<line x1="560" y1="245" x2="560" y2="425" stroke="#22e6ff" stroke-width="2.5"/>'
                    '<line x1="660" y1="250" x2="660" y2="420" stroke="#22e6ff" stroke-width="2.5"/>'
                    '<line x1="760" y1="268" x2="760" y2="404" stroke="#22e6ff" stroke-width="2.5"/>'
                    '<circle cx="385" cy="325" r="14" fill="none" stroke="#f5b841" stroke-width="3"/>'
                    '<line x1="385" y1="311" x2="310" y2="215" stroke="#f5b841" stroke-width="2"/>'
                    '<text x="305" y="206" fill="#f5b841" font-family="DejaVu Sans" font-size="20" text-anchor="end">SENSORY CORE</text>'
                    '<circle cx="885" cy="345" r="14" fill="none" stroke="#22e6ff" stroke-width="3"/>'
                    '<line x1="885" y1="359" x2="950" y2="460" stroke="#22e6ff" stroke-width="2"/>'
                    '<text x="958" y="470" fill="#eef7ff" font-family="DejaVu Sans" font-size="20">THRUST COLUMN</text>'
                    '</svg>'
                ),
                "number": "",
                "unit": "",
                "items": [
                    {"label": "Mass Transfer", "value": 0, "note": "Momentum shock"},
                    {"label": "Acoustic Range", "value": 0, "note": "Low-frequency pulse"},
                    {"label": "Tail Impulse", "value": 0, "note": "High thrust ratio"},
                ],
            },
            {
                "chapter": "incidents",
                "chapter_label": "REAL INCIDENTS",
                "type": "timeline",
                "heading": "Documented Close Calls",
                "narration": "Records show these encounters happen fast. [pause] Usually by accident, never by malice.",
                "visual_cue": "Horizontal coral and cyan incident timeline with key markers.",
                "svg": "",
                "number": "3",
                "unit": "cases",
                "items": [
                    {"label": "2019", "value": 0, "note": "Kayak lifted in coastal cove"},
                    {"label": "2020", "value": 0, "note": "Diver caught near feeding cloud"},
                    {"label": "2021", "value": 0, "note": "Brief engulfment off Cape Cod"},
                ],
            },
            {
                "chapter": "survival",
                "chapter_label": "SURVIVAL OPTIONS",
                "type": "list",
                "heading": "Stay Calm. Keep Distance.",
                "narration": "Panic burns oxygen. [pause] Hold position, watch the bubbles, and give space.",
                "visual_cue": "Clean flat vector checklist with mint highlights for survival actions.",
                "svg": "",
                "number": "",
                "unit": "",
                "items": [
                    {"label": "Maintain safe buffer distance", "value": 0, "note": ""},
                    {"label": "Watch surface bubble rings", "value": 0, "note": ""},
                    {"label": "Stay calm and conserve air", "value": 0, "note": ""},
                    {"label": "Angle away from approach path", "value": 0, "note": ""},
                ],
            },
        ],
    }


def write_script(old):
    if FAKE:
        return fake_script()
    return ask_gemini(build_prompt(old))


def sanitize_svg(svg_text):
    """Strip unsafe tags/attrs and normalize root dimensions before rasterizing."""
    if not svg_text or "<svg" not in svg_text.lower():
        return None
    s = svg_text.strip()
    s = re.sub(r"```(?:svg|xml)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    start = s.lower().find("<svg")
    end = s.lower().rfind("</svg>")
    if start == -1 or end == -1:
        return None
    s = s[start : end + 6]
    # Remove any script/style/foreignObject/image tags before XML parse.
    for tag in ("script", "foreignObject", "style", "image"):
        s = re.sub(rf"<{tag}\b[^>]*>.*?</{tag}>", "", s, flags=re.I | re.S)
        s = re.sub(rf"<{tag}\b[^>]*/>", "", s, flags=re.I)
    try:
        root = ET.fromstring(s)
    except ET.ParseError:
        return None

    banned = {"script", "foreignobject", "style", "image", "iframe", "object", "embed"}
    for parent in list(root.iter()):
        for child in list(parent):
            local = child.tag.split("}")[-1].lower()
            if local in banned:
                parent.remove(child)
                continue
            for attr in list(child.attrib):
                attr_l = attr.split("}")[-1].lower()
                val = child.attrib[attr].strip()
                if attr_l.startswith("on"):
                    del child.attrib[attr]
                elif attr_l == "href" and not val.startswith("#"):
                    del child.attrib[attr]
                elif "url(" in val.lower() and not re.fullmatch(r"url\(#[-_a-zA-Z0-9]+\)", val):
                    del child.attrib[attr]

    # Ensure root namespace, viewBox, and output size.
    if "}" not in root.tag:
        root.set("xmlns", "http://www.w3.org/2000/svg")
    if not root.get("viewBox"):
        root.set("viewBox", f"0 0 {W} {H}")
    root.set("width", str(W))
    root.set("height", str(H))
    return ET.tostring(root, encoding="unicode")


def rasterize_svg(svg_text, out_prefix):
    """Render sanitized SVG to RGBA PNG via rsvg-convert; returns PIL RGBA Image or None."""
    if not shutil.which("rsvg-convert"):
        return None
    clean = sanitize_svg(svg_text)
    if not clean:
        return None
    svg_path = f"{out_prefix}.svg"
    png_path = f"{out_prefix}.png"
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(clean)
    try:
        subprocess.run(
            ["rsvg-convert", "-w", str(W), "-h", str(H), "-o", png_path, svg_path],
            check=True,
            timeout=15,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        img = Image.open(png_path).convert("RGBA")
        # Reject blank SVGs (no visible pixels) so fallback renderer takes over.
        alpha_extrema = img.getchannel("A").getextrema()
        if alpha_extrema[1] < 10:
            return None
        return img
    except Exception:
        return None


def make_base_canvas(theme):
    """Crisp dark navy/slate documentary blueprint canvas with subtle radial glow and grid."""
    bg = hex_rgb(theme["bg"])
    grid = hex_rgb(theme["grid"])
    accent = hex_rgb(theme["accent"])
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img, "RGBA")

    # Subtle X-ray / blueprint grid
    step = 48
    for x in range(0, W, step):
        alpha = 70 if x % (step * 4) == 0 else 28
        d.line((x, 0, x, H), fill=grid + (alpha,), width=1)
    for y in range(0, H, step):
        alpha = 70 if y % (step * 4) == 0 else 28
        d.line((0, y, W, y), fill=grid + (alpha,), width=1)

    # Subtle center glow rings
    cx, cy = W // 2, 345
    for r, a in ((460, 14), (340, 18), (220, 22)):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=accent + (a,))

    # Corner HUD registration brackets
    blen = 28
    col = accent + (140,)
    for x0, y0, sx, sy in ((28, 28, 1, 1), (W - 28, 28, -1, 1), (28, H - 28, 1, -1), (W - 28, H - 28, -1, -1)):
        d.line((x0, y0, x0 + sx * blen, y0), fill=col, width=2)
        d.line((x0, y0, x0, y0 + sy * blen), fill=col, width=2)

    return img


def clean_narration_for_display(text):
    return re.sub(r"\s*\[pause\]\s*", " ", text, flags=re.I).strip()


def split_for_pauses(text):
    """Split on explicit [pause] markers into at most 3 chunks so deliberate pauses sound real without hammering TTS."""
    raw = [c.strip() for c in re.split(r"\[pause\]", text, flags=re.I) if re.search(r"[A-Za-z0-9]", c)]
    if not raw:
        return [re.sub(r"\[pause\]", "", text, flags=re.I).strip() or "..."]
    if len(raw) > 3:
        raw = [raw[0], raw[1], " ... ".join(raw[2:])]
    return raw


def duration(path):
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
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "3.6", out_path],
            check=True,
        )
        words = display_text.split()
        caps = []
        chunk_count = max(1, math.ceil(len(words) / 7))
        span = 3.2 / chunk_count
        for i in range(0, len(words), 7):
            idx = i // 7
            caps.append((idx * span + 0.1, (idx + 1) * span + 0.1, " ".join(words[i : i + 7])))
        return caps

    chunks = split_for_pauses(text)
    gap_sec = 0.65
    all_words = []
    concat_files = []
    offset = 0.0

    for idx, chunk in enumerate(chunks):
        cpath = f"{work_prefix}_c{idx}.mp3"
        wlist = speak_chunk(chunk, voice, rate, pitch, cpath)
        for s, e, w in wlist:
            all_words.append((s + offset, e + offset, w))
        cdur = duration(cpath)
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


def draw_wrapped(d, text, x, y, size, fill="white", width=40, anchor="la", bold=True, stroke=2, line_gap=1.22):
    for line in textwrap.wrap(str(text), width):
        d.text((x, y), line, font=font(size, bold=bold), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill="black")
        y += int(size * line_gap)
    return y


def draw_fallback_infographic(img, scene, theme, t, dur):
    """Procedural 2D flat vector / cyan X-ray infographic when no valid SVG is supplied."""
    d = ImageDraw.Draw(img, "RGBA")
    accent = hex_rgb(theme["accent"])
    accent2 = hex_rgb(theme["accent2"])
    kind = (scene.get("type") or "vector").lower()
    items = scene.get("items") or []
    a = ease(t / 0.85)

    if kind in ("scale", "compare") and items:
        top = max((abs(float(it.get("value") or 0)) for it in items), default=1) or 1
        panel = (84, 175, W - 84, 520)
        d.rounded_rectangle(panel, radius=16, fill=(4, 22, 34, 200), outline=accent + (130,), width=2)
        unit = scene.get("unit", "")
        if unit:
            d.text((W - 114, 195), f"UNIT: {unit.upper()}", font=font(18, bold=False), fill=accent + (210,), anchor="ra")
        max_bar = 760
        count = min(5, len(items))
        row_h = min(74, 260 // max(1, count))
        start_y = 225 + max(0, (250 - count * row_h) // 2)
        for k, it in enumerate(items[:5]):
            yy = start_y + k * row_h
            val = abs(float(it.get("value") or 0))
            g = ease((t - 0.25 - k * 0.22) / 0.9)
            bw = max(6, int(max_bar * (val / top) * g))
            col = accent if k == count - 1 else accent2
            d.text((120, yy), str(it.get("label", ""))[:32], font=font(24), fill="#eef7ff")
            d.rounded_rectangle((120, yy + 32, 120 + max_bar, yy + 54), radius=6, fill=(20, 50, 68, 170))
            d.rounded_rectangle((120, yy + 32, 120 + bw, yy + 54), radius=6, fill=col + (235,))
            note = str(it.get("note") or f"{it.get('value')} {unit}").strip()
            d.text((120 + max_bar + 20, yy + 28), note[:20], font=font(22), fill=col)

    elif kind == "xray":
        # X-ray cutaway frame + schematic spine + callouts
        frame_box = (110, 170, W - 110, 520)
        d.rounded_rectangle(frame_box, radius=18, fill=(2, 24, 34, 210), outline=accent + (165,), width=2)
        cx, cy = W // 2, 345
        d.ellipse((cx - 320, cy - 110, cx + 320, cy + 110), outline=accent + (185,), width=3, fill=(8, 52, 68, 95))
        d.line((cx - 250, cy, cx + 250, cy), fill=(126, 249, 255, 220), width=4)
        for rx in range(-180, 190, 60):
            rh = 85 - abs(rx) // 4
            d.line((cx + rx, cy - rh, cx + rx, cy + rh), fill=accent + (160,), width=2)
        # Animated leader callouts
        for k, it in enumerate(items[:4]):
            g = ease((t - 0.35 - k * 0.25) / 0.55)
            if g <= 0:
                continue
            px = cx + (-170 + k * 115)
            py = cy - 45 if k % 2 == 0 else cy + 45
            lx = px - 40 if k < 2 else px + 40
            ly = 215 if k % 2 == 0 else 470
            d.ellipse((px - 7, py - 7, px + 7, py + 7), fill=accent2 + (int(255 * g),))
            d.line((px, py, lx, ly), fill=accent2 + (int(210 * g),), width=2)
            label = str(it.get("label", ""))[:22]
            note = str(it.get("note", ""))[:24]
            anchor = "rb" if k % 2 == 0 and k < 2 else ("lb" if k % 2 == 0 else ("rt" if k < 2 else "lt"))
            d.text((lx, ly - 4), f"{label}", font=font(20), fill="#eef7ff", anchor=anchor)
            if note:
                d.text((lx, ly + 18), note, font=font(15, bold=False), fill=accent + (215,), anchor=anchor)

    elif kind == "timeline" and items:
        y_line = 355
        x0, x1 = 150, W - 150
        prog = ease(t / 1.1)
        d.line((x0, y_line, x0 + (x1 - x0) * prog, y_line), fill=accent + (220,), width=4)
        n = min(4, len(items))
        for k, it in enumerate(items[:n]):
            cx = int(x0 + (x1 - x0) * (k / max(1, n - 1))) if n > 1 else W // 2
            g = ease((t - 0.3 - k * 0.25) / 0.5)
            if g <= 0:
                continue
            d.ellipse((cx - 12, y_line - 12, cx + 12, y_line + 12), fill=accent, outline="#eef7ff", width=2)
            top_pos = k % 2 == 0
            box_y = y_line - 140 if top_pos else y_line + 42
            d.line((cx, y_line, cx, box_y + (84 if top_pos else 0)), fill=accent2 + (170,), width=2)
            d.rounded_rectangle((cx - 125, box_y, cx + 125, box_y + 92), radius=10, fill=(10, 22, 34, 220), outline=accent + (135,), width=2)
            d.text((cx, box_y + 18), str(it.get("label", ""))[:18], font=font(22), fill=accent2, anchor="ma")
            note = str(it.get("note", ""))[:44]
            draw_wrapped(d, note, cx, box_y + 46, 16, fill="#eef7ff", width=22, anchor="ma", bold=False, stroke=0, line_gap=1.18)

    elif kind == "list" and items:
        count = min(5, len(items))
        row_h = min(68, 300 // max(1, count))
        sy = 200 + max(0, (300 - count * row_h) // 2)
        for k, it in enumerate(items[:5]):
            g = ease((t - 0.25 - k * max(0.35, (dur - 2.0) / max(3, count + 1))) / 0.55)
            if g <= 0:
                continue
            yy = sy + k * row_h
            shift = int((1 - g) * 90)
            x_left = 120 - shift
            d.rounded_rectangle((x_left, yy, W - 120 - shift, yy + row_h - 12), radius=12, fill=(6, 26, 32, int(215 * g)), outline=accent + (int(150 * g),), width=2)
            d.ellipse((x_left + 18, yy + (row_h - 12) // 2 - 14, x_left + 46, yy + (row_h - 12) // 2 + 14), fill=accent + (int(230 * g),))
            d.text((x_left + 32, yy + (row_h - 12) // 2), f"{k + 1}", font=font(18), fill="#031218", anchor="mm")
            d.text((x_left + 66, yy + (row_h - 12) // 2), str(it.get("label", ""))[:54], font=font(24), fill="#eef7ff", anchor="lm")

    elif kind == "number" or scene.get("number"):
        num = str(scene.get("number", ""))
        unit = str(scene.get("unit", ""))
        r = int(125 + 20 * a)
        d.ellipse((W // 2 - r, 345 - r, W // 2 + r, 345 + r), outline=accent + (140,), width=3)
        d.ellipse((W // 2 - r - 24, 345 - r - 24, W // 2 + r + 24, 345 + r + 24), outline=accent2 + (80,), width=2)
        d.text((W // 2, 320), num, font=font(int(76 + 34 * a)), fill=accent, anchor="mm", stroke_width=4, stroke_fill="black")
        d.text((W // 2, 405), unit.upper(), font=font(30), fill="#eef7ff", anchor="mm", stroke_width=2, stroke_fill="black")

    else:
        # Dramatic flat vector sonar rings for hook/vector/title
        cx, cy = W // 2, 355
        for k in range(3):
            rr = int((70 + k * 75 + (t * 28) % 75))
            alpha = max(18, 175 - rr // 2)
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=accent + (alpha,), width=2)
        cue = scene.get("visual_cue", "")
        if cue:
            draw_wrapped(d, cue, cx, 320, 24, fill="#d7f6ff", width=42, anchor="ma", bold=False, stroke=1)


def draw_scene(scene, base_bg, svg_img, theme, t, dur, caps):
    frame = base_bg.copy()
    accent = hex_rgb(theme["accent"])
    accent2 = hex_rgb(theme["accent2"])
    chapter = (scene.get("chapter") or "hook").lower()
    kind = (scene.get("type") or "vector").lower()

    # Layer 1: Custom Gemini SVG (with subtle cinematic zoom) or built-in procedural infographic
    if svg_img is not None:
        z = 1.0 + 0.045 * (t / max(0.1, dur))
        nw, nh = int(W * z), int(H * z)
        scaled = svg_img.resize((nw, nh), Image.BILINEAR)
        ox, oy = (nw - W) // 2, (nh - H) // 2
        cropped = scaled.crop((ox, oy, ox + W, oy + H))
        frame = Image.alpha_composite(frame.convert("RGBA"), cropped).convert("RGB")
    else:
        draw_fallback_infographic(frame, scene, theme, t, dur)

    d = ImageDraw.Draw(frame, "RGBA")

    # Subtle animated cyan X-ray scanline on biology/xray scenes
    if chapter == "biology" or kind == "xray":
        scan_y = 140 + int(((t * 95) % 400))
        for dy, alpha in ((-10, 12), (-4, 24), (0, 70), (4, 24), (10, 12)):
            d.line((64, scan_y + dy, W - 64, scan_y + dy), fill=accent + (alpha,), width=2)

    # Layer 2: Chapter badge & crisp heading (top-left safe zone y < 130)
    a = ease(t / 0.65)
    label = (scene.get("chapter_label") or theme["label"]).upper()[:28]
    slide = int((1 - a) * 32)
    pill_w = max(210, len(label) * 12 + 54)
    d.rounded_rectangle((62 - slide, 34, 62 - slide + pill_w, 66), radius=16, fill=(4, 18, 28, 215), outline=accent + (185,), width=2)
    d.ellipse((76 - slide, 44, 88 - slide, 56), fill=accent)
    d.text((98 - slide, 50), label, font=font(16), fill=accent, anchor="lm")

    head = scene.get("heading", "").strip()
    if head:
        d.text((64 - slide, 82), head, font=font(38), fill="#f3f9fc", stroke_width=3, stroke_fill="black")
        d.line((64, 128, 64 + int(min(320, max(120, len(head) * 15)) * a), 128), fill=accent2 + (220,), width=3)

    # Layer 3: Crisp bottom subtitle pill
    active_cap = ""
    for s, e, txt in caps:
        if s <= t <= e + 0.3:
            active_cap = txt
            break
    if active_cap:
        lines = textwrap.wrap(active_cap, 52)[:2]
        box_h = 34 + len(lines) * 36
        box_y = H - 30 - box_h
        d.rounded_rectangle((120, box_y, W - 120, box_y + box_h), radius=12, fill=(2, 10, 18, 215), outline=accent + (90,), width=1)
        yy = box_y + 15
        for line in lines:
            d.text((W // 2, yy), line, font=font(28), fill="white", anchor="ma", stroke_width=2, stroke_fill="black")
            yy += 36

    # Layer 4: Thin glowing progress bar
    pw = int(W * min(1.0, t / max(0.1, dur)))
    d.rectangle((0, H - 6, W, H), fill=(10, 28, 40, 220))
    d.rectangle((0, H - 6, pw, H), fill=accent)

    # Soft scene fade in / fade out
    fade = min(1.0, t / 0.35, (dur - t) / 0.35)
    if fade < 1.0:
        frame = Image.blend(Image.new("RGB", (W, H), "black"), frame, max(0.0, fade))
    return frame


def render_thumbnail(scene, base_bg, svg_img, theme):
    frame = base_bg.copy()
    accent = hex_rgb(theme["accent"])
    accent2 = hex_rgb(theme["accent2"])
    if svg_img is not None:
        frame = Image.alpha_composite(frame.convert("RGBA"), svg_img).convert("RGB")
    else:
        draw_fallback_infographic(frame, scene, theme, 2.0, 6.0)
    # Dark scrim so thumbnail title pops on small phone screens
    overlay = Image.new("RGBA", (W, H), (2, 10, 18, 120))
    frame = Image.alpha_composite(frame.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(frame, "RGBA")
    d.rounded_rectangle((62, 48, 270, 86), radius=18, fill=accent2 + (235,))
    d.text((166, 67), "DOCUMENTARY", font=font(20), fill="#08121a", anchor="mm")
    end_y = draw_wrapped(d, TITLE.upper(), W // 2, 235, 64, fill="#ffffff", width=22, anchor="ma", bold=True, stroke=5, line_gap=1.18)
    bar_y = min(610, max(440, end_y + 24))
    d.rectangle((W // 2 - 140, bar_y, W // 2 + 140, bar_y + 8), fill=accent)
    frame.save("output/thumbnail.jpg", quality=92)


def render_scene(i, scene, voice, rate, pitch):
    chapter = (scene.get("chapter") or "hook").lower()
    theme = CHAPTER_THEMES.get(chapter, CHAPTER_THEMES["hook"])
    base_bg = make_base_canvas(theme)
    svg_img = rasterize_svg(scene.get("svg", ""), f"work/{i}_art")
    audio = f"work/{i}.mp3"
    caps = speak(scene["narration"], voice, rate, pitch, audio, f"work/{i}")
    dur = duration(audio) + 0.9
    frames = max(int(dur * FPS), FPS)
    out_mp4 = f"work/{i}.mp4"
    ff = subprocess.Popen(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", audio, "-af", "apad", "-t", str(frames / FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2",
            out_mp4,
        ],
        stdin=subprocess.PIPE,
    )
    for n in range(frames):
        ff.stdin.write(draw_scene(scene, base_bg, svg_img, theme, n / FPS, frames / FPS, caps).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit(f"ffmpeg failed on scene {i}")
    if i == 0:
        render_thumbnail(scene, base_bg, svg_img, theme)
    mode = "SVG" if svg_img is not None else "vector-fallback"
    print(f"scene {i + 1} [{chapter}/{mode}] done ({frames / FPS:.1f}s)", flush=True)
    return frames / FPS, mode


def main():
    if not TITLE:
        raise SystemExit("TITLE is empty")
    os.makedirs("work", exist_ok=True)
    os.makedirs("output", exist_ok=True)

    history = load_history()
    key = hashlib.sha1(" ".join(TITLE.lower().split()).encode()).hexdigest()[:12]
    old = history.get(key, [])

    script = write_script(old)
    with open("output/script.json", "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=2)

    voice = rng.choice([v for v in VOICES if not old or v != old[-1].get("voice")] or VOICES)
    rate = f"{rng.randrange(-10, -4):+d}%"
    pitch = f"{rng.randrange(-4, -1):+d}Hz"
    print(f"Voice: {voice} (rate={rate}, pitch={pitch}), Target length: {MINUTES}m", flush=True)

    chapters, cues, full_narration, clock, svg_ok = [], [], [], 0.0, 0
    scenes = script["scenes"]
    for i, scene in enumerate(scenes):
        ts = f"{int(clock // 60)}:{int(clock % 60):02d}"
        ch = (scene.get("chapter_label") or scene.get("chapter") or "").upper()
        hd = scene.get("heading", "")
        chapters.append(f"{ts} {ch} — {hd}".strip(" —"))
        cues.append(f"[{ts} | {ch}] {scene.get('visual_cue', '').strip()}")
        full_narration.append(f"## {ch} — {hd}\n{scene.get('narration', '')}\nVisual: {scene.get('visual_cue', '')}")
        elapsed, mode = render_scene(i, scene, voice, rate, pitch)
        if mode == "SVG":
            svg_ok += 1
        clock += elapsed

    with open("work/list.txt", "w", encoding="utf-8") as f:
        f.writelines(f"file '{i}.mp4'\n" for i in range(len(scenes)))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", "work/list.txt", "-c", "copy", "-movflags", "+faststart", "output/video.mp4"],
        check=True,
    )

    with open("output/youtube.txt", "w", encoding="utf-8") as f:
        f.write(
            "TITLE\n%s\n\nDESCRIPTION\n%s\n\nCHAPTERS\n%s\n\nVISUAL CUES (2D VECTOR / CYAN X-RAY)\n%s\n\nFULL SCRIPT\n%s\n\nTAGS\n%s\n"
            % (
                script.get("youtube_title", TITLE),
                script.get("description", ""),
                "\n".join(chapters),
                "\n".join(cues),
                "\n\n".join(full_narration),
                ", ".join(script.get("tags", [])),
            )
        )

    history[key] = old + [
        {
            "voice": voice,
            "minutes": MINUTES,
            "svg_scenes": svg_ok,
            "opening": clean_narration_for_display(scenes[0]["narration"])[:160],
            "headings": " | ".join(s.get("heading", "") for s in scenes),
        }
    ]
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=1)

    print(f"Done! Duration: {clock:.1f}s, Custom SVG scenes: {svg_ok}/{len(scenes)}", flush=True)


if __name__ == "__main__":
    main()

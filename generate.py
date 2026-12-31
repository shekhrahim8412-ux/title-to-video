"""Title -> minimalist 2D flat-vector animated documentary video (English only) with Gemini script & SVG visuals + environmental SFX."""
import asyncio
import hashlib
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
MINUTES = max(1, min(15, int(os.environ.get("MINUTES") or 5)))
LANGUAGE = "English"
FAKE = os.environ.get("FAKE") == "1"  # offline test: no API, no TTS

# Fast Flash-Lite first to avoid long thinking timeouts; fall back to other Flash models.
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
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FONT_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

PALETTE = {
    "bg_top": (4, 10, 20),
    "bg_bottom": (10, 24, 44),
    "glow": (36, 98, 138),
    "accent": (94, 198, 224),
    "accent_warm": (224, 172, 92),
    "muted": (122, 148, 172),
    "text": (236, 244, 250),
    "panel": (6, 15, 28),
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


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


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
    target_words = MINUTES * 135
    target_scenes = scene_count_target(MINUTES)
    words_per_scene = max(24, target_words // target_scenes)
    used = "\n".join(
        f"- opening: {o.get('opening', '')}; headings: {o.get('headings', '')}"
        for o in old[-8:]
    )
    script_lang_rule = (
        "Write the exact voiceover, titles, labels, and all text strictly in natural, engaging English suitable for a male narrator."
    )
    return f"""[ MINIMALIST 2D ANIMATED DOCUMENTARY SCRIPT GENERATOR

Act as a professional documentary writer, science storyteller, animation director, and cinematic scriptwriter.

Your task is to create a complete, highly engaging documentary script inspired by minimalist 2D animated educational documentaries.

TOPIC: {TITLE}

VIDEO SETTINGS

- Duration: {MINUTES} minute(s) (approximately {target_words} spoken narration words total across {target_scenes} sequential scenes, ~{words_per_scene} words per scene).
- Animation: Minimalist 2D flat-vector animation.
- Visual style: Dark cinematic educational explainer.
- Narration: Natural, engaging male voice.
- Language: English.
- No live-action presenter.
- No talking-head footage.
- No unnecessary background music.
- Use appropriate environmental sound effects.

1. STORYTELLING STYLE

Create a documentary that feels like a fascinating animated mystery.

The storytelling must:

- Begin with a powerful curiosity-driven hook.
- Introduce an interesting question or mystery.
- Build curiosity gradually.
- Explain complicated concepts using simple examples.
- Include surprising discoveries and unexpected facts.
- Maintain suspense throughout the documentary.
- Connect every scene naturally.
- End with a memorable conclusion.

Avoid boring textbook-style explanations.

Make the audience feel that they are discovering something new.

2. VISUAL ANIMATION STYLE

Every scene must follow this visual direction:

- Minimalist 2D flat-vector illustrations.
- Clean geometric shapes.
- Simple cartoon characters and animal designs.
- Dark navy, black, deep blue and muted color palette.
- Subtle gradients and atmospheric lighting.
- Simple but expressive character movements.
- Animated scientific diagrams.
- Underwater environments when relevant.
- Animated geographical maps when relevant.
- Floating particles and environmental details.
- Smooth camera pans, zooms and transitions.
- Clean typography and animated labels.

Keep character designs, colors and illustration styles consistent throughout the video.

3. SCENE-BY-SCENE SCRIPT

Divide the complete documentary into sequential scenes.

Each scene must contain:

SCENE NUMBER AND TIMESTAMP

VOICEOVER:
Write the exact narration that the narrator will speak.

VISUAL DESCRIPTION:
Describe exactly what appears on screen.

ANIMATION:
Explain character movement, object movement, camera movement and transitions.

ON-SCREEN TEXT:
Provide short labels, numbers, scientific terms or important facts.

SOUND DESIGN:
Specify relevant environmental sounds and sound effects.

4. STORY CONTINUITY

Strictly follow these rules:

- Every scene must continue from the previous scene.
- No random scene changes.
- No disconnected visual sequences.
- No unnecessary repetition.
- Voiceover must perfectly match the visuals.
- Show the subject being discussed at that exact moment.
- Introduce new visual elements whenever the narration introduces a new concept.
- Maintain consistent character proportions and visual identity.

5. RETENTION ENGINE

Use these storytelling techniques:

- First 5 seconds: Powerful hook.
- Every 15–25 seconds: Introduce a new curiosity element.
- Use unexpected facts and visual surprises.
- Create unanswered questions and resolve them later.
- Use simple visual comparisons to explain difficult concepts.
- Maintain a natural storytelling rhythm.
- Avoid unnecessarily long explanations.

6. FACTUAL ACCURACY

- Use scientifically and historically reliable information.
- Never invent statistics, dates or discoveries.
- Clearly distinguish scientific facts from hypothetical scenarios.
- If a topic involves a What If scenario, make the hypothetical nature clear.
- Avoid presenting speculation as established fact.

7. ENDING

Create a satisfying ending that:

- Answers the central question.
- Reveals the biggest takeaway.
- Leaves the audience thinking.
- Includes a natural YouTube subscription call-to-action.

8. FINAL OUTPUT FORMAT

First provide:

1. Documentary title.
2. Main concept.
3. Opening hook.
4. Complete scene-by-scene script.
5. Exact {LANGUAGE} voiceover.
6. Visual descriptions.
7. Animation directions.
8. On-screen text.
9. Sound effects.
10. Final conclusion.

IMPORTANT:
The final documentary must look and feel like a professionally produced minimalist 2D animated educational documentary.

Do not generate generic stock-footage instructions.

Do not use photorealistic 3D animation.

Do not use live-action presenters.

Prioritize visual storytelling, scientific explanations, curiosity, suspense and perfect voiceover-to-animation synchronization.

Make every scene visually interesting and meaningfully different from the previous scene. ]

ADDITIONAL RENDERING INSTRUCTIONS (REQUIRED FOR AUTOMATED VIDEO BUILD):
- {script_lang_rule}
- You may insert up to 2 `[pause]` markers inside a scene's voiceover for deliberate dramatic pauses.
- Variation code: {rng.getrandbits(40):x}.
- Earlier runs on this topic (pick a fresh angle, hook, structure, and visuals):
{used or "none"}
- For EVERY scene, generate a custom minimalist 2D flat-vector illustration inside the "svg" field:
  - viewBox="0 0 1280 720" with transparent background (our renderer paints the dark navy/deep blue gradient backdrop and animated floating particles behind it).
  - Use clean geometric shapes, subtle SVG linearGradient/radialGradient atmospheric lighting, consistent dark navy/deep blue/muted palette (#0d2238, #163654, #2b5c82, #5ec6e0, #e0ac5c, #c9d9e6).
  - Keep ALL main illustrations and labels inside the safe middle area: x between 60 and 1220, y between 110 and 545.
    (Leave y < 110 open for scene number/timestamp badge and on-screen heading, and y > 545 open for live subtitles.)
  - Keep each SVG clean and compact (12–40 elements: rect, circle, ellipse, line, polyline, polygon, path, text, g, defs, linearGradient, radialGradient).
  - Use font-family="FreeSans, DejaVu Sans, sans-serif" on SVG text elements.
  - NO <script>, NO <image>, NO <foreignObject>, NO <style>, NO external URLs.

Return ONLY valid JSON with this exact schema:
{{
  "youtube_title": str,
  "main_concept": str,
  "opening_hook": str,
  "description": str,
  "tags": [str],
  "conclusion": str,
  "scenes": [
    {{
      "scene_number": int,
      "timestamp": str (e.g. "0:00-0:20"),
      "voiceover": str (exact narration in English),
      "visual_description": str,
      "animation": str,
      "camera_move": "zoom_in|zoom_out|pan_left|pan_right|drift_up",
      "on_screen_text": str (short punchy label/fact/number, max 7 words),
      "sound_design": str (environmental SFX description, no unnecessary BGM),
      "sfx_type": "underwater|sonar|wind|heartbeat|rumble|whoosh|rain|pulse|none",
      "particles": "bubbles|dust|snow|none",
      "svg": str (compact valid <svg viewBox="0 0 1280 720" ...>...</svg>)
    }}
  ]
}}"""


def fake_script():
    return {
        "youtube_title": TITLE,
        "main_concept": "A minimalist 2D animated mystery exploring the hidden scale and biology beneath the surface.",
        "opening_hook": "Picture this... beneath you, nothing but dark blue silence.",
        "description": "Offline minimalist 2D animated documentary test.",
        "tags": ["documentary", "science", "2d animation", "explainer"],
        "conclusion": "Understanding nature replaces fear with respect. Subscribe for more animated deep dives.",
        "scenes": [
            {
                "scene_number": 1,
                "timestamp": "0:00-0:12",
                "voiceover": "Picture this... [pause] You float in deep open water. Then a massive geometric shadow slowly rises beneath you.",
                "visual_description": "Dark navy underwater ocean gradient with tiny diver silhouette above a massive geometric shadow.",
                "animation": "Slow camera zoom in while diver gently floats and subtle sonar rings expand.",
                "camera_move": "zoom_in",
                "on_screen_text": "DEPTH: 120 METERS • UNKNOWN SIGNAL",
                "sound_design": "Deep muffled underwater current with a soft distant sonar ping.",
                "sfx_type": "sonar",
                "particles": "bubbles",
                "svg": (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
                    '<defs><radialGradient id="spot" cx="50%" cy="22%" r="60%">'
                    '<stop offset="0%" stop-color="#5ec6e0" stop-opacity="0.32"/>'
                    '<stop offset="100%" stop-color="#05101e" stop-opacity="0"/>'
                    '</radialGradient></defs>'
                    '<rect x="60" y="110" width="1160" height="435" fill="url(#spot)"/>'
                    '<circle cx="640" cy="360" r="175" fill="none" stroke="#5ec6e0" stroke-opacity="0.22" stroke-width="2" stroke-dasharray="10 10"/>'
                    '<circle cx="640" cy="360" r="110" fill="none" stroke="#5ec6e0" stroke-opacity="0.4" stroke-width="2"/>'
                    '<path d="M250 420 C430 330, 770 315, 1020 398 C860 475, 440 490, 250 420 Z" fill="#102944" stroke="#5ec6e0" stroke-opacity="0.65" stroke-width="2.5"/>'
                    '<circle cx="640" cy="228" r="13" fill="#e0ac5c"/>'
                    '<line x1="640" y1="242" x2="640" y2="294" stroke="#e0ac5c" stroke-width="6" stroke-linecap="round"/>'
                    '<line x1="640" y1="265" x2="615" y2="285" stroke="#e0ac5c" stroke-width="4" stroke-linecap="round"/>'
                    '<line x1="640" y1="265" x2="665" y2="285" stroke="#e0ac5c" stroke-width="4" stroke-linecap="round"/>'
                    '<text x="640" y="520" fill="#9ad8ea" font-family="FreeSans, DejaVu Sans, sans-serif" font-size="22" text-anchor="middle">120 m DEPTH  •  SIGNAL DETECTED</text>'
                    '</svg>'
                ),
            },
            {
                "scene_number": 2,
                "timestamp": "0:12-0:24",
                "voiceover": "Side by side, a human looks impossibly small. [pause] Yet the real mystery lies inside its sound.",
                "visual_description": "Flat geometric scale comparison diagram with muted blue silhouettes and clean labels.",
                "animation": "Smooth camera pan right revealing scale markers.",
                "camera_move": "pan_right",
                "on_screen_text": "SCALE: 1.8m vs 18m",
                "sound_design": "Gentle low underwater hush.",
                "sfx_type": "underwater",
                "particles": "dust",
                "svg": "",
            },
            {
                "scene_number": 3,
                "timestamp": "0:24-0:36",
                "voiceover": "Scientists discovered its acoustic clicks travel for miles. [pause] Sound becomes sight in complete darkness.",
                "visual_description": "Minimalist animated acoustic wave rings moving across deep blue grid.",
                "animation": "Camera gently drifts upward as sound pulses expand.",
                "camera_move": "drift_up",
                "on_screen_text": "ACOUSTIC PULSE: 200+ dB",
                "sound_design": "Soft rhythmic low pulse echo.",
                "sfx_type": "pulse",
                "particles": "bubbles",
                "svg": (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">'
                    '<rect x="110" y="155" width="1060" height="355" rx="18" fill="#091a2e" fill-opacity="0.72" stroke="#2d6488" stroke-width="2"/>'
                    '<path d="M180 330 Q300 210 420 330 T660 330 T900 330 T1110 330" fill="none" stroke="#5ec6e0" stroke-width="4"/>'
                    '<path d="M180 330 Q300 260 420 330 T660 330 T900 330 T1110 330" fill="none" stroke="#e0ac5c" stroke-opacity="0.7" stroke-width="2.5"/>'
                    '<circle cx="290" cy="330" r="10" fill="#e0ac5c"/>'
                    '<circle cx="940" cy="330" r="10" fill="#5ec6e0"/>'
                    '<text x="640" y="470" fill="#cfe6f5" font-family="FreeSans, DejaVu Sans, sans-serif" font-size="22" text-anchor="middle">NAVIGATING DARKNESS WITH SOUND</text>'
                    '</svg>'
                ),
            },
        ],
    }


def write_script(old):
    if FAKE:
        return fake_script()
    return ask_gemini(build_prompt(old))


def sanitize_svg(svg_text):
    """Strip unsafe tags/attrs and enforce safe bilingual fonts + dimensions."""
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
            if local in ("text", "tspan"):
                child.set("font-family", "FreeSans, DejaVu Sans, sans-serif")

    if "}" not in root.tag:
        root.set("xmlns", "http://www.w3.org/2000/svg")
    if not root.get("viewBox"):
        root.set("viewBox", f"0 0 {W} {H}")
    root.set("width", str(W))
    root.set("height", str(H))
    return ET.tostring(root, encoding="unicode")


def rasterize_svg(svg_text, out_prefix):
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
        if img.getchannel("A").getextrema()[1] < 10:
            return None
        return img
    except Exception:
        return None


def make_backdrop():
    """Dark navy -> deep blue vertical atmospheric gradient with subtle spotlight."""
    img = Image.new("RGB", (W, H), PALETTE["bg_top"])
    px = ImageDraw.Draw(img)
    r0, g0, b0 = PALETTE["bg_top"]
    r1, g1, b1 = PALETTE["bg_bottom"]
    for y in range(H):
        f = y / max(1, H - 1)
        px.line(
            (0, y, W, y),
            fill=(int(r0 + (r1 - r0) * f), int(g0 + (g1 - g0) * f), int(b0 + (b1 - b0) * f)),
        )
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay, "RGBA")
    gr, gg, gb = PALETTE["glow"]
    cx, cy = W // 2, 310
    for rad, alpha in ((540, 14), (390, 18), (250, 22), (140, 20)):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(gr, gg, gb, alpha))
    # Very faint geometric framing ticks
    accent = PALETTE["accent"]
    for x0, y0, sx, sy in ((24, 24, 1, 1), (W - 24, 24, -1, 1), (24, H - 24, 1, -1), (W - 24, H - 24, -1, -1)):
        d.line((x0, y0, x0 + sx * 22, y0), fill=accent + (95,), width=2)
        d.line((x0, y0, x0, y0 + sy * 22), fill=accent + (95,), width=2)
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def make_particles(kind, seed_idx):
    if kind == "none":
        return []
    r = random.Random(seed_idx * 97 + 13)
    count = 28 if kind == "bubbles" else (34 if kind == "snow" else 26)
    items = []
    for _ in range(count):
        items.append(
            {
                "x": r.uniform(0, W),
                "y": r.uniform(0, H),
                "rad": r.uniform(2.0, 6.5 if kind == "bubbles" else 3.2),
                "speed": r.uniform(14, 38) if kind == "bubbles" else (r.uniform(18, 42) if kind == "snow" else r.uniform(6, 16)),
                "drift": r.uniform(-10, 10),
                "phase": r.uniform(0, math.tau),
                "alpha": r.randint(35, 95),
            }
        )
    return items


def draw_particles(img, kind, particles, t):
    if not particles:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for p in particles:
        if kind == "bubbles":
            x = (p["x"] + math.sin(t * 0.9 + p["phase"]) * 12) % W
            y = (p["y"] - t * p["speed"]) % H
            r = p["rad"]
            d.ellipse((x - r, y - r, x + r, y + r), outline=(145, 222, 240, p["alpha"]), width=1)
        elif kind == "snow":
            x = (p["x"] + t * p["drift"]) % W
            y = (p["y"] + t * p["speed"]) % H
            r = p["rad"]
            d.ellipse((x - r, y - r, x + r, y + r), fill=(215, 232, 245, p["alpha"]))
        else:
            x = (p["x"] + t * p["drift"]) % W
            y = (p["y"] - t * p["speed"] * 0.4 + math.sin(t * 0.6 + p["phase"]) * 10) % H
            r = p["rad"]
            d.ellipse((x - r, y - r, x + r, y + r), fill=(150, 200, 225, p["alpha"]))


def clean_narration_for_display(text):
    return re.sub(r"\s*\[pause\]\s*", " ", str(text), flags=re.I).strip()


def split_for_pauses(text):
    raw = [c.strip() for c in re.split(r"\[pause\]", str(text), flags=re.I) if re.search(r"[^\s\.,!?;:\-—…।]", c)]
    if not raw:
        return [clean_narration_for_display(text) or "..."]
    if len(raw) > 3:
        raw = [raw[0], raw[1], " ".join(raw[2:])]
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


def generate_sfx_wav(sfx_type, dur, out_wav):
    """Create subtle procedural environmental SFX (no unnecessary background music)."""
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
        filt = f"anoisesrc=color=brown:duration={d}:amplitude=0.16,lowpass=f=95"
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
    gap_sec = 0.58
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


def draw_wrapped(d, text, x, y, size, fill="white", width=36, anchor="la", bold=True, stroke=2, line_gap=1.28):
    for line in textwrap.wrap(str(text), width):
        d.text((x, y), line, font=font(size, bold=bold), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill="black")
        y += int(size * line_gap)
    return y


def draw_fallback_visual(img, scene, t, dur):
    """Minimalist 2D flat-vector dark-cinematic fallback when Gemini SVG is missing/invalid."""
    d = ImageDraw.Draw(img, "RGBA")
    accent = PALETTE["accent"]
    warm = PALETTE["accent_warm"]
    a = ease(t / 0.9)

    # Flat geometric layered horizon / ocean waves / depth bands
    wave_shift = math.sin(t * 0.7) * 18
    d.polygon([(0, 445 + wave_shift), (320, 415), (680, 455), (990, 418), (W, 442), (W, H), (0, H)], fill=(12, 34, 56, 210))
    d.polygon([(0, 495 - wave_shift * 0.6), (410, 468), (850, 505), (W, 476), (W, H), (0, H)], fill=(8, 22, 38, 230))

    # Central minimalist geometric focus ring + card
    cx, cy = W // 2, 315
    for k in range(3):
        rr = int(95 + k * 55 + ((t * 18) % 55))
        al = max(14, 95 - k * 25)
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=accent + (al,), width=2)

    card = (170, 200, W - 170, 425)
    d.rounded_rectangle(card, radius=18, fill=(8, 22, 38, 205), outline=accent + (int(130 * a),), width=2)
    text = (scene.get("on_screen_text") or scene.get("visual_description") or "").strip()
    if text:
        end_y = draw_wrapped(d, text, cx, 265, 34, fill=PALETTE["text"], width=30, anchor="ma", bold=True, stroke=2)
        d.rectangle((cx - 80, min(392, end_y + 18), cx + 80, min(397, end_y + 23)), fill=warm)


def apply_camera_move(svg_img, move, progress):
    p = ease_in_out(progress)
    if move == "zoom_out":
        z = 1.07 - 0.07 * p
        fx, fy = 0.5, 0.5
    elif move == "pan_left":
        z = 1.08
        fx, fy = 0.85 - 0.7 * p, 0.5
    elif move == "pan_right":
        z = 1.08
        fx, fy = 0.15 + 0.7 * p, 0.5
    elif move == "drift_up":
        z = 1.08
        fx, fy = 0.5, 0.85 - 0.7 * p
    else:  # zoom_in
        z = 1.0 + 0.065 * p
        fx, fy = 0.5, 0.5
    nw, nh = int(W * z), int(H * z)
    scaled = svg_img.resize((nw, nh), Image.BILINEAR)
    ox = int((nw - W) * fx)
    oy = int((nh - H) * fy)
    return scaled.crop((ox, oy, ox + W, oy + H))


def draw_scene(scene, backdrop, svg_img, particles, t, dur, caps):
    frame = backdrop.copy()
    accent = PALETTE["accent"]
    warm = PALETTE["accent_warm"]
    kind = (scene.get("particles") or "dust").lower()

    if svg_img is not None:
        cam = apply_camera_move(svg_img, scene.get("camera_move", "zoom_in"), t / max(0.1, dur))
        frame = Image.alpha_composite(frame.convert("RGBA"), cam).convert("RGB")
    else:
        draw_fallback_visual(frame, scene, t, dur)

    draw_particles(frame, kind, particles, t)
    d = ImageDraw.Draw(frame, "RGBA")

    # Top-left scene pill & on-screen label (y < 105 safe zone)
    a = ease(t / 0.65)
    slide = int((1 - a) * 26)
    snum = int(scene.get("scene_number") or 1)
    ts = str(scene.get("timestamp") or "").strip()
    badge = f"SCENE {snum:02d}" + (f"  •  {ts}" if ts else "")
    bw = max(165, len(badge) * 11 + 42)
    d.rounded_rectangle((54 - slide, 26, 54 - slide + bw, 58), radius=15, fill=(4, 14, 26, 215), outline=accent + (165,), width=2)
    d.ellipse((68 - slide, 36, 80 - slide, 48), fill=warm)
    d.text((89 - slide, 42), badge, font=font(16), fill=accent, anchor="lm")

    on_screen = str(scene.get("on_screen_text") or "").strip()
    if on_screen and svg_img is not None:
        d.text((56 - slide, 68), on_screen[:52], font=font(28), fill=PALETTE["text"], stroke_width=2, stroke_fill="black")
        d.line((56, 106, 56 + int(220 * a), 106), fill=warm + (210,), width=3)

    # Bottom subtitle pill
    active_cap = ""
    for s, e, txt in caps:
        if s <= t <= e + 0.3:
            active_cap = txt
            break
    if active_cap:
        lines = textwrap.wrap(active_cap, 46)[:2]
        box_h = 34 + len(lines) * 38
        box_y = H - 28 - box_h
        d.rounded_rectangle((110, box_y, W - 110, box_y + box_h), radius=12, fill=(3, 10, 18, 215), outline=accent + (85,), width=1)
        yy = box_y + 15
        for line in lines:
            d.text((W // 2, yy), line, font=font(27), fill="white", anchor="ma", stroke_width=2, stroke_fill="black")
            yy += 38

    # Progress bar + soft fade transition
    pw = int(W * min(1.0, t / max(0.1, dur)))
    d.rectangle((0, H - 5, W, H), fill=(10, 24, 38, 220))
    d.rectangle((0, H - 5, pw, H), fill=accent)

    fade = min(1.0, t / 0.4, (dur - t) / 0.4)
    if fade < 1.0:
        frame = Image.blend(Image.new("RGB", (W, H), "black"), frame, max(0.0, fade))
    return frame


def render_thumbnail(scene, backdrop, svg_img):
    frame = backdrop.copy()
    if svg_img is not None:
        frame = Image.alpha_composite(frame.convert("RGBA"), svg_img).convert("RGB")
    else:
        draw_fallback_visual(frame, scene, 1.5, 4.0)
    overlay = Image.new("RGBA", (W, H), (3, 10, 18, 128))
    frame = Image.alpha_composite(frame.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(frame, "RGBA")
    d.rounded_rectangle((56, 44, 290, 82), radius=18, fill=PALETTE["accent_warm"] + (235,))
    d.text((173, 63), "2D DOCUMENTARY", font=font(19), fill="#08121a", anchor="mm")
    end_y = draw_wrapped(d, TITLE, W // 2, 235, 58, fill="#ffffff", width=22, anchor="ma", bold=True, stroke=5, line_gap=1.24)
    bar_y = min(615, max(440, end_y + 24))
    d.rectangle((W // 2 - 140, bar_y, W // 2 + 140, bar_y + 7), fill=PALETTE["accent"])
    frame.save("output/thumbnail.jpg", quality=92)


def render_scene(i, scene, backdrop, voice, rate, pitch):
    svg_img = rasterize_svg(scene.get("svg", ""), f"work/{i}_art")
    particles = make_particles((scene.get("particles") or "dust").lower(), i + 1)
    voiceover_text = scene.get("voiceover") or scene.get("narration") or ""
    voice_mp3 = f"work/{i}_vo.mp3"
    caps = speak(voiceover_text, voice, rate, pitch, voice_mp3, f"work/{i}")
    dur = duration(voice_mp3) + 0.85
    frames = max(int(dur * FPS), FPS)
    exact_dur = frames / FPS

    # Optional subtle environmental SFX mixed under narration (no background music).
    sfx_wav = generate_sfx_wav(scene.get("sfx_type", "none"), exact_dur, f"work/{i}_sfx.wav")
    out_mp4 = f"work/{i}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", voice_mp3]
    if sfx_wav:
        cmd += [
            "-i", sfx_wav,
            "-filter_complex", "[1:a]apad[vo];[2:a]volume=0.14[fx];[vo][fx]amix=inputs=2:duration=first:dropout_transition=0[aout]",
            "-map", "0:v", "-map", "[aout]",
        ]
    else:
        cmd += ["-af", "apad"]
    cmd += [
        "-t", f"{exact_dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2",
        out_mp4,
    ]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(frames):
        ff.stdin.write(draw_scene(scene, backdrop, svg_img, particles, n / FPS, exact_dur, caps).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit(f"ffmpeg failed on scene {i}")
    if i == 0:
        render_thumbnail(scene, backdrop, svg_img)
    mode = "SVG" if svg_img is not None else "vector-fallback"
    sfx_lbl = scene.get("sfx_type") or "none"
    print(f"scene {i + 1} [{mode} | cam={scene.get('camera_move', 'zoom_in')} | sfx={sfx_lbl}] done ({exact_dur:.1f}s)", flush=True)
    return exact_dur, mode


def format_youtube_txt(script, chapters, clock):
    scene_blocks = []
    for s in script.get("scenes", []):
        num = s.get("scene_number", "?")
        ts = s.get("timestamp", "")
        scene_blocks.append(
            "\n".join(
                [
                    f"### SCENE {num} ({ts})",
                    f"VOICEOVER:\n{s.get('voiceover') or s.get('narration') or ''}",
                    f"VISUAL DESCRIPTION:\n{s.get('visual_description', '')}",
                    f"ANIMATION:\n{s.get('animation', '')} [camera: {s.get('camera_move', 'zoom_in')}, particles: {s.get('particles', 'dust')}]",
                    f"ON-SCREEN TEXT:\n{s.get('on_screen_text', '')}",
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
        f"4-9. SCENE-BY-SCENE SCRIPT\n\n" + "\n\n".join(scene_blocks) + "\n\n"
        f"10. FINAL CONCLUSION\n{script.get('conclusion', '')}\n\n"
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

    script = write_script(old)
    with open("output/script.json", "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=2)

    voice = pick_voice(old)
    rate = f"{rng.randrange(-8, -3):+d}%"
    pitch = "-2Hz"
    print(f"Language: {LANGUAGE} | Voice: {voice} (rate={rate}, pitch={pitch}) | Target: {MINUTES}m", flush=True)

    backdrop = make_backdrop()
    chapters, clock, svg_ok = [], 0.0, 0
    scenes = script["scenes"]
    for i, scene in enumerate(scenes):
        ts = f"{int(clock // 60)}:{int(clock % 60):02d}"
        on_txt = (scene.get("on_screen_text") or "").strip()
        chapters.append(f"{ts} Scene {scene.get('scene_number', i + 1)}" + (f" — {on_txt}" if on_txt else ""))
        elapsed, mode = render_scene(i, scene, backdrop, voice, rate, pitch)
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
        f.write(format_youtube_txt(script, chapters, clock))

    history[key] = old + [
        {
            "language": LANGUAGE,
            "voice": voice,
            "minutes": MINUTES,
            "svg_scenes": svg_ok,
            "opening": clean_narration_for_display(scenes[0].get("voiceover") or scenes[0].get("narration") or "")[:160],
            "headings": " | ".join(str(s.get("on_screen_text", "")) for s in scenes),
        }
    ]
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=1)

    print(f"Done! Duration: {clock:.1f}s, Custom SVG scenes: {svg_ok}/{len(scenes)}", flush=True)


if __name__ == "__main__":
    main()

"""Title -> pure 24fps minimalist 2D flat-vector motion-graphics documentary (English).

Zero stock photos, zero Pixabay, zero Wikimedia, zero raw LLM SVG blobs.
- 5 articulated 2D flat-vector creature rigs (normal + glowing cyan X-ray):
  sperm_whale, great_white_shark, saltwater_crocodile, orca, giant_squid
- 10 Vox/Kurzgesagt/Depth-Theory inspired motion-graphics templates:
  encounter_wave, scale_comparison, xray_anatomy, stat_counter, bar_compare,
  incident_timeline, habitat_radar, survival_checklist, depth_pressure, ship_incident
- Strictly English male voiceover (edge-tts) with deliberate [pause] gaps,
  subtle environmental SFX only (no unnecessary BGM), non-overlapping ASS captions,
  sleek top-left chapter pill (NO timestamp), and a topic-aware 16:9 thumbnail.
"""
import asyncio
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import time

import requests
from PIL import Image, ImageDraw, ImageFont

import creature_rigs as rigs
import motion_scenes as ms

W, H, FPS = 1280, 720, 24
TITLE = os.environ.get("TITLE", "").strip()
MINUTES = max(1, min(15, int(os.environ.get("MINUTES") or 5)))
FAKE = os.environ.get("FAKE") == "1"  # offline test: no API, no TTS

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

CREATURE_ONLY_TEMPLATES = {"encounter_wave", "scale_comparison", "xray_anatomy"}
UNIVERSAL_TEMPLATES = [
    "stat_counter",
    "bar_compare",
    "incident_timeline",
    "habitat_radar",
    "survival_checklist",
    "depth_pressure",
]
CREATURE_ROTATION = [
    "encounter_wave",
    "scale_comparison",
    "xray_anatomy",
    "bar_compare",
    "incident_timeline",
    "habitat_radar",
    "depth_pressure",
    "survival_checklist",
    "stat_counter",
]

_fonts = {}
rng = random.SystemRandom()


def detect_subject(title=None, hint=None):
    """Map topic title (or Gemini hint) cleanly to one of the 5 articulated rigs or 'generic'."""
    h = (hint or "").lower().strip()
    if h in rigs.ALL_SUBJECTS:
        # Double-check title doesn't obviously contradict hint (prevents whale fallback bleed)
        t = (title if title is not None else TITLE).lower()
        if h == "sperm_whale" and "sperm whale" not in t and "whale" not in t:
            pass
        else:
            return h
    t = (title if title is not None else TITLE).lower()
    if any(k in t for k in ("saltwater croc", "crocodile", "alligator", "caiman", "gharial", "croc")):
        return "saltwater_crocodile"
    if any(k in t for k in ("orca", "killer whale")):
        return "orca"
    if any(k in t for k in ("giant squid", "colossal squid", "squid", "kraken")):
        return "giant_squid"
    if any(k in t for k in ("great white", "bull shark", "tiger shark", "megalodon", "shark")):
        return "great_white_shark"
    if any(k in t for k in ("sperm whale", "blue whale", "humpback", "whale")):
        return "sperm_whale"
    return "generic"


def allow_ship_incident(title=None, subject="generic"):
    t = (title if title is not None else TITLE).lower()
    return subject == "sperm_whale" or any(k in t for k in ("essex", "whaling", "shipwreck", "titanic", "maritime", "sinking ship", "ocean liner", "ship"))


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
    hint_subj = detect_subject(TITLE)
    ship_ok = allow_ship_incident(TITLE, hint_subj)

    if hint_subj != "generic":
        allowed_modes = (
            "encounter_wave|scale_comparison|xray_anatomy|stat_counter|bar_compare|"
            "incident_timeline|habitat_radar|survival_checklist|depth_pressure"
            + ("|ship_incident" if ship_ok else "")
        )
        mode_guide = f"""ARTICULATED 2D VECTOR RIG AVAILABLE: "{hint_subj}"
Choose a rich mix of 24fps minimalist 2D motion-graphics templates (NEVER repeat the same visual_mode consecutively):
1. "encounter_wave" — diver recoiling with rising air bubbles + animated {hint_subj} gliding in from right + glowing sonar/shockwave rings + energy streaks + callout pill (great for Scene 1 hook!).
2. "scale_comparison" — side-by-side animated {hint_subj} vs 1.8m diver with glowing ruler (set "callout_label", e.g. "6 TO 7 METERS").
3. "xray_anatomy" — glowing cyan/emerald X-ray cutaway with animated scanline sweep and EXACTLY 3 anatomy callouts in "items": [{{"label": str, "note": str}}].
4. "stat_counter" — kinetic rolling number inside pulsing radar rings (set "callout_label" with a real number + unit, e.g. "3,700 PSI" or "230 DECIBELS").
5. "bar_compare" — animated horizontal comparison bars (fill 3-5 items with numeric "value", "label", and "note", plus "unit").
6. "incident_timeline" — animated horizontal timeline with pulsing nodes (fill 3-4 real documented dates/events in "items": [{{"label": "YEAR/DATE", "note": "short event"}}]).
7. "habitat_radar" — minimalist flat-vector world map with pulsing radar pings (set "regions" from: north_atlantic, south_atlantic, atlantic, north_pacific, south_pacific, pacific, indian_ocean, australia, tropics, southeast_asia, arctic, antarctica, mediterranean, north_america, south_america, africa, europe, asia, global).
8. "survival_checklist" — smooth sliding numbered survival protocol cards (fill 3-5 items with "label" and short "note").
9. "depth_pressure" — vertical descent / depth gauge meter with animated ruler ticks (set "callout_label" like "2,000 METERS")."""
        if ship_ok:
            mode_guide += '\n10. "ship_incident" — moonlit 1820 wooden whaling ship rocking on dark waves with a rising twin-lobe whale fluke (ONLY use for whale vs ship / Essex scenes).'
    else:
        allowed_modes = "stat_counter|bar_compare|incident_timeline|habitat_radar|survival_checklist|depth_pressure"
        mode_guide = f"""GENERIC MINIMALIST 2D MOTION-GRAPHICS MODE (NO ANIMAL RIG FOR "{TITLE}")
Use ONLY these 6 pure 2D animated infographic/data templates (NEVER repeat consecutively):
1. "stat_counter" — kinetic rolling number inside pulsing radar rings (set "callout_label" with a real number + unit, e.g. "10,984 METERS" or "1,086 BAR").
2. "bar_compare" — animated horizontal comparison bars (fill 3-5 items with numeric "value", "label", and "note", plus "unit").
3. "incident_timeline" — animated horizontal timeline with pulsing nodes (fill 3-4 real dated milestones in "items": [{{"label": "YEAR/DATE", "note": "short event"}}]).
4. "habitat_radar" — minimalist flat-vector world map with pulsing radar pings (set "regions" from: north_atlantic, south_atlantic, atlantic, north_pacific, south_pacific, pacific, indian_ocean, australia, tropics, southeast_asia, arctic, antarctica, mediterranean, north_america, south_america, africa, europe, asia, global).
5. "survival_checklist" — smooth sliding numbered takeaway/protocol cards (fill 3-5 items with "label" and short "note").
6. "depth_pressure" — vertical depth/pressure gauge meter with animated scrolling ruler ticks (set "callout_label" like "10,984 M")."""

    return f"""[ MINIMALIST 2D ANIMATED DOCUMENTARY SCRIPT & MOTION-GRAPHICS DIRECTOR ]

Act as a professional documentary writer, science storyteller, animation director, and cinematic scriptwriter.
Create a gripping, minimalist 2D flat-vector animated educational documentary inspired by dark cinematic explainers (Depth Theory / Vox / Kurzgesagt pacing).

TOPIC: {TITLE}

VIDEO SETTINGS
- Duration: {MINUTES} minute(s) (~{target_words} spoken English narration words total across {target_scenes} sequential scenes, ~{words_per_scene} words per scene).
- Animation: 100% pure minimalist 2D flat-vector motion graphics (ZERO live-action, ZERO stock footage, ZERO talking head).
- Visual style: Dark cinematic educational explainer (deep teal, navy, emerald or obsidian with glowing cyan/amber vector accents).
- Narration: Calm, suspenseful, grounded English male voice with deliberate pauses (use up to 2 `[pause]` markers inside a scene's voiceover for dramatic tension).
- Language: English strictly.
- Audio: No unnecessary background music. Environmental sound effects only.

STORYTELLING & CONTINUITY RULES
- Open Scene 1 with a powerful second-person curiosity hook ("Picture this...") grounded in a real documented encounter or phenomenon.
- Introduce a fresh curiosity element every 15-25 seconds across short chapters: hook, scale/stat comparison, biology/mechanism, real documented timeline/incidents, habitat/geography, and survival options / memorable conclusion.
- Keep sentences short, vivid, and connected from scene to scene.
- Be strictly factually accurate. Never invent statistics, dates, or discoveries. Clearly label hypothetical "What If" details if applicable.
- End with a satisfying takeaway answering the central question and a natural YouTube subscription CTA.

{mode_guide}

Variation code: {rng.getrandbits(40):x}.
Earlier runs on this topic (use a fresh hook and phrasing):
{used or "none"}

Return ONLY valid JSON matching this schema:
{{
  "subject": "{hint_subj}",
  "youtube_title": str,
  "thumbnail_hook": str (2-3 crisp uppercase words or stat, e.g. "3,700 PSI" or "230 DECIBELS"),
  "thumbnail_sub": str (short uppercase subtitle, 2-4 words, e.g. "IT HEARS YOU.." or "BITE FORCE RECORD"),
  "main_concept": str,
  "opening_hook": str,
  "description": str,
  "tags": [str],
  "conclusion": str,
  "scenes": [
    {{
      "scene_number": int,
      "timestamp": str (e.g. "0:00-0:15"),
      "chapter_label": str (2-3 uppercase words, NO timestamp),
      "visual_mode": "{allowed_modes}",
      "voiceover": str (exact English narration, short gripping sentences, max 2 [pause]),
      "visual_description": str,
      "animation_direction": str,
      "callout_label": str (short crisp stat/fact/title label),
      "sub_label": str (short uppercase descriptor),
      "unit": str (optional unit for bar_compare, e.g. "METERS", "PSI", "KM/H"),
      "on_screen_text": str (short punchy label, max 5 words),
      "items": [{{"label": str, "value": number_or_null, "note": str}}],
      "regions": [str],
      "sound_design": str,
      "sfx_type": "underwater|sonar|wind|heartbeat|rumble|whoosh|rain|pulse|none"
    }}
  ]
}}"""


def fake_script():
    subj = detect_subject(TITLE)
    if subj == "saltwater_crocodile":
        return {
            "subject": subj,
            "youtube_title": TITLE,
            "thumbnail_hook": "3,700 PSI",
            "thumbnail_sub": "DO NOT STEP IN..",
            "main_concept": "Saltwater crocodile ambush physics, scale, jaw anatomy, habitat, and survival protocol.",
            "opening_hook": "Picture this. Murky shallow water. Zero ripples.",
            "description": "Offline pure 2D motion-graphics test (Saltwater Crocodile).",
            "tags": ["saltwater crocodile", "documentary", "2d animation"],
            "conclusion": "Respect apex ambush predators from a safe distance.",
            "scenes": [
                {"scene_number": 1, "timestamp": "0:00-0:08", "chapter_label": "THE AMBUSH", "visual_mode": "encounter_wave", "voiceover": "Picture this. [pause] Murky shallow water. Zero warning ripples.", "visual_description": "Crocodile glides toward diver with shockwave burst.", "animation_direction": "Smooth glide, wave rings, recoil.", "callout_label": "3,700 PSI", "sub_label": "STRONGEST RECORDED BITE", "unit": "", "on_screen_text": "3,700 PSI Bite", "items": [], "regions": [], "sound_design": "Deep rumble", "sfx_type": "rumble"},
                {"scene_number": 2, "timestamp": "0:08-0:15", "chapter_label": "APEX SCALE", "visual_mode": "scale_comparison", "voiceover": "A large male exceeds six meters long.", "visual_description": "Crocodile beside 1.8m diver.", "animation_direction": "Ruler extends.", "callout_label": "6 TO 7 METERS", "sub_label": "SALTWATER CROC vs 1.8m DIVER", "unit": "", "on_screen_text": "6 to 7 Meters", "items": [], "regions": [], "sound_design": "Underwater drone", "sfx_type": "underwater"},
                {"scene_number": 3, "timestamp": "0:15-0:23", "chapter_label": "JAW ANATOMY", "visual_mode": "xray_anatomy", "voiceover": "Inside the skull, massive jaw muscles lock shut with bone-crushing force.", "visual_description": "Emerald X-ray cutaway of crocodile skull and armor.", "animation_direction": "Scanline sweep.", "callout_label": "X-RAY CUTAWAY", "sub_label": "BIOMECHANICS", "unit": "", "on_screen_text": "Jaw Power", "items": [{"label": "LOCKING TEETH", "value": None, "note": "Built to grip, not chew"}, {"label": "BITE MUSCLES", "value": None, "note": "3,700 PSI closing force"}, {"label": "OSTEODERMS", "value": None, "note": "Bony armor plates"}], "regions": [], "sound_design": "Pulse", "sfx_type": "pulse"},
                {"scene_number": 4, "timestamp": "0:23-0:31", "chapter_label": "BITE FORCE", "visual_mode": "bar_compare", "voiceover": "Compare its closing pressure with other apex predators.", "visual_description": "Horizontal animated bar comparison.", "animation_direction": "Bars grow left to right.", "callout_label": "BITE FORCE COMPARISON", "sub_label": "MEASURED IN PSI", "unit": "PSI", "on_screen_text": "PSI Comparison", "items": [{"label": "Lion", "value": 650, "note": "650 PSI"}, {"label": "Great White Shark", "value": 1800, "note": "1,800 PSI"}, {"label": "Saltwater Crocodile", "value": 3700, "note": "3,700 PSI"}], "regions": [], "sound_design": "Whoosh", "sfx_type": "whoosh"},
                {"scene_number": 5, "timestamp": "0:31-0:39", "chapter_label": "DANGER ZONES", "visual_mode": "habitat_radar", "voiceover": "They patrol coastal rivers from Southeast Asia across northern Australia.", "visual_description": "World radar map with pulsing pings.", "animation_direction": "Radar pulses.", "callout_label": "HABITAT RANGE", "sub_label": "COASTAL ESTUARIES & RIVERS", "unit": "", "on_screen_text": "Coastal Range", "items": [], "regions": ["southeast_asia", "australia"], "sound_design": "Sonar ping", "sfx_type": "sonar"},
                {"scene_number": 6, "timestamp": "0:39-0:47", "chapter_label": "SURVIVAL RULES", "visual_mode": "survival_checklist", "voiceover": "Distance is your only real defense near murky banks.", "visual_description": "Numbered survival checklist cards.", "animation_direction": "Cards slide in.", "callout_label": "SURVIVAL PROTOCOL", "sub_label": "ESTUARY SAFETY", "unit": "", "on_screen_text": "Stay Back", "items": [{"label": "Keep 5m+ from the edge", "value": None, "note": "Strike zone"}, {"label": "Avoid dusk and night", "value": None, "note": "Peak ambush"}, {"label": "Never wade in murky water", "value": None, "note": "Zero visibility"}], "regions": [], "sound_design": "Heartbeat", "sfx_type": "heartbeat"},
            ],
        }
    if subj != "generic":
        return {
            "subject": subj,
            "youtube_title": TITLE,
            "thumbnail_hook": "230 DECIBELS",
            "thumbnail_sub": "IT HEARS YOU..",
            "main_concept": f"Offline pure 2D motion-graphics test for {TITLE}.",
            "opening_hook": "Picture this. Dark teal water. Then the signal hits.",
            "description": "Offline pure 2D motion-graphics test.",
            "tags": [subj.replace("_", " "), "documentary", "2d animation"],
            "conclusion": "Respect the deep.",
            "scenes": [
                {"scene_number": 1, "timestamp": "0:00-0:10", "chapter_label": "THE ENCOUNTER", "visual_mode": "encounter_wave", "voiceover": "Picture this. [pause] Dark water. Then the signal hits.", "visual_description": "Diver and creature encounter.", "animation_direction": "Glide and wave burst.", "callout_label": "230 DECIBELS", "sub_label": "APEX ENCOUNTER", "unit": "", "on_screen_text": "230 Decibels", "items": [], "regions": [], "sound_design": "Sonar", "sfx_type": "sonar"},
                {"scene_number": 2, "timestamp": "0:10-0:20", "chapter_label": "ANATOMY", "visual_mode": "xray_anatomy", "voiceover": "Inside lies an extraordinary biological machine.", "visual_description": "X-ray cutaway.", "animation_direction": "Scanline sweep.", "callout_label": "X-RAY SCAN", "sub_label": "INTERNAL ANATOMY", "unit": "", "on_screen_text": "Inside The Giant", "items": [{"label": "SENSORY ORGAN", "value": None, "note": "Detects prey"}, {"label": "CORE MUSCLE", "value": None, "note": "Explosive speed"}, {"label": "SKELETON", "value": None, "note": "Built for pressure"}], "regions": [], "sound_design": "Pulse", "sfx_type": "pulse"},
            ],
        }
    return {
        "subject": "generic",
        "youtube_title": TITLE,
        "thumbnail_hook": "10,984 M",
        "thumbnail_sub": "CRUSHING PRESSURE",
        "main_concept": f"Offline generic 2D motion-graphics test for {TITLE}.",
        "opening_hook": "Picture this. Pitch black water. Over one thousand times surface pressure.",
        "description": "Offline generic pure 2D motion-graphics test.",
        "tags": ["documentary", "science", "2d animation"],
        "conclusion": "The deepest frontier on Earth remains mostly unexplored.",
        "scenes": [
            {"scene_number": 1, "timestamp": "0:00-0:08", "chapter_label": "THE ABYSS", "visual_mode": "stat_counter", "voiceover": "Picture this. [pause] Nearly eleven kilometers straight down.", "visual_description": "Rolling stat counter in radar rings.", "animation_direction": "Counter rolls up.", "callout_label": "10,984 METERS", "sub_label": "CHALLENGER DEEP RECORD", "unit": "", "on_screen_text": "10,984 Meters", "items": [], "regions": [], "sound_design": "Rumble", "sfx_type": "rumble"},
            {"scene_number": 2, "timestamp": "0:08-0:16", "chapter_label": "TIMELINE", "visual_mode": "incident_timeline", "voiceover": "Only a handful of expeditions have ever reached the bottom.", "visual_description": "Animated timeline.", "animation_direction": "Nodes light up.", "callout_label": "EXPEDITION TIMELINE", "sub_label": "HISTORIC DESCENTS", "unit": "", "on_screen_text": "Historic Dives", "items": [{"label": "1875", "value": None, "note": "HMS Challenger sounding"}, {"label": "1960", "value": None, "note": "Trieste first descent"}, {"label": "2019", "value": None, "note": "Five Deeps mapping"}], "regions": [], "sound_design": "Sonar", "sfx_type": "sonar"},
            {"scene_number": 3, "timestamp": "0:16-0:24", "chapter_label": "THE DESCENT", "visual_mode": "depth_pressure", "voiceover": "Every ten meters adds another full atmosphere of weight.", "visual_description": "Scrolling depth meter.", "animation_direction": "Vertical ticks scroll.", "callout_label": "10,984 M", "sub_label": "EXTREME HADAL ZONE", "unit": "M", "on_screen_text": "Crushing Depth", "items": [], "regions": [], "sound_design": "Underwater", "sfx_type": "underwater"},
        ],
    }


def write_script(old):
    if FAKE:
        return fake_script()
    data = ask_gemini_parts([{"text": build_prompt(old)}], temperature=0.95, timeout=180)
    scenes = data.get("scenes") or []
    assert len(scenes) >= 3 and all((s.get("voiceover") or s.get("narration")) for s in scenes)
    subj = detect_subject(TITLE, data.get("subject"))
    print(f"Script ready: {len(scenes)} scenes | subject={subj}", flush=True)
    return data


# ---------------------------------------------------------------------------
# Voiceover & environmental SFX (NO unnecessary background music)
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
# Subtitles (ZERO overlap), badge (NO timestamp), thumbnail
# ---------------------------------------------------------------------------

def ass_time(sec):
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_escape(text):
    return str(text).replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def write_scene_ass(scene, caps, dur, out_ass, include_title=False):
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


def resolve_visual_mode(i, scene, subject, prev_mode):
    """Enforce valid, diverse, topic-safe 2D motion-graphics template."""
    requested = (scene.get("visual_mode") or "").lower().strip()
    items = scene.get("items") or []
    ship_ok = allow_ship_incident(TITLE, subject)

    mode = requested if requested in ms.ALL_TEMPLATES else ""
    if mode == "ship_incident" and not ship_ok:
        mode = ""
    if subject == "generic" and mode in CREATURE_ONLY_TEMPLATES:
        mode = ""
    if mode in ("bar_compare", "incident_timeline", "survival_checklist") and not items:
        mode = ""

    pool = UNIVERSAL_TEMPLATES if subject == "generic" else (CREATURE_ROTATION + (["ship_incident"] if ship_ok else []))
    if not mode or mode == prev_mode:
        # Pick a valid fallback that differs from previous scene and has data if required
        for offset in range(len(pool)):
            cand = pool[(i + offset) % len(pool)]
            if cand == prev_mode:
                continue
            if cand in ("bar_compare", "incident_timeline", "survival_checklist") and not items:
                continue
            mode = cand
            break
    if not mode:
        mode = "stat_counter"
    return mode


def render_thumbnail(script, subject):
    """Topic-aware pure 2D flat-vector thumbnail (ZERO stock photos)."""
    hook = (script.get("thumbnail_hook") or "").strip()
    sub = (script.get("thumbnail_sub") or "").strip()
    if subject != "generic":
        scene = {
            "scene_number": 1,
            "callout_label": hook or TITLE[:20].upper(),
            "sub_label": sub or subject.replace("_", " ").upper(),
        }
        fn = ms.make_scene_renderer("encounter_wave", scene, subject=subject)
        fn(3.7, 9.0).save("output/thumbnail.jpg", quality=93)
    else:
        scene = {
            "scene_number": 1,
            "callout_label": hook or TITLE[:22].upper(),
            "sub_label": sub or "THE FULL BREAKDOWN",
        }
        fn = ms.make_scene_renderer("stat_counter", scene, subject="generic")
        fn(2.0, 5.0).save("output/thumbnail.jpg", quality=93)


def render_scene(i, scene, subject, prev_mode, voice, rate, pitch):
    voiceover_text = scene.get("voiceover") or scene.get("narration") or ""
    voice_mp3 = f"work/{i}_vo.mp3"
    caps = speak(voiceover_text, voice, rate, pitch, voice_mp3, f"work/{i}")
    dur = probe_duration(voice_mp3) + 0.85
    frames = max(int(round(dur * FPS)), FPS)
    exact_dur = frames / FPS

    mode = resolve_visual_mode(i, scene, subject, prev_mode)
    base_mp4 = f"work/{i}_base.mp4"
    ms.render_motion_scene(mode, scene, exact_dur, base_mp4, subject=subject)

    badge_png = build_badge_png(scene, f"work/{i}_badge.png")
    ass_path = write_scene_ass(scene, caps, exact_dur, f"work/{i}.ass", include_title=False)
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
    print(f"scene {i + 1} [2d:{subject}:{mode} | sfx={scene.get('sfx_type', 'none')}] done ({exact_dur:.1f}s)", flush=True)
    return exact_dur, mode


def format_youtube_txt(script, subject, chapters, used_modes, clock):
    scene_blocks = []
    for idx, s in enumerate(script.get("scenes", [])):
        num = s.get("scene_number", idx + 1)
        ts = s.get("timestamp", "")
        mode = used_modes[idx] if idx < len(used_modes) else s.get("visual_mode", "")
        scene_blocks.append(
            "\n".join(
                [
                    f"### SCENE {num} ({ts}) — {s.get('chapter_label', '')} [{mode}]",
                    f"VOICEOVER:\n{s.get('voiceover') or s.get('narration') or ''}",
                    f"VISUAL DESCRIPTION:\n{s.get('visual_description', '')}",
                    f"ANIMATION:\n{s.get('animation_direction', '')}",
                    f"ON-SCREEN TEXT: {s.get('on_screen_text', '')}",
                    f"SOUND DESIGN:\n{s.get('sound_design', '')} [sfx: {s.get('sfx_type', 'none')}]",
                ]
            )
        )
    return (
        f"1. DOCUMENTARY TITLE\n{script.get('youtube_title', TITLE)}\n\n"
        f"2. VISUAL ENGINE\nPure 24fps 2D minimalist flat-vector motion graphics (subject={subject}, zero stock/Pixabay)\n\n"
        f"3. MAIN CONCEPT\n{script.get('main_concept', '')}\n\n"
        f"4. OPENING HOOK\n{script.get('opening_hook', '')}\n\n"
        f"YOUTUBE DESCRIPTION\n{script.get('description', '')}\n\n"
        f"CHAPTERS (Total: {int(clock // 60)}:{int(clock % 60):02d})\n" + "\n".join(chapters) + "\n\n"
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

    script = write_script(old)
    subject = detect_subject(TITLE, script.get("subject"))
    script["subject"] = subject
    with open("output/script.json", "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=2)

    voice = pick_voice(old)
    rate = f"{rng.randrange(-8, -3):+d}%"
    pitch = "-2Hz"
    print(f"Pure 2D Engine | Subject: {subject} | Voice: {voice} (rate={rate})", flush=True)

    chapters, used_modes, clock = [], [], 0.0
    prev_mode = ""
    scenes = script["scenes"]
    for i, scene in enumerate(scenes):
        ts = f"{int(clock // 60)}:{int(clock % 60):02d}"
        lbl = (scene.get("chapter_label") or f"Scene {i + 1}").strip()
        chapters.append(f"{ts} {lbl}")
        elapsed, mode = render_scene(i, scene, subject, prev_mode, voice, rate, pitch)
        used_modes.append(mode)
        prev_mode = mode
        clock += elapsed

    render_thumbnail(script, subject)

    with open("work/list.txt", "w", encoding="utf-8") as f:
        f.writelines(f"file '{i}.mp4'\n" for i in range(len(scenes)))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", "work/list.txt", "-c", "copy", "-movflags", "+faststart", "output/video.mp4"],
        check=True,
    )

    with open("output/youtube.txt", "w", encoding="utf-8") as f:
        f.write(format_youtube_txt(script, subject, chapters, used_modes, clock))

    history[key] = old + [
        {
            "voice": voice,
            "subject": subject,
            "minutes": MINUTES,
            "opening": clean_narration_for_display(scenes[0].get("voiceover") or scenes[0].get("narration") or "")[:160],
            "headings": " | ".join(str(s.get("on_screen_text", "")) for s in scenes),
        }
    ]
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=1)

    print(f"Done! Duration: {clock:.1f}s | Subject: {subject} | Scenes: {len(scenes)}", flush=True)


if __name__ == "__main__":
    main()

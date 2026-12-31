# Title to Video — Pure 2D Minimalist Motion-Graphics Documentary Studio

Enter any **topic/title** and **duration** in GitHub Actions to generate a smooth **24fps, 16:9 minimalist 2D flat-vector animated documentary** in **English** — **100% pure motion graphics** with **zero stock photos, zero Pixabay, and zero static slides**.

## Visual Engine
### 5 Articulated 2D Flat-Vector Creature Rigs (`creature_rigs.py`)
Each rig supports both **normal** and **glowing cyan/emerald X-ray** modes with articulated tail sway and volumetric lighting:
1. `sperm_whale` — stylized dark-slate sperm whale with sonar melon X-ray cutaway
2. `great_white_shark` — torpedo body, tall dorsal fin, gill slits, and electro-sensory X-ray
3. `saltwater_crocodile` — armored dorsal scutes, slit eye, interlocking teeth, and skull/jaw X-ray
4. `orca` — crisp black-and-white flank sweep, tall straight dorsal fin, eye patch, and mammal X-ray
5. `giant_squid` — flowing arms, hooked feeding tentacles, giant eye, and mantle X-ray

Topics outside those 5 rigs automatically use the pure 2D data/diagram/map/timeline/gauge/checklist templates (`generic` blueprint mode).

### 10 Minimalist 2D Motion-Graphics Templates (`motion_scenes.py`)
1. `encounter_wave` — diver recoiling with rising air bubbles + articulated predator gliding in + glowing concentric sonar/wave rings + callout pill
2. `scale_comparison` — articulated creature vs 1.8m diver with glowing dimension ruler
3. `xray_anatomy` — glowing X-ray cutaway with animated scanline sweep and 3 callouts
4. `stat_counter` — kinetic rolling number inside pulsing radar rings
5. `bar_compare` — animated horizontal comparison bars
6. `incident_timeline` — animated horizontal timeline with pulsing nodes and event cards
7. `habitat_radar` — stylized flat-vector world map with pulsing regional radar pings
8. `survival_checklist` — smooth sliding numbered survival/protocol cards
9. `depth_pressure` — vertical descent / depth gauge meter with scrolling ruler ticks
10. `ship_incident` — moonlit 1820 wooden whaling ship rocking on waves with rising twin-lobe whale fluke *(used only for whale/ship/Essex topics)*

## Audio & Captions
- Grounded **English male narration** (`edge-tts`) with deliberate `[pause]` gaps
- Subtle procedural **environmental SFX only** (no unnecessary background music)
- Zero-overlap ASS subtitles and sleek top-left chapter pill *(no timestamp)*

## Setup (once)
1. **Gemini API Key (free):** [Google AI Studio](https://aistudio.google.com) → GitHub secret `GEMINI_API_KEY`.
*(No Pixabay or Pexels key needed.)*

## Make a video
**Actions** tab → **Make video** → **Run workflow** → enter `title` and `minutes` (`1–15`).

Download the **`video`** artifact:
- `video.mp4` — 1280×720 24fps pure 2D animated documentary with non-overlapping captions & environmental SFX
- `thumbnail.jpg` — Topic-aware 16:9 pure 2D vector thumbnail
- `youtube.txt` — Full script, chapters, animation notes, sound design, and tags
- `script.json` — Raw Gemini JSON output

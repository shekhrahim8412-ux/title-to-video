# Title to Video — 2D Flat-Vector Motion Graphics Documentary Studio

Enter a **topic/title** and **duration** in GitHub Actions to generate a smooth **24fps, 16:9 minimalist 2D flat-vector animated documentary** in **English**, combining dark teal/navy volumetric underwater motion graphics, hand-crafted SVG vector rigs, glowing sonar soundwave bursts, cyan X-ray anatomy cutaways, grounded male narration with deliberate pauses, environmental SFX (no unnecessary background music), and zero-overlap ASS captions.

## Visual Engine
- **Studio 24fps 2D flat-vector templates (`motion_scenes.py`):**
  1. `encounter_sonar` — scuba diver recoiling + rising air bubbles + stylized sperm whale gliding in + glowing white/cyan sonar rings + sharp cyan energy streaks + `"230 DECIBELS"` callout line
  2. `scale_comparison` — accurately scaled whale vs 1.8m diver with cyan dimension ruler
  3. `xray_anatomy` — glowing cyan X-ray cutaway with scanline sweep & anatomy callouts
  4. `ship_incident` — moonlit 1820 wooden whaling ship rocking on animated waves with rising twin-lobe whale fluke
  5. `deep_dive` — vertical midnight-zone descent with scrolling depth meter
- **Verified real HD stock B-roll (`PIXABAY_API_KEY`):** For additional real ocean/storm/nature shots, Pixabay results pass **strict tag filtering + Gemini Vision thumbnail verification** (rejecting wrong animals like cats/birds/roosters, cartoons, or text). If none pass, the renderer cleanly falls back to the 2D flat-vector templates.

## Setup (once)
1. **Gemini API Key (free):** [Google AI Studio](https://aistudio.google.com) → GitHub secret `GEMINI_API_KEY`.
2. **Pixabay API Key (free, instant — optional for hybrid real B-roll):** [pixabay.com/api/docs](https://pixabay.com/api/docs/) → GitHub secret `PIXABAY_API_KEY`.

## Make a video
**Actions** tab → **Make video** → **Run workflow** → enter `title` and `minutes` (`1–15`).

Download the **`video`** artifact:
- `video.mp4` — 1280×720 24fps animated documentary with non-overlapping captions & environmental SFX
- `thumbnail.jpg` — Crisp 16:9 sonar encounter thumbnail
- `youtube.txt` — Full script, chapters, credits, and tags
- `script.json` — Raw Gemini JSON output

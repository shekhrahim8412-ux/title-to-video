# Title to Video — Depth-Theory Style Documentary Studio

Enter a **topic/title** and **duration** in GitHub Actions to generate a dark cinematic English ocean/science documentary inspired by `@depththeoryofficial` — combining **real HD Pexels underwater/nature video footage**, dark abyssal color grading, monochrome-horror contrast moments, sonar/depth HUD overlays, environmental sound effects (no unnecessary background music), grounded male narration, crisp ASS subtitles, and a bold monochrome + crimson hook thumbnail.

## Setup (once)
1. **Gemini API Key (free):** Get from [Google AI Studio](https://aistudio.google.com) → add GitHub secret `GEMINI_API_KEY`.
2. **Pixabay API Key (free, instant — no card):** Sign up / log in at [pixabay.com/api/docs](https://pixabay.com/api/docs/) → copy your API key shown on that page → add GitHub secret `PIXABAY_API_KEY`.
   - *(Optional: `PEXELS_API_KEY` is also supported if you already have one; Pexels currently paused new key signups.)*
   - Repo **Settings → Secrets and variables → Actions → New repository secret**.
   - *(If no stock key is set, the script falls back to high-res Wikimedia Commons CC photos.)*

## Make a video
**Actions** tab → **Make video** → **Run workflow**:
- `title`: Documentary topic / title
- `minutes`: Duration in minutes (`1–15`)

Download the **`video`** artifact when finished:
- `video.mp4` — 1280×720 dark cinematic documentary with graded real HD B-roll (2 shots per scene with crossfades), sonar/depth HUD, male narration, environmental SFX, and crisp subtitles
- `thumbnail.jpg` — High-contrast monochrome Depth-Theory-style thumbnail with bold white + crimson hook text and curved red arrow
- `youtube.txt` — Full 10-section documentary script, chapters, Pexels/Wikimedia credits, description, and tags
- `script.json` — Raw Gemini JSON output

## Notes
- Every run avoids repeating previous hooks and stock footage (`history.json`).
- Keep the Pexels/Wikimedia credits from `youtube.txt` in your YouTube description.
- Check facts before publishing: the script is AI-written.
- `edge-tts` is an unofficial free service and can stop working.
- If a Gemini model is retired, edit `MODELS` in `generate.py` (or set `GEMINI_MODEL`).

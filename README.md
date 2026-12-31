# Title to Video — Minimalist 2D Animated Documentary

Enter a **topic/title** and **duration** in GitHub Actions to generate a dark cinematic minimalist 2D flat-vector animated documentary in **English**, complete with natural male narration, environmental sound effects (no unnecessary background music), floating atmospheric particles, smooth camera pans/zooms, and synced captions.

## Setup (once)
1. Get a free API key from Google AI Studio (`aistudio.google.com`).
2. Repo **Settings → Secrets and variables → Actions → New repository secret**: `GEMINI_API_KEY`.

## Make a video
**Actions** tab → **Make video** → **Run workflow**:
- `title`: Documentary topic / title
- `minutes`: Duration in minutes (`1–15`)

When it finishes, download the `video` artifact:
- `video.mp4` — 1280×720 minimalist 2D flat-vector animated documentary with English male voiceover, subtle environmental SFX, camera motion, particles, and captions
- `thumbnail.jpg` — Dark cinematic documentary thumbnail
- `youtube.txt` — Complete documentary output (Title, Main Concept, Opening Hook, Scene-by-Scene Script, exact English voiceover, visual descriptions, animation directions, on-screen text, sound effects, final conclusion, tags)
- `script.json` — Raw Gemini JSON output

## Notes
- Gemini generates both the complete script and custom 2D flat-vector SVG visuals per scene (`rsvg-convert` renders them).
- If any scene's SVG is invalid or blank, a built-in minimalist 2D flat-vector dark-cinematic renderer takes over automatically.
- `history.json` avoids repeating hooks/headings for the same topic.
- Check facts before publishing: the script is AI-written.
- `edge-tts` is an unofficial free service and can stop working.
- If a Gemini model is retired, edit `MODELS` in `generate.py` (or set `GEMINI_MODEL`).

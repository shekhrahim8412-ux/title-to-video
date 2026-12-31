# Title to Video
Type a title, get an English video with a male voiceover and captions.

## Setup (once)
1. Create a new GitHub repository and upload these files. Keep the folder path `.github/workflows/make-video.yml`.
2. Get a free API key from Google AI Studio (aistudio.google.com).
3. Repo Settings > Secrets and variables > Actions > New repository secret: `GEMINI_API_KEY`.

## Make a video
Actions tab > Make video > Run workflow > enter the title > Run.
When it finishes, download the `video` artifact: video.mp4, thumbnail.jpg, youtube.txt.

## Notes
- Every run picks a new angle, script, voice, colours and pictures. history.json stops repeats.
- Pictures come from Wikimedia Commons; keep the credits in your description. Check each picture fits.
- Check facts before publishing: the script is AI written.
- edge-tts is an unofficial free service and can stop working.
- If a Gemini model is retired, edit MODELS in generate.py.

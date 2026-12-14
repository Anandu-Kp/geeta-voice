# Ask the Gita: voice app

Talk with **Acharya**, an AI guide who listens like a kind pandit and weaves in Bhagavad Gita verses.
Speak or type; replies are read aloud in a slow, deep voice over a soft tanpura drone.

## Two modes
- **Conversation (on claude.ai):** Claude plays Acharya through the page's built-in "ask Claude" feature,
  so there is no API key and no cost to the owner. Each turn the app searches all 701 verses in `library.json`
  and hands Claude a short list of candidates; Claude can also call two page tools, `search_verses` and
  `get_verses`. To show a verse it writes a marker such as `[[V:2.47]]`, and the app shows the real Devanagari,
  transliteration and meaning from `library.json`. A verse number Claude has not been shown in this conversation
  is dropped, so a misremembered or made-up verse never reaches the screen. The rules Acharya follows are `RULES` in `index.html`.
- **Free open model on your own site:** set up the small Cloudflare Worker in `worker/` (no API key; see
  `worker/README.md`) and put its address in `config.js`. Acharya then talks through Gemma on Workers AI.
- **Verse mode (anywhere else, or when no model is available):** Acharya answers with the best matching verse.

## Malayalam
On the first visit the app asks the visitor to choose English or Malayalam; the Language menu at the top changes
it later, and the choice is remembered. Acharya always replies in the chosen language, even when the visitor
writes in the other one (English or Manglish typed in Malayalam mode still gets a Malayalam reply). In Malayalam:
- The page text, greeting, sample questions and helpline note are in Malayalam (Tele-MANAS 14416 speaks
  Malayalam; DISHA 1056 is Kerala's helpline).
- Acharya replies in natural spoken Malayalam, and understands English and Manglish too.
- Verse cards show the Sanskrit in Malayalam script. The 44 hand-picked verses also have a Malayalam meaning
  (`tools/meanings_ml/curated.json`); for the others Acharya explains the meaning in Malayalam.
- Replies are read aloud in Malayalam: the verse number, the shloka in Malayalam script, then the meaning.
  This uses Claude's voice where it offers Malayalam, otherwise the device's own Malayalam voice.
- Speech input asks for Malayalam; where that is not available, type instead.
- Malayalam questions are matched to verses through a list of common Malayalam and Manglish words
  (`ML_HINTS` in `index.html`), so add words there if a question finds poor verses.

## Files
- `index.html`: the whole app (no build step)
- `config.js`: the address of your Cloudflare Worker, if you set one up
- `worker/`: the Cloudflare Worker for the free open model, with setup steps
- `library.json`: all 701 verses: id, speaker, Devanagari, IAST transliteration, Malayalam script and an English meaning (plus a Malayalam meaning for 44 verses)
- `verses.js`: 44 hand-picked verses used by verse mode with themes, tone and a plain "when it helps" line, plus keyword lists
- `search-worker.js`: meaning search, run in the background so animations stay smooth
- `model/`: the BGE-small search model (Xenova/bge-small-en-v1.5, 8-bit, 34 MB) from Hugging Face
- `vendor/`: transformers.js 4.3.2 and its ONNX runtime (15 MB), from npm
- `tools/make_divine_audio.py`: makes the pre-recorded "divine voice" MP3s (one time)
- `audio/`: where those MP3s and `manifest.json` go

## Run it
Any static host works (GitHub Pages, Cloudflare Pages). Locally:

    python3 -m http.server 8000     # then open http://localhost:8000

The microphone needs `https://` or `localhost`. It works in Chrome, Edge and Safari; in other browsers, type instead.

## How questions are matched
1. **Meaning search** (once the model has loaded, about 49 MB on the first visit, then cached by the browser):
   the question is compared by meaning with each verse's "when it helps" line in `WHEN`, and keyword matches add a small nudge.
   On a 25-question test set this picked a good verse first 22 times (keywords alone: 18).
2. **Keywords** (`WORDS` and `PHRASES`): used until the model is ready, or if it can't load.
3. Crisis words always show the helpline and a comforting verse.

When you add a verse, give it a `WHEN` line too, written the way people describe their problem.
The model understands English only. For Malayalam or Hindi, swap in a multilingual model such as
`Xenova/multilingual-e5-small` in `search-worker.js`.

## How the voice is chosen (best first)
1. `audio/<chapter>_<verse>.mp3` listed in `audio/manifest.json`: your pre-made divine voice
2. On claude.ai: Claude's built-in voice
3. Otherwise the browser's own voice, slowed and deepened, with the drone made live in the browser

## Make the divine voice (one time)
1. In ElevenLabs, open **Voice Design** and describe an original voice, for example:
   "elderly Indian man, deep, warm, calm and slow, compassionate, slight resonance". Copy its voice id.
   (Do not clone a real swami, guru or actor without their written permission.)
2. Run:

       export ELEVENLABS_API_KEY=...       # from your ElevenLabs account
       python3 tools/make_divine_audio.py --voice-id YOUR_VOICE_ID --only 2.47 6.5   # try two first
       python3 tools/make_divine_audio.py --voice-id YOUR_VOICE_ID                   # then all

   Tune with `--pitch 0.93` (lower = deeper), `--slow 0.92`, `--echo 0.3`, `--drone 0.08`, and `--force` to remake.
3. **Free option:** make the recordings yourself (Piper, Indic Parler-TTS, or a voice actor), save them as
   `raw/2_47.wav` and so on, and run the script without `--voice-id`. It only adds the effects.
4. **Sanskrit chanting:** put a real recording you have rights to in `chant/2_47.mp3`. The script plays it before the meaning.
   AI voices pronounce Sanskrit poorly, so a human chant is worth it.

ffmpeg must be installed. Upload the `audio/` folder along with the site.

## The verse library
`library.json` is built by `python3 tools/build_library.py` (needs `pip install indic_transliteration`) from:
- `source/verse.json`: the Sanskrit text from github.com/gita/gita, released under the Unlicense (public domain).
  Only the Devanagari is used; the script fixes a few typing glitches and makes the IAST transliteration itself.
- `tools/meanings/chNN.json`: plain-English meanings written for this project (not copied from any
  translation, since many modern translations are copyrighted). Edit these to improve a meaning, then rebuild.

To make a verse available to verse mode as well, add it to `VERSES` in `verses.js` (`id`, `sa`, `en`, `themes`,
`tone`) with a "when it helps" line in `WHEN`, and add new everyday words to `WORDS`.

## Safety
If someone mentions ending their life, the app shows Indian helpline numbers (Tele-MANAS 14416, KIRAN 1800-599-0019)
along with a comforting verse.

# Voice

A local text-to-speech studio. Paste a Script, pick a Voice, get a Take (MP3 or WAV) and its exact Duration. A live Estimated Duration updates as you type and gets more accurate with every Take.

Vocabulary lives in [CONTEXT.md](CONTEXT.md); decisions in [docs/adr](docs/adr).

## Status

1. **App with a placeholder Engine** ✅ The placeholder "speaks" in tones so timing, chunking and the page can be tested without a GPU.
2. **Donor Audition** ✅ Picked LibriTTS-R speaker 3000; see `donors/libritts-r-3000/`
3. **Bake-off** (F5-TTS, Chatterbox, Qwen3-TTS, optional Breeze TTS 2) on the RTX 3080; see [tools/bakeoff/README.md](tools/bakeoff/README.md)
4. Plug in the winning Voice
5. Fine-tune if needed

## Run it (Windows + WSL2)

GPU support only works in WSL2. In PowerShell, check the `VERSION` column:

```
wsl -l -v
```

If it says `1`, convert the distro with `wsl --set-version <DistroName> 2`. Don't install an NVIDIA driver inside WSL; the Windows driver is enough.

Inside WSL (Ubuntu), clone into your Linux home (not `/mnt/c`, which is slow):

```bash
sudo apt install -y ffmpeg git
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/siowyisheng/voice.git ~/voice
cd ~/voice
uv run uvicorn voice.app:app --port 8000
```

Then open <http://localhost:8000> in your Windows browser.

## Writing Scripts

- Text is split into Chunks of whole sentences (about 300 characters) and joined with a short gap.
- Inline cues like `[laughs]` or `[sighs]` steer delivery. Cues the Voice's Engine can't perform are dropped.
- `...` is a pause.

## Adding a Voice

Create `voices/<id>/voice.json`:

```json
{
  "name": "Display name",
  "engine": "f5",
  "engine_settings": { "reference_audio": "reference.wav" },
  "traits": ["mid-low male", "fast conversational", "dry/wry", "expressive emphasis"],
  "default_seconds_per_word": 0.38
}
```

Files the Engine needs (reference audio, fine-tuned weights) go in the same folder.

## Adding an Engine

Engines so far: `placeholder`, `f5`, `chatterbox`, `qwen3` (each installed with `uv sync --extra <name>`; one at a time, since their dependencies clash) and `breeze` (talks to a separately run Breeze server).

To add one, implement the `Engine` protocol in `voice/engines/` (a `name`, the `cues` it supports, and `synthesize(text, settings) -> (samples, sample_rate)` for one Chunk), then register it in `get_engine`. Chunking, cues, joining, timing and storage are handled outside the Engine.

## Development

```bash
uv run pytest
```

Takes are stored in `data/takes/` (git-ignored).

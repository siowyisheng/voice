# Bake-off

The same Donor (`donors/libritts-r-3000`) reads the same Bake-off Script (`script.txt`) on each Engine. You rank the results blind.

| Voice | Engine | Setting | Weights license |
| --- | --- | --- | --- |
| `bakeoff-f5` | F5-TTS v1 | defaults | CC BY-NC 4.0 |
| `bakeoff-chatterbox` | Chatterbox | exaggeration 0.5, cfg 0.5 (neutral) | MIT |
| `bakeoff-chatterbox-lively` | Chatterbox | exaggeration 0.8, cfg 0.3 (animated, faster) | MIT |
| `bakeoff-qwen3` | Qwen3-TTS 1.7B Base | defaults | Apache-2.0 |
| `bakeoff-breeze` | Breeze TTS 2 | cloned, plus a delivery instruction ("Voice Direction") | research and non-commercial |

All of them use seed 42, so reruns are repeatable.

## Run it (WSL2 on the RTX 3080)

From `~/voice`, after the setup in the main README:

```bash
git pull
bash tools/bakeoff/run_all.sh
explorer.exe bakeoff-out\\index.html
```

The first run downloads about 10 GB of model weights and builds three Python environments (`.venv-f5`, `.venv-chatterbox`, `.venv-qwen3`), so expect 20–40 minutes. After that, each sample takes well under a minute on the GPU.

Rank every sample on the page, press **Reveal Engines**, and paste the result back to Claude.

## Optional: Breeze TTS 2

Breeze is the newest (Aug 2026) and tops the open-weight leaderboard. It can take a delivery instruction, which suits our Voice Traits. However:
- it needs about 7.7 GiB of VRAM, which is tight on a 10 GB 3080, so close other GPU apps first;
- it isn't packaged on PyPI, so it runs from its own GitHub repo as a separate server.

To include it, in a **second WSL terminal**:

```bash
git clone https://github.com/breezeblue-ai/breeze-tts.git ~/breeze-tts
cd ~/breeze-tts
uv venv --python 3.11 && source .venv/bin/activate
uv pip install -r requirements.txt
uvx --from huggingface_hub hf download BreezeBlue/Breeze-TTS-2 --local-dir ~/breeze-tts-2
python -m breeze_infer.api ~/breeze-tts-2 --host 127.0.0.1 --port 7860
```

Leave that running, then run `run_all.sh` in the first terminal; it picks Breeze up automatically. If the install fights you, skip Breeze. The other four are enough for a fair bake-off.

## Try them in the app too

The bake-off Voices also appear in the app. Start it with the Engine you want installed, for example:

```bash
UV_PROJECT_ENVIRONMENT=.venv-qwen3 uv run --extra qwen3 uvicorn voice.app:app --port 8000
```

Voices whose Engine isn't installed in that environment show as "(not installed)".

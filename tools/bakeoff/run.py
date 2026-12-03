"""Speak the Bake-off Script with each given Voice and save the results.

    uv run python tools/bakeoff/run.py bakeoff-f5 [more voice ids...] [--script FILE] [--out DIR]

Uses the app's own pipeline (Chunks, cue filtering, joining), so what you hear
here is what the app would produce. Writes OUT/<voice>.wav plus OUT/<voice>.json
with timing.
"""

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from voice.engines import get_engine  # noqa: E402
from voice.script import count_words, split_chunks  # noqa: E402
from voice.studio import render  # noqa: E402
from voice.takes import measure_duration, write_wav  # noqa: E402
from voice.voices import load_voices  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("voices", nargs="+")
    ap.add_argument("--script", type=Path, default=REPO / "tools/bakeoff/script.txt")
    ap.add_argument("--out", type=Path, default=REPO / "bakeoff-out")
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True)
    script = args.script.read_text().strip()
    voices = load_voices()
    failed = False
    for vid in args.voices:
        voice = voices[vid]
        print(f"[{vid}] loading {voice.engine}…", flush=True)
        try:
            t0 = time.time()
            engine = get_engine(voice.engine)
            load_s = time.time() - t0
            t1 = time.time()
            total = len(split_chunks(script))
            audio, sr = render(script, voice, engine,
                               on_chunk=lambda d, t: print(f"[{vid}] chunk {d}/{t}", flush=True) if d else None)
            gen_s = time.time() - t1
        except Exception as e:
            failed = True
            print(f"[{vid}] FAILED: {type(e).__name__}: {e}", flush=True)
            continue
        wav = args.out / f"{vid}.wav"
        write_wav(wav, audio, sr)
        dur = measure_duration(wav)
        info = {"voice": vid, "name": voice.name, "engine": voice.engine, "duration": round(dur, 2),
                "words": count_words(script), "chunks": total, "load_seconds": round(load_s, 1),
                "generate_seconds": round(gen_s, 1), "realtime_factor": round(gen_s / dur, 2) if dur else None}
        (args.out / f"{vid}.json").write_text(json.dumps(info, indent=2))
        print(f"[{vid}] done: {dur:.1f}s of audio in {gen_s:.1f}s", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

"""Build the blind Bake-off listening page from tools/bakeoff/run.py output.

    uv run python tools/bakeoff/page.py [--out bakeoff-out]

Writes OUT/index.html: one self-contained file (audio embedded) with the
samples shuffled under neutral letters. Rank them, then reveal which Engine
was which. Open it from WSL with:  explorer.exe bakeoff-out\\index.html
"""

import argparse
import base64
import json
import random
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def mp3_b64(wav: Path) -> str:
    mp3 = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(wav), "-codec:a", "libmp3lame", "-q:a", "3", "-f", "mp3", "-"],
        check=True, capture_output=True,
    ).stdout
    return base64.b64encode(mp3).decode()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=REPO / "bakeoff-out")
    args = ap.parse_args()
    infos = [json.loads(p.read_text()) for p in sorted(args.out.glob("*.json"))]
    infos = [i for i in infos if (args.out / f"{i['voice']}.wav").exists()]
    if not infos:
        sys.exit(f"No samples in {args.out}; run tools/bakeoff/run.py first.")
    random.shuffle(infos)
    samples = []
    for letter, info in zip("ABCDEFGHIJKLMNOP", infos):
        samples.append({**info, "letter": letter, "audio": mp3_b64(args.out / f"{info['voice']}.wav")})
    script = (REPO / "tools/bakeoff/script.txt").read_text().strip()
    html = (Path(__file__).parent / "page.html").read_text()
    html = html.replace("__DATA__", json.dumps(samples).replace("</", "<\\/")).replace("__SCRIPT__", script)
    (args.out / "index.html").write_text(html)
    print(args.out / "index.html")


if __name__ == "__main__":
    main()

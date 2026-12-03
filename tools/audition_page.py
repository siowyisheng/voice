"""Build the Donor Audition listening page from tools/audition.py output.

    uv run python tools/audition_page.py AUDITION_DIR

Writes AUDITION_DIR/page/index.html plus one MP3 per candidate next to it.
"""

import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

PEAKS = 120
TOP = 6  # candidates after this many are wildcards (see audition.py --wildcard)


def peaks(mp3: Path) -> list[float]:
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
        check=True, capture_output=True,
    ).stdout
    a = np.abs(np.frombuffer(raw, np.float32))
    bins = np.array_split(a, PEAKS)
    p = np.array([b.max() if len(b) else 0 for b in bins])
    return [round(float(x), 3) for x in p / max(p.max(), 1e-6)]


def duration(mp3: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
        check=True, capture_output=True, text=True,
    ).stdout
    return float(out)


def main() -> None:
    root = Path(sys.argv[1])
    shortlist = json.loads((root / "shortlist.json").read_text())
    pool = len(json.loads((root / "all.json").read_text()))
    page = root / "page"
    page.mkdir(exist_ok=True)
    cands = []
    for rank, c in enumerate(shortlist, 1):
        src = root / f"{rank}-{c['source']}-{c['speaker']}.mp3".replace(" ", "")
        name = f"candidate-{rank}.mp3"
        shutil.copy(src, page / name)
        cands.append({
            "id": f"c{rank}",
            "letter": "ABCDEFGHIJ"[rank - 1],
            "file": name,
            "source": c["source"],
            "speaker": c["speaker"],
            "license": c["license"],
            "pitch": round(c["pitch_hz"]),
            "move": round(c["pitch_range_st"], 1),
            "pace": round(c["words_per_sec"], 2),
            "score": c["score"],
            "text": " / ".join(cl["text"] for cl in c["clips"]),
            "peaks": peaks(src),
            "secs": round(duration(src), 1),
            "wildcard": rank > TOP,
        })
    template = (Path(__file__).parent / "audition_page.html").read_text()
    data = json.dumps(cands).replace("</", "<\\/")
    out = template.replace("__DATA__", data).replace("__POOL__", str(pool))
    (page / "index.html").write_text(out)
    print(page / "index.html")


if __name__ == "__main__":
    main()

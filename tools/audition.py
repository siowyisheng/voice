"""Shortlist Donor candidates from openly licensed speech datasets.

For each candidate speaker this downloads a few clips through the Hugging Face
dataset viewer API, measures pitch, pitch movement and speaking rate, scores
them against the Voice Traits (mid-low, animated, fast), and writes a
~10 second sample for the top candidates.

    uv run python tools/audition.py OUT_DIR [--libritts-speakers speakers.tsv]

speakers.tsv comes from LibriTTS-R's doc.tar.gz (openslr.org/141) and
supplies speaker genders.
"""

import argparse
import concurrent.futures as cf
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

API = "https://datasets-server.huggingface.co"
SR = 16_000
CLIPS_PER_SPEAKER = 6


@dataclass
class Source:
    dataset: str
    config: str
    split: str
    speaker_col: str
    text_col: str
    license: str
    label: str
    extra_where: str = ""


EXPRESSO = Source("ylacombe/expresso", "read", "train", "speaker_id", "text", "CC BY-NC 4.0", "Expresso",
                  "(\"style\"='default' OR \"style\"='happy' OR \"style\"='confused')")
HIFI = Source("MikhailT/hifi-tts", "clean", "train", "speaker", "text_normalized", "CC BY 4.0", "Hi-Fi TTS")
LIBRI = {
    split: Source("mythicinfinity/libritts_r", "clean", split, "speaker_id", "text_normalized", "CC BY 4.0", "LibriTTS-R")
    for split in ("train.clean.100", "dev.clean", "test.clean")
}


@dataclass
class Candidate:
    source: str
    speaker: str
    license: str
    clips: list[dict] = field(default_factory=list)  # {text, path}
    pitch_hz: float = 0.0
    pitch_range_st: float = 0.0  # spread of pitch in semitones: higher = more animated
    words_per_sec: float = 0.0
    score: float = 0.0


def get_json(url: str, tries: int = 5) -> dict:
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.load(r)
            if "error" in data:
                raise RuntimeError(data["error"])
            return data
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 + 3 * i)
    raise AssertionError


def fetch_rows(src: Source, speaker: str, n: int) -> list[dict]:
    where = f"\"{src.speaker_col}\"='{speaker}'"
    if src.extra_where:
        where += f" AND {src.extra_where}"
    q = urllib.parse.urlencode(
        {"dataset": src.dataset, "config": src.config, "split": src.split, "where": where, "length": 40}
    )
    rows = [r["row"] for r in get_json(f"{API}/filter?{q}")["rows"]]
    # Prefer clips of 3–9 s with enough words to judge pace; spread across the set.
    rows = [r for r in rows if 6 <= len(str(r[src.text_col]).split()) <= 30] or rows
    step = max(1, len(rows) // n)
    return rows[::step][:n]


def decode(url: str) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", url, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        check=True, capture_output=True, timeout=120,
    ).stdout
    return np.frombuffer(raw, np.float32)


def trim(audio: np.ndarray) -> np.ndarray:
    frame = int(0.02 * SR)
    energy = np.array([np.sqrt(np.mean(audio[i:i + frame] ** 2)) for i in range(0, len(audio) - frame, frame)])
    if not len(energy):
        return audio
    voiced = np.where(energy > energy.max() * 0.05)[0]
    return audio[voiced[0] * frame:(voiced[-1] + 1) * frame] if len(voiced) else audio


def pitch_track(audio: np.ndarray) -> np.ndarray:
    """Per-frame F0 (Hz) of voiced frames, by normalised autocorrelation over 60–300 Hz."""
    frame, hop = int(0.04 * SR), int(0.01 * SR)
    lo, hi = SR // 300, SR // 60
    rms_floor = np.sqrt(np.mean(audio ** 2)) * 0.5
    f0 = []
    for start in range(0, len(audio) - frame, hop):
        x = audio[start:start + frame]
        if np.sqrt(np.mean(x ** 2)) < rms_floor:
            continue
        x = x - x.mean()
        ac = np.correlate(x, x, "full")[frame - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.6:
            f0.append(SR / lag)
    return np.array(f0)


def measure(c: Candidate, audios: list[np.ndarray], texts: list[str]) -> None:
    f0 = np.concatenate([pitch_track(a) for a in audios])
    f0 = f0[(f0 > np.percentile(f0, 5)) & (f0 < np.percentile(f0, 95))] if len(f0) > 20 else f0
    c.pitch_hz = float(np.median(f0)) if len(f0) else 0.0
    c.pitch_range_st = float(np.std(12 * np.log2(f0 / c.pitch_hz))) if len(f0) else 0.0
    words = sum(len(re.findall(r"[A-Za-z']+", t)) for t in texts)
    seconds = sum(len(trim(a)) / SR for a in audios)
    c.words_per_sec = words / seconds if seconds else 0.0
    # Voice Traits: mid-low (target ~110 Hz), animated (more pitch movement), fast (target 3+ words/sec).
    pitch_fit = max(0.0, 1 - abs(c.pitch_hz - 110) / 50)
    animation = min(c.pitch_range_st / 3.0, 1.0)
    pace = min(c.words_per_sec / 3.2, 1.0)
    c.score = round(0.35 * pitch_fit + 0.3 * animation + 0.35 * pace, 3)


def audition(src: Source, speaker: str, workdir: Path) -> Candidate | None:
    c = Candidate(src.label, speaker, src.license)
    try:
        cache = workdir / f"{src.label}-{speaker}.json"
        if cache.exists():
            cached = json.loads(cache.read_text())
            audios = [np.fromfile(cl["path"], np.float32) for cl in cached]
            c.clips = cached
            measure(c, audios, [cl["text"] for cl in cached])
            return c
        rows = fetch_rows(src, speaker, CLIPS_PER_SPEAKER)
        audios, texts = [], []
        for i, row in enumerate(rows):
            audio = decode(row["audio"][0]["src"])
            path = workdir / f"{src.label}-{speaker}-{i}.f32"
            audio.tofile(path)
            audios.append(audio)
            texts.append(str(row[src.text_col]))
            c.clips.append({"text": texts[-1], "path": str(path)})
        if not audios:
            return None
        cache.write_text(json.dumps(c.clips))
        measure(c, audios, texts)
        return c
    except Exception as e:
        print(f"skip {src.label} {speaker}: {e}", file=sys.stderr)
        return None


def build_sample(c: Candidate, out: Path, target_seconds: float = 11.0) -> list[str]:
    """Join trimmed clips with short gaps until ~target_seconds; write MP3. Returns the texts used."""
    parts, texts, total = [], [], 0.0
    for clip in c.clips:
        a = trim(np.fromfile(clip["path"], np.float32))
        if parts:
            parts.append(np.zeros(int(0.35 * SR), np.float32))
        parts.append(a)
        texts.append(clip["text"])
        total += len(a) / SR
        if total >= target_seconds:
            break
    audio = np.concatenate(parts)
    audio = audio / max(1e-6, np.abs(audio).max()) * 0.9
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
         "-codec:a", "libmp3lame", "-q:a", "4", str(out)],
        input=audio.tobytes(), check=True,
    )
    return texts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--libritts-speakers", type=Path)
    ap.add_argument("--top", type=int, default=6)
    ap.add_argument("--wildcard", action="append", default=[],
                    help="SOURCE:SPEAKER to add after the top N even if it scores lower, e.g. 'Hi-Fi TTS:6097'")
    args = ap.parse_args()
    work = args.out / "clips"
    work.mkdir(parents=True, exist_ok=True)

    jobs: list[tuple[Source, str]] = [(EXPRESSO, s) for s in ("ex01", "ex02", "ex03", "ex04")]
    jobs += [(HIFI, s) for s in ("6097", "6670", "6671", "9017")]  # the male Hi-Fi TTS readers
    if args.libritts_speakers:
        split_of = {"train-clean-100": "train.clean.100", "dev-clean": "dev.clean", "test-clean": "test.clean"}
        for line in args.libritts_speakers.read_text().splitlines()[1:]:
            reader, gender, subset, *_ = line.split("\t")
            if gender == "M" and subset in split_of:
                jobs.append((LIBRI[split_of[subset]], reader))

    print(f"auditioning {len(jobs)} speakers", file=sys.stderr)
    results: list[Candidate] = []
    with cf.ThreadPoolExecutor(16) as pool:
        futures = [pool.submit(audition, src, spk, work) for src, spk in jobs]
        for n, f in enumerate(cf.as_completed(futures), 1):
            c = f.result()
            if c:
                results.append(c)
            if n % 20 == 0:
                print(f"  {n}/{len(jobs)}", file=sys.stderr)

    # Expresso and Hi-Fi TTS include female speakers too; keep male-range voices only.
    # Too little audio makes the measurements meaningless.
    reliable = [c for c in results if len(c.clips) >= 4 and sum(len(cl["text"].split()) for cl in c.clips) >= 40]
    male = [c for c in reliable if 0 < c.pitch_hz < 165]
    male.sort(key=lambda c: c.score, reverse=True)
    shortlist = male[: args.top]
    for wc in args.wildcard:
        source, speaker = wc.rsplit(":", 1)
        shortlist += [c for c in male if c.source == source and c.speaker == speaker and c not in shortlist]
    for rank, c in enumerate(shortlist, 1):
        c.clips = [{"text": t} for t in build_sample(c, args.out / f"{rank}-{c.source}-{c.speaker}.mp3".replace(" ", ""))]
    (args.out / "all.json").write_text(json.dumps([asdict(c) | {"clips": len(c.clips)} for c in male], indent=2))
    (args.out / "shortlist.json").write_text(json.dumps([asdict(c) for c in shortlist], indent=2))
    for c in shortlist:
        print(f"{c.score:.3f}  {c.source:10} {c.speaker:6}  {c.pitch_hz:5.0f} Hz  ±{c.pitch_range_st:.1f} st  {c.words_per_sec:.2f} w/s")


if __name__ == "__main__":
    main()

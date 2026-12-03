"""Takes are stored as data/takes/<id>/ with take.wav and take.json."""

import json
import subprocess
import time
import uuid
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "takes"


@dataclass
class Take:
    id: str
    voice: str
    engine: str
    script: str
    words: int
    duration: float  # seconds, measured from the audio file
    created: float


def write_wav(path: Path, audio: np.ndarray, sr: int) -> None:
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def measure_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


class TakeStore:
    def __init__(self, root: Path = DATA_DIR):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, *, voice: str, engine: str, script: str, words: int, audio: np.ndarray, sr: int) -> Take:
        take_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        folder = self.root / take_id
        folder.mkdir()
        wav = folder / "take.wav"
        write_wav(wav, audio, sr)
        take = Take(take_id, voice, engine, script, words, round(measure_duration(wav), 3), time.time())
        (folder / "take.json").write_text(json.dumps(asdict(take), indent=2))
        return take

    def get(self, take_id: str) -> Take | None:
        meta = self.root / take_id / "take.json"
        if "/" in take_id or ".." in take_id or not meta.exists():
            return None
        return Take(**json.loads(meta.read_text()))

    def recent(self, limit: int | None = None) -> list[Take]:
        takes = [Take(**json.loads(p.read_text())) for p in self.root.glob("*/take.json")]
        takes.sort(key=lambda t: t.created, reverse=True)
        return takes[:limit] if limit else takes

    def audio_path(self, take_id: str, fmt: str) -> Path:
        folder = self.root / take_id
        wav = folder / "take.wav"
        if fmt == "wav":
            return wav
        mp3 = folder / "take.mp3"
        if not mp3.exists():
            subprocess.run(
                ["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-codec:a", "libmp3lame", "-q:a", "2", str(mp3)],
                check=True,
            )
        return mp3

    def delete(self, take_id: str) -> bool:
        folder = self.root / take_id
        if self.get(take_id) is None:
            return False
        for f in folder.iterdir():
            f.unlink()
        folder.rmdir()
        return True

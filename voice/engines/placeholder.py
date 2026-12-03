"""A stand-in Engine that "speaks" in tones, one burst per word.

It needs no GPU or model download, but its timing behaves like speech
(longer words, pauses at punctuation), so Durations and estimates can be
tested for real before the bake-off picks a real Engine.
"""

import re
import zlib

import numpy as np

from ..script import CUE

TOKEN = re.compile(r"\[[^\]]+\]|\.\.\.|…|[A-Za-z0-9'’]+|[,;:]|[.!?]")
PAUSES = {",": 0.15, ";": 0.2, ":": 0.2, ".": 0.35, "!": 0.35, "?": 0.35, "...": 0.5, "…": 0.5}


class PlaceholderEngine:
    name = "placeholder"
    cues = frozenset({"laughs"})
    sample_rate = 24_000

    def synthesize(self, text: str, settings: dict) -> tuple[np.ndarray, int]:
        sr = self.sample_rate
        base = float(settings.get("pitch_hz", 140))
        pace = float(settings.get("pace", 1.0))
        parts: list[np.ndarray] = []
        for tok in TOKEN.findall(text):
            if tok in PAUSES:
                parts.append(np.zeros(int(PAUSES[tok] / pace * sr), np.float32))
            elif CUE.fullmatch(tok):
                parts.append(self._laugh(base, sr))
            else:
                parts.append(self._word(tok, base, pace, sr))
                parts.append(np.zeros(int(0.03 / pace * sr), np.float32))
        return (np.concatenate(parts) if parts else np.zeros(0, np.float32)), sr

    @staticmethod
    def _tone(freq: float, seconds: float, sr: int) -> np.ndarray:
        t = np.arange(int(seconds * sr)) / sr
        env = np.minimum(1, np.minimum(t, seconds - t) / 0.02)  # 20 ms fade in/out
        return (0.3 * env * np.sin(2 * np.pi * freq * t)).astype(np.float32)

    def _word(self, word: str, base: float, pace: float, sr: int) -> np.ndarray:
        seconds = (0.12 + 0.045 * len(word)) / pace
        wobble = (zlib.crc32(word.lower().encode()) % 9 - 4) / 20  # ±20% pitch per word
        return self._tone(base * (1 + wobble), seconds, sr)

    def _laugh(self, base: float, sr: int) -> np.ndarray:
        return np.concatenate([self._tone(base * 1.6, 0.09, sr) for _ in range(4)])

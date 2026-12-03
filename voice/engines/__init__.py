"""Engines: interchangeable speech-synthesis models.

An Engine speaks one Chunk at a time. Everything else (chunking, cue
filtering, joining, timing) happens outside it, so adding a real model
means writing one small class.
"""

from typing import Protocol

import numpy as np


class Engine(Protocol):
    name: str
    # Inline cues this Engine can perform, e.g. {"laughs", "sighs"}.
    # Unsupported cues are removed from the text before synthesize() sees it.
    cues: frozenset[str]

    def synthesize(self, text: str, settings: dict) -> tuple[np.ndarray, int]:
        """Speak one Chunk. Return mono float32 samples in [-1, 1] and the sample rate."""
        ...


_ENGINES: dict[str, Engine] = {}


def get_engine(name: str) -> Engine:
    """Engines load lazily and stay loaded: real models take seconds and GBs of VRAM to load."""
    if name not in _ENGINES:
        if name == "placeholder":
            from .placeholder import PlaceholderEngine

            _ENGINES[name] = PlaceholderEngine()
        else:
            raise KeyError(f"Unknown engine: {name}")
    return _ENGINES[name]

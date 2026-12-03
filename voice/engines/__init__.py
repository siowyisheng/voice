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

# The package each Engine needs, and the extra that installs it.
REQUIREMENTS = {"f5": "f5_tts", "chatterbox": "chatterbox", "qwen3": "qwen_tts"}


def engine_available(name: str) -> bool:
    import importlib.util

    module = REQUIREMENTS.get(name)
    return module is None or importlib.util.find_spec(module) is not None


def get_engine(name: str) -> Engine:
    """Engines load lazily and stay loaded: real models take seconds and GBs of VRAM to load."""
    if name not in _ENGINES:
        _ENGINES[name] = _load(name)
    return _ENGINES[name]


def _load(name: str) -> Engine:
    # Imports stay inside: each real Engine's packages are an optional extra
    # (uv sync --extra <name>), and only one is installed at a time.
    if name == "placeholder":
        from .placeholder import PlaceholderEngine

        return PlaceholderEngine()
    if name == "f5":
        from .f5 import F5Engine

        return F5Engine()
    if name == "chatterbox":
        from .chatterbox import ChatterboxEngine

        return ChatterboxEngine()
    if name == "qwen3":
        from .qwen3 import Qwen3Engine

        return Qwen3Engine()
    if name == "breeze":
        from .breeze import BreezeEngine

        return BreezeEngine()
    raise KeyError(f"Unknown engine: {name}")

"""Voices live as folders under voices/<id>/ with a voice.json.

voice.json:
  name                     display name
  engine                   which Engine speaks this Voice
  engine_settings          passed to the Engine (e.g. reference audio path)
  traits                   the Voice Traits this Voice was built against
  default_seconds_per_word starting point for Estimated Duration
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

VOICES_DIR = Path(__file__).resolve().parent.parent / "voices"


@dataclass(frozen=True)
class Voice:
    id: str
    name: str
    engine: str
    engine_settings: dict = field(default_factory=dict)
    traits: list[str] = field(default_factory=list)
    default_seconds_per_word: float = 0.38  # ~160 wpm, typical commentary pace


def load_voices(root: Path = VOICES_DIR) -> dict[str, Voice]:
    voices = {}
    for path in sorted(root.glob("*/voice.json")):
        data = json.loads(path.read_text())
        settings = dict(data.get("engine_settings", {}))
        settings["voice_dir"] = str(path.parent)
        voices[path.parent.name] = Voice(
            id=path.parent.name,
            name=data["name"],
            engine=data["engine"],
            engine_settings=settings,
            traits=data.get("traits", []),
            default_seconds_per_word=data.get("default_seconds_per_word", 0.38),
        )
    return voices

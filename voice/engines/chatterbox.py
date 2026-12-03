"""Chatterbox (Resemble AI): zero-shot cloning with an expressiveness knob.

Install with `uv sync --extra chatterbox`. MIT licensed.

engine_settings:
  reference_audio   path relative to the repo root (no transcript needed)
  exaggeration      0.25–2.0; 0.5 is neutral, higher is more animated
  cfg_weight        0–1; lower gives a faster, looser delivery (try 0.3 with high exaggeration)
  temperature       sampling temperature (default 0.8)
  seed              fix for repeatable Takes
"""

import numpy as np

from .common import REPO, device


class ChatterboxEngine:
    name = "chatterbox"
    cues = frozenset()

    def __init__(self):
        from chatterbox.tts import ChatterboxTTS

        self.model = ChatterboxTTS.from_pretrained(device=device())

    def synthesize(self, text: str, settings: dict) -> tuple[np.ndarray, int]:
        import torch

        if settings.get("seed") is not None:
            torch.manual_seed(int(settings["seed"]))
        wav = self.model.generate(
            text,
            audio_prompt_path=str(REPO / settings["reference_audio"]),
            exaggeration=float(settings.get("exaggeration", 0.5)),
            cfg_weight=float(settings.get("cfg_weight", 0.5)),
            temperature=float(settings.get("temperature", 0.8)),
        )
        return wav.squeeze(0).detach().cpu().numpy().astype(np.float32), self.model.sr

"""F5-TTS: zero-shot cloning from a reference clip and its transcript.

Install with `uv sync --extra f5`. Weights are CC BY-NC 4.0.

engine_settings:
  reference_audio, reference_text   paths relative to the repo root
  speed        1.0 = the reference's pace
  nfe_step     sampling steps (default 32; more = slower, sometimes cleaner)
  seed         fix for repeatable Takes
"""

import numpy as np

from .common import device, reference


class F5Engine:
    name = "f5"
    cues = frozenset()

    def __init__(self):
        from f5_tts.api import F5TTS

        self.model = F5TTS(model="F5TTS_v1_Base", device=device())

    def synthesize(self, text: str, settings: dict) -> tuple[np.ndarray, int]:
        ref_audio, ref_text = reference(settings)
        wav, sr, _ = self.model.infer(
            ref_file=ref_audio,
            ref_text=ref_text,
            gen_text=text,
            speed=float(settings.get("speed", 1.0)),
            nfe_step=int(settings.get("nfe_step", 32)),
            seed=settings.get("seed"),
            show_info=lambda *a, **k: None,
            progress=None,
        )
        return np.asarray(wav, np.float32), sr

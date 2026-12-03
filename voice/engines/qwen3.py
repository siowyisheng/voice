"""Qwen3-TTS 1.7B Base: zero-shot cloning from a reference clip and its transcript.

Install with `uv sync --extra qwen3`. Apache-2.0.
Optional speed-up on CUDA: `uv pip install flash-attn --no-build-isolation`.

engine_settings:
  reference_audio, reference_text   paths relative to the repo root
  model        default "Qwen/Qwen3-TTS-12Hz-1.7B-Base" (the 0.6B Base also works)
  temperature, top_p                 passed through to generation
  seed         fix for repeatable Takes
"""

import numpy as np

from .common import device, reference


class Qwen3Engine:
    name = "qwen3"
    cues = frozenset()

    def __init__(self):
        self.models: dict[str, object] = {}
        self.prompts: dict[tuple, object] = {}

    def _model(self, name: str):
        if name not in self.models:
            import torch
            from qwen_tts import Qwen3TTSModel

            dev = device()
            kwargs = {"device_map": "cuda:0" if dev == "cuda" else dev}
            if dev == "cuda":
                kwargs["dtype"] = torch.bfloat16
                try:
                    import flash_attn  # noqa: F401

                    kwargs["attn_implementation"] = "flash_attention_2"
                except ImportError:
                    pass
            self.models[name] = Qwen3TTSModel.from_pretrained(name, **kwargs)
        return self.models[name]

    def synthesize(self, text: str, settings: dict) -> tuple[np.ndarray, int]:
        name = settings.get("model", "Qwen/Qwen3-TTS-12Hz-1.7B-Base")
        model = self._model(name)
        ref_audio, ref_text = reference(settings)
        key = (name, ref_audio, ref_text)
        if key not in self.prompts:  # reuse the reference features across Chunks
            self.prompts[key] = model.create_voice_clone_prompt(ref_audio=ref_audio, ref_text=ref_text)
        gen = {k: settings[k] for k in ("temperature", "top_p") if k in settings}
        if settings.get("seed") is not None:
            import torch

            torch.manual_seed(int(settings["seed"]))
        wavs, sr = model.generate_voice_clone(
            text=text, language="English", voice_clone_prompt=self.prompts[key], **gen
        )
        return np.asarray(wavs[0], np.float32), sr

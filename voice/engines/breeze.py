"""Breeze TTS 2 via its own streaming API server: cloning plus Voice Direction.

Breeze runs as a separate server (its dependencies don't mix with ours), so
this Engine needs nothing installed. Start the server first; see
tools/bakeoff/README.md. Weights are research and non-commercial only.

engine_settings:
  reference_audio, reference_text   paths relative to the repo root
  instruction  how to deliver, e.g. "Fast, dry, wry commentary..."
  cfg_scale    instruction strength (default 4)
  seed         fix for repeatable Takes
  url          default http://127.0.0.1:7860
"""

import json
import os
import urllib.request
import uuid

import numpy as np

from .common import reference

SAMPLE_RATE = 24_000  # the API streams mono 24 kHz s16le PCM


class BreezeEngine:
    name = "breeze"
    # Our cue -> Breeze's vocal event.
    EVENTS = {"laughs": "(laugh)", "laugh": "(laugh)", "sighs": "(sigh)", "sigh": "(sigh)",
              "coughs": "(cough)", "clears throat": "(clears throat)"}
    cues = frozenset(EVENTS)

    def synthesize(self, text: str, settings: dict) -> tuple[np.ndarray, int]:
        for cue, event in self.EVENTS.items():
            text = text.replace(f"[{cue}]", event)
        ref_audio, ref_text = reference(settings)
        fields = {
            "text": text,
            "ref_text": ref_text,
            "cfg_scale": str(settings.get("cfg_scale", 4)),
        }
        if settings.get("instruction"):
            fields["instruction"] = settings["instruction"]
        if settings.get("seed") is not None:
            fields["seed"] = str(settings["seed"])
        body, ctype = _multipart(fields, {"ref_audio": ref_audio})
        url = settings.get("url", os.environ.get("BREEZE_URL", "http://127.0.0.1:7860")) + "/v1/audio/speech"
        req = urllib.request.Request(url, data=body, headers={"Content-Type": ctype}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                pcm = r.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Breeze server error {e.code}: {e.read()[:300]!r}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"Breeze server not reachable at {url}; is it running? ({e.reason})") from e
        return np.frombuffer(pcm[: len(pcm) // 2 * 2], "<i2").astype(np.float32) / 32768, SAMPLE_RATE


def _multipart(fields: dict[str, str], files: dict[str, str]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    out = bytearray()
    for k, v in fields.items():
        out += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, path in files.items():
        with open(path, "rb") as f:
            data = f.read()
        out += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{os.path.basename(path)}"\r\n'
                f"Content-Type: audio/wav\r\n\r\n").encode() + data + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={boundary}"

"""Helpers shared by the real Engines."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def device() -> str:
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def reference(settings: dict) -> tuple[str, str]:
    """The Donor reference clip (absolute path) and its exact transcript."""
    audio = REPO / settings["reference_audio"]
    text = (REPO / settings["reference_text"]).read_text().strip()
    return str(audio), text

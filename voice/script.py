"""Turning a Script into Chunks, and handling inline cues like [laughs]."""

import re

CUE = re.compile(r"\[([a-z][a-z \-]*)\]", re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?…])[\"')\]]*\s+|\n\s*\n")
WORD = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)*")

MAX_CHUNK_CHARS = 300


def cues_in(text: str) -> list[str]:
    return [m.group(1).lower() for m in CUE.finditer(text)]


def keep_cues(text: str, supported: frozenset[str]) -> str:
    """Drop cues the Engine can't perform, leaving the ones it can."""

    def repl(m: re.Match) -> str:
        return m.group(0) if m.group(1).lower() in supported else ""

    return re.sub(r"[ \t]{2,}", " ", CUE.sub(repl, text)).strip()


def count_words(text: str) -> int:
    """Spoken words only; cues aren't spoken."""
    return len(WORD.findall(CUE.sub(" ", text)))


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_END.split(text) if s and s.strip()]


def split_chunks(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Pack whole sentences into Chunks of at most max_chars.

    A single sentence longer than max_chars becomes its own Chunk rather than
    being cut mid-sentence, which would break the delivery.
    """
    chunks: list[str] = []
    current = ""
    for sentence in sentences(text):
        candidate = f"{current} {sentence}".strip()
        if current and len(candidate) > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(current)
    return [c for c in chunks if count_words(c) > 0]

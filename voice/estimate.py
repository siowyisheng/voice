"""Estimated Duration: words x the Voice's seconds-per-word, learned from its past Takes."""

from .script import count_words

# How strongly the Voice's default rate counts, in words. With fewer past
# words than this, the default dominates; after a few Takes, history wins.
PRIOR_WORDS = 150


def seconds_per_word(default: float, history: list[tuple[int, float]]) -> float:
    """Blend the default rate with past Takes, given as (words, duration_seconds)."""
    words = sum(w for w, _ in history)
    seconds = sum(s for _, s in history)
    return (PRIOR_WORDS * default + seconds) / (PRIOR_WORDS + words)


def estimate_seconds(script: str, rate: float) -> float:
    return count_words(script) * rate

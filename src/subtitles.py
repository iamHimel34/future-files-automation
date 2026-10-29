from __future__ import annotations


def phrase_at_time(
    narration: str,
    elapsed_seconds: float,
    speech_duration_seconds: float,
    words_per_phrase: int = 5,
) -> str:
    """Return a compact word-group subtitle for an approximate point in a speech clip."""
    words = narration.split()
    if (
        not words
        or speech_duration_seconds <= 0
        or elapsed_seconds < 0
        or elapsed_seconds >= speech_duration_seconds
        or words_per_phrase < 1
    ):
        return ""

    ratio = min(0.999999, max(0.0, elapsed_seconds / speech_duration_seconds))
    word_index = min(len(words) - 1, int(ratio * len(words)))
    phrase_start = (word_index // words_per_phrase) * words_per_phrase
    return " ".join(words[phrase_start:phrase_start + words_per_phrase])

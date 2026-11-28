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

    # Longer spoken words occupy more time than short function words.
    weights = [max(1.0, len(word) / 6.0) for word in words]
    total_weight = sum(weights)
    target = min(0.999999, max(0.0, elapsed_seconds / speech_duration_seconds)) * total_weight
    running = 0.0
    word_index = len(words) - 1
    for index, weight in enumerate(weights):
        running += weight
        if target < running:
            word_index = index
            break

    phrase_start = (word_index // words_per_phrase) * words_per_phrase
    phrase_end = min(len(words), phrase_start + words_per_phrase)
    # Prefer a nearby spoken pause while keeping captions to a short reading chunk.
    for index in range(word_index, min(phrase_end, word_index + 2)):
        if words[index].endswith((".", "!", "?", ",", ";", ":")):
            phrase_end = index + 1
            break
    return " ".join(words[phrase_start:phrase_end])

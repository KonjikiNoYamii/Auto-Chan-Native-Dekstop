"""
WakeWord - Detects wake words ("silica", "silika", etc.) in user input.
Ported from Kotlin com.silica.assistant.core.WakeWord
"""

from silica_assistant.core.command.string_similarity import StringSimilarity


class WakeWord:
    """Wake word detection with fuzzy matching and greeting stripping."""

    ALIASES = ["silica", "silika", "si rika", "sirika", "sylica", "cilika"]
    _SINGLE_WORD_ALIASES = ["silica", "silika", "sirika", "sylica", "cilika"]
    _GREETINGS = ["hai ", "hey ", "halo ", "hello ", "hei ", "hi "]

    FUZZY_THRESHOLD = 0.45

    @classmethod
    def _strip_greeting(cls, normalized: str) -> str:
        """Remove greeting prefix if present."""
        for greeting in cls._GREETINGS:
            if normalized.startswith(greeting):
                return normalized.removeprefix(greeting).strip()
        return normalized

    @classmethod
    def extract_command(cls, input_str: str) -> str | None:
        """Extract the command after a wake word. Returns None if no wake word found."""
        normalized = cls._strip_greeting(input_str.lower().strip())

        for alias in cls.ALIASES:
            if normalized.startswith(alias):
                remainder = normalized.removeprefix(alias).strip()
                return remainder if remainder else None

        # Fuzzy match for typos in single-word wake words
        first_word = normalized.split()[0] if normalized.split() else None
        if first_word is None:
            return None
        matched = StringSimilarity.best_match(first_word, cls._SINGLE_WORD_ALIASES, threshold=cls.FUZZY_THRESHOLD)

        if matched is not None:
            remainder = normalized.removeprefix(first_word).strip()
            return remainder if remainder else None

        return None

    @classmethod
    def is_wake_word(cls, input_str: str) -> bool:
        """Check if input starts with a wake word."""
        normalized = cls._strip_greeting(input_str.lower().strip())
        for alias in cls.ALIASES:
            if normalized.startswith(alias):
                return True
        first_word = normalized.split()[0] if normalized.split() else ""
        return StringSimilarity.best_match(first_word, cls._SINGLE_WORD_ALIASES, threshold=cls.FUZZY_THRESHOLD) is not None

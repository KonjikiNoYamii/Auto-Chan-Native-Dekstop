"""
StringSimilarity - Levenshtein distance based fuzzy matching.
Ported from Kotlin com.silica.assistant.core.command.StringSimilarity
"""


class StringSimilarity:
    """Static methods for fuzzy string matching using Levenshtein distance."""

    @staticmethod
    def levenshtein(a: str, b: str) -> int:
        """Compute Levenshtein edit distance between two strings."""
        a_len, b_len = len(a), len(b)
        # Use two rows for memory efficiency
        prev = list(range(b_len + 1))
        curr = [0] * (b_len + 1)

        for i in range(1, a_len + 1):
            curr[0] = i
            for j in range(1, b_len + 1):
                cost = 0 if a[i - 1] == b[j - 1] else 1
                curr[j] = min(
                    prev[j] + 1,       # deletion
                    curr[j - 1] + 1,   # insertion
                    prev[j - 1] + cost  # substitution
                )
            prev, curr = curr, prev

        return prev[b_len]

    @staticmethod
    def is_similar(input_str: str, target: str, threshold: float = 0.35) -> bool:
        """Check if two strings are similar within a threshold (0.0 = exact, 1.0 = completely different)."""
        if input_str == target:
            return True
        max_len = max(len(input_str), len(target))
        if max_len == 0:
            return True
        distance = StringSimilarity.levenshtein(input_str.lower(), target.lower())
        ratio = distance / max_len
        return ratio <= threshold

    @staticmethod
    def best_match(input_str: str, candidates: list[str], threshold: float = 0.35) -> str | None:
        """Find the best matching candidate string within threshold."""
        best = None
        best_ratio = float('inf')
        for candidate in candidates:
            max_len = max(len(input_str), len(candidate))
            if max_len == 0:
                continue
            distance = StringSimilarity.levenshtein(input_str.lower(), candidate.lower())
            ratio = distance / max_len
            if ratio <= threshold and ratio < best_ratio:
                best_ratio = ratio
                best = candidate
        return best

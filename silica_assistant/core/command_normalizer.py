"""
CommandNormalizer - Matches user input against command aliases using fuzzy token scoring.
Ported from Kotlin com.silica.assistant.core.CommandNormalizer
"""

import re
from silica_assistant.core.command_aliases import CommandAliases
from silica_assistant.core.command.string_similarity import StringSimilarity
from silica_assistant.model.command_result import CommandResult


class CommandNormalizer:
    """Normalizes user input and finds the best matching command."""

    @staticmethod
    def _normalize_text(input_str: str) -> str:
        """Lowercase, trim, remove non-alphanumeric chars (except spaces), collapse whitespace."""
        result = input_str.lower().strip()
        result = re.sub(r'[^a-z0-9\s]', '', result)
        result = re.sub(r'\s+', ' ', result)
        return result

    @staticmethod
    def _tokenize(input_str: str) -> list[str]:
        """Split into non-empty tokens."""
        return [t for t in input_str.split() if t]

    @staticmethod
    def _fuzzy_tokenize(input_tokens: list[str], alias_tokens: list[str]) -> list[dict]:
        """Match input tokens against alias tokens, with fuzzy fallback."""
        result: list[dict] = []
        used: set[int] = set()

        for alias_token in alias_tokens:
            matched = False
            # Exact match first
            for i, input_token in enumerate(input_tokens):
                if i in used:
                    continue
                if input_token == alias_token:
                    result.append({"token": input_token, "is_fuzzy": False, "original": alias_token})
                    used.add(i)
                    matched = True
                    break
            if not matched:
                # Fuzzy match
                for i, input_token in enumerate(input_tokens):
                    if i in used:
                        continue
                    if StringSimilarity.is_similar(input_token, alias_token):
                        result.append({"token": input_token, "is_fuzzy": True, "original": alias_token})
                        used.add(i)
                        matched = True
                        break
            if not matched:
                result.append({"token": "", "is_fuzzy": False, "original": alias_token})

        return result

    @staticmethod
    def _score(input_tokens: list[str], alias: str) -> int:
        """Score how well input tokens match a given alias."""
        alias_tokens = alias.split()
        fuzzy_tokens = CommandNormalizer._fuzzy_tokenize(input_tokens, alias_tokens)

        score = 0
        for ft in fuzzy_tokens:
            if ft["token"]:
                score += 1 if ft["is_fuzzy"] else 2

        input_joined = " ".join(input_tokens)
        alias_joined = " ".join(alias_tokens)

        if len(alias_tokens) > 1 and alias_joined in input_joined:
            score += 5
        elif len(alias_tokens) == 1 and input_joined == alias_joined:
            score += 5
        else:
            matched_tokens = sum(1 for ft in fuzzy_tokens if ft["token"])
            total_tokens = len(alias_tokens)
            if total_tokens > 0 and matched_tokens >= total_tokens:
                score += 3

        return score

    @classmethod
    def normalize(cls, input_str: str) -> CommandResult | None:
        """Find the best matching command for the input. Returns None if no match."""
        clean = cls._normalize_text(input_str)
        tokens = cls._tokenize(clean)

        best_command: str | None = None
        best_score = 0

        for command, aliases in CommandAliases.aliases.items():
            for alias in aliases:
                alias_clean = cls._normalize_text(alias)
                current_score = cls._score(tokens, alias_clean)

                if current_score > best_score:
                    best_score = current_score
                    best_command = command

        if best_command is not None and best_score > 0:
            return CommandResult(command=best_command, confidence=best_score, raw_input=input_str)
        return None

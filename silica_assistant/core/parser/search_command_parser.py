"""
SearchCommandParser - Detects "search <query>" patterns in user input.
Ported from Kotlin com.silica.assistant.core.parser.SearchCommandParser
"""


class SearchCommandParser:
    """Parses search queries from natural language commands."""

    PREFIXES = [
        "search ",
        "cari ",
        "carikan ",
        "cariin ",
        "google ",
        "searching ",
        "tolong cari ",
        "cari tau ",
        "cari tahu ",
    ]

    @classmethod
    def parse(cls, input_str: str) -> str | None:
        """Extract a search query from input, or None if no search prefix detected."""
        clean = input_str.lower().strip()
        for prefix in cls.PREFIXES:
            if clean.startswith(prefix):
                query = clean.removeprefix(prefix).strip()
                if query:
                    return query
        return None

"""CommandResult model - ported from Kotlin data class"""

from dataclasses import dataclass


@dataclass
class CommandResult:
    """Result of command normalization matching."""
    command: str
    confidence: int
    raw_input: str

"""CommandLog model - ported from Kotlin data class"""

from dataclasses import dataclass
import time


@dataclass
class CommandLog:
    """A log entry for a command that was executed."""
    text: str
    timestamp: float  # seconds since epoch (Python time.time())

    @classmethod
    def now(cls, text: str) -> "CommandLog":
        return cls(text=text, timestamp=time.time())

"""
ChatMessage model - Ported from Kotlin data class
"""

from dataclasses import dataclass, field
import time


@dataclass
class ChatMessage:
    """A single chat message in a conversation."""
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: float = field(default_factory=time.time)

"""
WaifuState - Enum for waifu overlay visual states.
Ported from Kotlin com.silica.assistant.overlay.WaifuState
"""

from enum import Enum


class WaifuState(Enum):
    """Visual states for the waifu overlay character."""
    RELAX = "relax"
    TALK = "talk"
    LISTEN = "listen"
    GAME = "game"

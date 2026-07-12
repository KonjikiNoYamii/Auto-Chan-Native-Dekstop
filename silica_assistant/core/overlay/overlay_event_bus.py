"""
OverlayEventBus - Simple event bus for communication between components.
Ported from Kotlin com.silica.assistant.core.overlay.OverlayEventBus
"""

from typing import Callable, Any


class OverlayEventBus:
    """Central event bus for overlay-related communication."""

    def __init__(self):
        # Event callbacks
        self.on_bubble: Callable[[str], None] | None = None
        self.on_screen_capture: Callable[[], None] | None = None
        self.on_game_comment: Callable[[str], None] | None = None
        self.on_send: Callable[[str], None] | None = None

        # State
        self.navigate_screen: str | None = None
        self.game_mode_request: bool = False

        self.ai_terminal_prompt: str = ""
        self.accessibility_service: Any = None
        self.screen_capture_callback: Callable[[], None] | None = None
        self.game_comment_callback: Callable[[str], None] | None = None

    def bubble(self, message: str):
        """Send a bubble/speech message."""
        if self.on_bubble:
            self.on_bubble(message)

    def send(self, message: str):
        """Send a generic message."""
        if self.on_send:
            self.on_send(message)

    def request_screen_capture(self):
        """Request a screen capture."""
        if self.on_screen_capture:
            self.on_screen_capture()

    def request_game_comment(self, context: str):
        """Request a game comment."""
        if self.on_game_comment:
            self.on_game_comment(context)

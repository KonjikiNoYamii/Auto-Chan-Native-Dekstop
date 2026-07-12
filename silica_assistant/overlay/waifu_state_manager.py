"""
WaifuStateManager - Manages transitions between waifu visual states.
Ported from Kotlin com.silica.assistant.overlay.WaifuStateManager
"""

from silica_assistant.overlay.waifu_state import WaifuState


class WaifuStateManager:
    """Manages the current state of the waifu overlay character."""

    def __init__(self):
        self._current_state = WaifuState.RELAX
        self._listeners: list = []

    @property
    def current_state(self) -> WaifuState:
        return self._current_state

    @current_state.setter
    def current_state(self, new_state: WaifuState):
        if new_state != self._current_state:
            old_state = self._current_state
            self._current_state = new_state
            self._notify(old_state, new_state)

    def set_relax(self):
        self.current_state = WaifuState.RELAX

    def set_talk(self):
        self.current_state = WaifuState.TALK

    def set_listen(self):
        self.current_state = WaifuState.LISTEN

    def set_game(self):
        self.current_state = WaifuState.GAME

    def add_listener(self, callback):
        """Add a listener that gets called on state changes."""
        self._listeners.append(callback)

    def _notify(self, old_state: WaifuState, new_state: WaifuState):
        for listener in self._listeners:
            try:
                listener(old_state, new_state)
            except Exception as e:
                print(f"WaifuStateManager listener error: {e}")

    def reset(self):
        self._current_state = WaifuState.RELAX

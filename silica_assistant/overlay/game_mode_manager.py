"""
GameModeManager - Detects and manages game mode for the overlay.
Ported from Kotlin com.silica.assistant.overlay.GameModeManager
"""

import logging

logger = logging.getLogger(__name__)


class GameModeManager:
    """Manages automatic game mode detection and overlay behavior."""

    # Known game processes on Linux (partial list)
    KNOWN_GAMES = [
        "steam", "steamwebhelper", "steam.exe",
        "wine", "wine64", "wine-preloader",
        "lutris", "heroic", "bottles",
        "minecraft", "java", # Minecraft
        "osu!", "osu",
        "discord",  # Often open with games but exclude
    ]

    def __init__(self):
        self.is_game_mode: bool = False
        self.game_mode_app_package: str | None = None
        self.current_app_package: str | None = None
        self.current_app_name: str | None = None
        self._original_opacity: float = 1.0
        self._game_opacity: float = 0.55

    def set_game_mode(self, active: bool):
        """Toggle game mode on/off."""
        self.is_game_mode = active
        if active:
            logger.info("Game mode activated")
        else:
            logger.info("Game mode deactivated")

    def detect_game_process(self) -> bool:
        """Check if a known game process is running."""
        try:
            import subprocess
            result = subprocess.run(["ps", "-eo", "comm="], capture_output=True, text=True)
            running = result.stdout.split("\n")
            for proc in running:
                proc_name = proc.strip().lower()
                if proc_name and proc_name not in ("discord",):
                    for game in self.KNOWN_GAMES:
                        if game.lower() in proc_name:
                            self.current_app_package = proc_name
                            self.current_app_name = proc_name
                            return True
        except Exception as e:
            logger.error(f"Error detecting game process: {e}")
        return False

    def check_and_toggle(self) -> bool:
        """Auto-detect game and toggle mode. Returns True if mode changed."""
        game_running = self.detect_game_process()
        if game_running and not self.is_game_mode:
            self.set_game_mode(True)
            return True
        elif not game_running and self.is_game_mode:
            self.set_game_mode(False)
            return True
        return False

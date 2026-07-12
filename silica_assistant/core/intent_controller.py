"""
IntentController - Desktop equivalents for Android Intent-based app launching.
Ported from Kotlin com.silica.assistant.core.IntentController
"""

import webbrowser
import subprocess
import shlex
import logging

logger = logging.getLogger(__name__)


class IntentController:
    """Desktop implementation of app launching and URL opening."""

    APP_MAP = {
        "spotify": "spotify",
        "youtube": None,  # Uses browser
        "browser": None,  # Uses webbrowser
        "chrome": "google-chrome",
        "firefox": "firefox",
        "discord": "discord",
        "telegram": "telegram-desktop",
        "whatsapp": None,  # Uses browser
        "code": "code",  # VS Code
        "terminal": "gnome-terminal",
        "calculator": "gnome-calculator",
        "files": "nautilus",
        "settings": "gnome-control-center",
    }

    @classmethod
    def open_app(cls, app_name: str) -> bool:
        """Launch a desktop application by name."""
        clean = app_name.lower().strip()
        executable = cls.APP_MAP.get(clean)
        if executable:
            try:
                subprocess.Popen([executable], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                logger.info(f"Launched app: {executable}")
                return True
            except FileNotFoundError:
                logger.warning(f"Executable not found: {executable}")
                return False
        return False

    @classmethod
    def open_spotify(cls):
        """Open Spotify."""
        if not cls.open_app("spotify"):
            webbrowser.open("https://open.spotify.com")
            logger.info("Opened Spotify web fallback")

    @classmethod
    def open_youtube(cls):
        """Open YouTube in browser."""
        webbrowser.open("https://www.youtube.com")
        logger.info("Opened YouTube")

    @classmethod
    def open_browser(cls):
        """Open default browser."""
        webbrowser.open("https://google.com")
        logger.info("Opened browser")

    @classmethod
    def open_settings(cls):
        """Open system settings."""
        cls.open_app("settings")

    @classmethod
    def search_google(cls, query: str):
        """Search Google for a query."""
        encoded = query.replace(" ", "+")
        webbrowser.open(f"https://www.google.com/search?q={encoded}")
        logger.info(f"Searched Google for: {query}")

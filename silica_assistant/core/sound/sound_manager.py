import os
import logging

from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

logger = logging.getLogger(__name__)

SOUNDS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "sounds")

SOUND_FILES = {
    "pop":              "pop.mp3",
    "level_up":         "level_up.mp3",
    "quest_done":       "quest_done.mp3",
    "greeting_morning": "ohayougozaimasu.ogg",
    "greeting_evening": "konbawa.ogg",
    "greeting_day":     "konnichiwa.ogg",
    "praise":           "subarashiidesune.ogg",
    "welcome":          "okairinasai.ogg",
    "ack":              "haik.ogg",
}


class SoundManager:
    def __init__(self):
        self._enabled = True
        self._player = QMediaPlayer()
        self._audio = QAudioOutput()
        self._player.setAudioOutput(self._audio)
        self._audio.setVolume(0.5)

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool):
        self._enabled = value

    def play(self, name: str):
        if not self._enabled:
            return
        fname = SOUND_FILES.get(name)
        if not fname:
            logger.warning(f"Unknown sound: {name}")
            return
        path = os.path.join(SOUNDS_DIR, fname)
        if not os.path.exists(path):
            logger.warning(f"Sound file not found: {path}")
            return
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()

    def stop(self):
        self._player.stop()

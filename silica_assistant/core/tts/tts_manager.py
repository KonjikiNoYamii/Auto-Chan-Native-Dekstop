import logging
import threading

logger = logging.getLogger(__name__)


class TtsManager:
    def __init__(self):
        self._engine = None
        self._enabled = True
        self._rate = 180
        self._voice = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        try:
            import pyttsx3
            return True
        except ImportError:
            return False

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool):
        self._enabled = value

    def _init_engine(self):
        if self._engine is not None:
            return
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._engine.setProperty("rate", self._rate)
            voices = self._engine.getProperty("voices")
            for v in voices:
                if "indonesian" in v.name.lower() or "id" in v.id.lower():
                    self._voice = v.id
                    break
            if not self._voice and len(voices) > 0:
                self._voice = voices[0].id
            if self._voice:
                self._engine.setProperty("voice", self._voice)
        except Exception as e:
            logger.error(f"TTS init error: {e}")
            self._engine = None

    def speak(self, text: str):
        if not self._enabled:
            return
        threading.Thread(target=self._speak_sync, args=(text,), daemon=True).start()

    def _speak_sync(self, text: str):
        with self._lock:
            self._init_engine()
            if self._engine:
                try:
                    self._engine.say(text)
                    self._engine.runAndWait()
                except Exception as e:
                    logger.error(f"TTS speak error: {e}")

    def stop(self):
        with self._lock:
            if self._engine:
                try:
                    self._engine.stop()
                except Exception:
                    pass

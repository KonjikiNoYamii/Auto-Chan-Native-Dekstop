import logging
import threading
import time

import speech_recognition as sr

from silica_assistant.core.voice.voice_manager import _record_audio

logger = logging.getLogger(__name__)

CHUNK_DURATION = 3


class ContinuousListener:
    def __init__(self, wake_word: str = "Silica"):
        self._wake_word = wake_word.lower().strip()
        self._running = False
        self._on_command: callable = None
        self._on_listening: callable = None
        self._on_error: callable = None
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    @property
    def wake_word(self) -> str:
        return self._wake_word

    @wake_word.setter
    def wake_word(self, value: str):
        self._wake_word = value.lower().strip()

    @property
    def running(self) -> bool:
        return self._running

    def start(self, on_command: callable = None, on_listening: callable = None, on_error: callable = None):
        with self._lock:
            if self._running:
                return
            self._on_command = on_command
            self._on_listening = on_listening
            self._on_error = on_error
            self._running = True
            self._stop_event.clear()

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info(f"ContinuousListener started, wake_word='{self._wake_word}'")

    def stop(self):
        with self._lock:
            self._running = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=3)
            self._thread = None
        logger.info("ContinuousListener stopped")

    def _run(self):
        try:
            recognizer_langs = ["id-ID", "en-US"]
            recognizers = {lang: sr.Recognizer() for lang in recognizer_langs}

            logger.debug("Listener _run started")
            if self._on_listening:
                self._on_listening(True)

            while self._running and not self._stop_event.is_set():
                logger.debug("Recording audio chunk...")
                audio = _record_audio(duration=CHUNK_DURATION)
                if audio is None:
                    logger.warning("_record_audio returned None (mic error?)")
                    time.sleep(0.5)
                    continue

                logger.debug(f"Audio chunk recorded ({len(audio.frame_data)} bytes), sending to STT...")

                text = None
                for lang, rec in recognizers.items():
                    try:
                        text = rec.recognize_google(audio, language=lang)
                        if text:
                            logger.info(f"STT ({lang}): '{text}'")
                            break
                    except sr.UnknownValueError:
                        logger.debug(f"STT ({lang}): no speech detected")
                        continue
                    except sr.RequestError as e:
                        logger.warning(f"STT request error ({lang}): {e}")
                        if self._on_error:
                            self._on_error(f"STT error ({lang}): {e}")
                        break
                    except Exception as e:
                        logger.error(f"STT unexpected error ({lang}): {e}")
                        break

                if not text:
                    continue

                text_lower = text.lower().strip()
                logger.debug(f"Checking wake word '{self._wake_word}' in '{text_lower}'")

                if self._wake_word in text_lower:
                    command = text_lower.replace(self._wake_word, "", 1).strip()
                    logger.info(f"Wake word detected! command='{command}' raw='{text}'")
                    if self._on_command:
                        self._on_command(command, text)
        except Exception as e:
            logger.error(f"Listener _run crashed: {e}", exc_info=True)

    def wake_detected(self, wake_text: str):
        if self._on_listening:
            self._on_listening(True)
        if self._on_command:
            self._on_command("", wake_text)

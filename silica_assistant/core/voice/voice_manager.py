import asyncio
import logging
import os
import subprocess
import tempfile
import threading

import speech_recognition as sr

logger = logging.getLogger(__name__)

_phone_mic_ref = None


def set_phone_mic_ref(ref):
    global _phone_mic_ref
    _phone_mic_ref = ref


def _record_audio(duration: float = 3.0, rate: int = 16000) -> sr.AudioData | None:
    # Check phone mic first
    if _phone_mic_ref and _phone_mic_ref.is_running:
        raw_chunks = []
        target_bytes = int(rate * 2 * duration)
        collected = 0
        deadline = threading.current_thread().ident and duration

        import time
        start = time.time()
        while collected < target_bytes and (time.time() - start) < duration + 0.5:
            try:
                loop = asyncio.new_event_loop()
                chunk = loop.run_until_complete(
                    asyncio.wait_for(_phone_mic_ref.get_audio_chunk(timeout=0.3), timeout=0.5)
                )
                loop.close()
                if chunk:
                    raw_chunks.append(chunk)
                    collected += len(chunk)
            except Exception:
                break

        if raw_chunks:
            raw_audio = b"".join(raw_chunks)
            wav_buf = __import__("io").BytesIO()
            with __import__("wave").open(wav_buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(rate)
                wf.writeframes(raw_audio)
            try:
                with sr.AudioFile(__import__("io").BytesIO(wav_buf.getvalue())) as source:
                    recognizer = sr.Recognizer()
                    return recognizer.record(source)
            except Exception as e:
                logger.debug(f"Phone mic AudioFile error: {e}")
                return None
        return None

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_path = tmp.name
    tmp.close()

    pulse_source = _get_pulse_source()
    env = os.environ.copy()
    if pulse_source:
        env["PULSE_SOURCE"] = pulse_source
    else:
        env.pop("PULSE_SOURCE", None)

    cmd = [
        "arecord", "-q",
        "-r", str(rate),
        "-f", "S16_LE",
        "-c", "1",
        "-d", str(int(duration)),
        tmp_path,
    ]
    try:
        subprocess.run(cmd, capture_output=True, timeout=int(duration) + 2, env=env)
    except Exception as e:
        logger.debug(f"arecord failed: {e}")
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        return None

    if not os.path.exists(tmp_path) or os.path.getsize(tmp_path) < 1000:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        return None

    try:
        with sr.AudioFile(tmp_path) as source:
            recognizer = sr.Recognizer()
            audio = recognizer.record(source)
        return audio
    except Exception as e:
        logger.debug(f"AudioFile error: {e}")
        return None
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


class VoiceManager:
    def __init__(self):
        self._listening = False
        self._language = "id-ID"
        self._on_result: callable = None
        self._on_error: callable = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    @property
    def available(self) -> bool:
        return True

    def start_listening(self, on_result: callable = None, on_error: callable = None):
        if self._listening:
            return

        self._on_result = on_result
        self._on_error = on_error
        self._listening = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()

    def stop_listening(self):
        self._listening = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _listen_loop(self):
        while self._listening and not self._stop_event.is_set():
            audio = _record_audio(duration=2.0)
            if audio is None:
                continue

            try:
                recognizer = sr.Recognizer()
                text = recognizer.recognize_google(audio, language=self._language)
                if text and self._on_result:
                    self._on_result(text)
            except sr.UnknownValueError:
                pass
            except sr.RequestError as e:
                if self._on_error:
                    self._on_error(f"Google API error: {e}")
            except Exception as e:
                logger.error(f"Voice recognition error: {e}")

    def listen_once(self, timeout: int = 5) -> str | None:
        audio = _record_audio(duration=timeout)
        if audio is None:
            return None

        try:
            recognizer = sr.Recognizer()
            text = recognizer.recognize_google(audio, language=self._language)
            return text
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            logger.error(f"Google API error: {e}")
            return None
        except Exception as e:
            logger.error(f"STT error: {e}")
            return None

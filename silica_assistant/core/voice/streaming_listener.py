import asyncio
import io
import logging
import math
import os
import struct
import subprocess
import threading
import time
import wave

import speech_recognition as sr

try:
    import webrtcvad
    _vad = webrtcvad.Vad(2)  # medium aggressiveness
    _HAVE_WEBRTC_VAD = True
except ImportError:
    _HAVE_WEBRTC_VAD = False

logger = logging.getLogger(__name__)

RATE = 16000
SAMPLE_WIDTH = 2
FRAME_DURATION = 0.5
FRAME_SAMPLES = int(RATE * FRAME_DURATION)
FRAME_BYTES = FRAME_SAMPLES * SAMPLE_WIDTH

SILENCE_FRAMES_TO_END = int(1.5 / FRAME_DURATION)  # ~1.5s silence = end
MIN_SPEECH_FRAMES = int(0.3 / FRAME_DURATION)       # 0.3s min
ACK_FRAMES_MIN = int(0.5 / FRAME_DURATION)           # 0.5s min to acknowledge
ACK_FRAMES_MAX = int(2.0 / FRAME_DURATION)           # 2.0s max: only ack short utterances
MERGE_SILENCE_FRAMES = int(0.8 / FRAME_DURATION)
CALIBRATION_FRAMES = int(3.0 / FRAME_DURATION)
MIN_ENERGY = 3000.0
THRESHOLD_MULTIPLIER = 1.3
UTTERANCE_COOLDOWN = 1.0

CHUNKED_DURATION = 3.0
CHUNKED_PAUSE = 0.3

_phone_mic_ref = None


def set_phone_mic_ref(ref):
    global _phone_mic_ref
    _phone_mic_ref = ref


def _read_exact(fd: int, n: int) -> bytes | None:
    buf = bytearray()
    while len(buf) < n:
        chunk = os.read(fd, n - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def _rms(data: bytes) -> float:
    if len(data) < 2:
        return 0.0
    samples = struct.unpack(f"<{len(data)//2}h", data)
    sum_sq = sum(s * s for s in samples)
    return math.sqrt(sum_sq / len(samples))


def _pulse_source() -> str | None:
    try:
        result = subprocess.run(
            ["pactl", "list", "sources", "short"],
            capture_output=True, text=True, timeout=3,
        )
        for line in result.stdout.strip().split("\n"):
            parts = line.split()
            if len(parts) >= 2 and ".monitor" not in parts[1]:
                return parts[1]
    except Exception:
        pass
    return None


def _recognize_google(audio: sr.AudioData, langs: list[str] = None) -> str | None:
    if langs is None:
        langs = ["en-US", "id-ID"]
    recognizer = sr.Recognizer()
    for lang in langs:
        try:
            text = recognizer.recognize_google(audio, language=lang)
            if text:
                logger.info(f"STT ({lang}): '{text}'")
                return text
        except sr.UnknownValueError:
            continue
        except sr.RequestError as e:
            logger.warning(f"STT request error ({lang}): {e}")
            return None
        except Exception as e:
            logger.error(f"STT unexpected error ({lang}): {e}")
            return None
    return None


def _build_wav(raw_audio: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(RATE)
        wf.writeframes(raw_audio)
    wav_bytes = buf.getvalue()
    buf.close()
    return wav_bytes


def _audio_to_audiodata(raw_audio: bytes) -> sr.AudioData | None:
    logger.debug(f"_audio_to_audiodata: raw={len(raw_audio)} bytes")
    wav_bytes = _build_wav(raw_audio)
    logger.debug(f"_audio_to_audiodata: wav={len(wav_bytes)} bytes")
    try:
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            recognizer = sr.Recognizer()
            audio = recognizer.record(source)
            logger.debug(f"_audio_to_audiodata: AudioData created ({len(audio.frame_data)} bytes)")
            return audio
    except Exception as e:
        logger.error(f"AudioFile error: {e}", exc_info=True)
        return None


class StreamingListener:
    def __init__(self, wake_word: str = "Silica"):
        self._wake_word = wake_word.lower().strip()
        self._running = False
        self._on_command: callable = None
        self._on_listen: callable = None
        self._on_error: callable = None
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._process: subprocess.Popen | None = None
        self._listen_mode = False
        self._listen_mode_timeout = 0.0
        self._recording = False  # guard: prevents re-entering while recording

    @property
    def wake_word(self) -> str:
        return self._wake_word

    @wake_word.setter
    def wake_word(self, value: str):
        self._wake_word = value.lower().strip()

    @property
    def running(self) -> bool:
        return self._running

    def start(self, on_command: callable = None, on_listen: callable = None, on_error: callable = None):
        with self._lock:
            if self._running:
                return
            self._on_command = on_command
            self._on_listen = on_listen
            self._on_error = on_error
            self._running = True
            self._stop_event.clear()

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info(f"StreamingListener started, wake_word='{self._wake_word}'")

    def stop(self):
        with self._lock:
            self._running = False
        self._stop_event.set()
        self._kill_process()
        if self._thread:
            self._thread.join(timeout=3)
            self._thread = None
        logger.info("StreamingListener stopped")

    def _kill_process(self):
        proc, self._process = self._process, None
        if proc:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _run(self):
        try:
            # Check phone mic first
            if _phone_mic_ref and _phone_mic_ref.is_running:
                logger.info("Phone mic mode: using WebSocket audio")
                self._phone_mic_loop()
                return

            # Try streaming mode first (parec)
            pulse_src = _pulse_source()

            rec_cmd = [
                "parec",
                "--format=s16le",
                f"--rate={RATE}",
                "--channels=1",
                "--raw",
            ]
            if pulse_src:
                rec_cmd.append(f"--device={pulse_src}")

            logger.debug(f"Starting: {' '.join(rec_cmd)}")
            self._process = subprocess.Popen(
                rec_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
            fd = self._process.stdout.fileno()
            os.set_blocking(fd, True)

            # Calibration (3 seconds)
            rms_vals = []
            for _ in range(CALIBRATION_FRAMES):
                chunk = _read_exact(fd, FRAME_BYTES)
                if chunk is None:
                    raise RuntimeError("mic pipe closed during calibration")
                rms_vals.append(_rms(chunk))

            rms_vals.sort()
            ambient = rms_vals[len(rms_vals) // 4] if rms_vals else 0  # 25th percentile
            threshold = max(ambient * THRESHOLD_MULTIPLIER, MIN_ENERGY)
            logger.info(f"Streaming mode: ambient RMS={ambient:.1f}, threshold={threshold:.1f}")

            self._stream_loop(fd, threshold)

        except Exception as e:
            logger.warning(f"Streaming mode failed ({e}), falling back to chunked mode")
            self._kill_process()
            self._chunked_loop()

    def _is_speech(self, data: bytes) -> bool:
        if not _HAVE_WEBRTC_VAD:
            return _rms(data) > MIN_ENERGY
        # Split 0.5s frame (~16000 bytes) into 30ms chunks (480 bytes each at 16kHz)
        for i in range(0, len(data), 480):
            chunk = data[i:i+480]
            if len(chunk) == 480:
                try:
                    if _vad.is_speech(chunk, RATE):
                        return True
                except Exception:
                    pass
        return False

    def _stream_loop(self, fd: int, initial_threshold: float):
        speech_buf = bytearray()
        speech_frames = 0
        silence_frames = 0
        in_speech = False
        last_utterance_time = 0.0

        while self._running and not self._stop_event.is_set():
            chunk = _read_exact(fd, FRAME_BYTES)
            if chunk is None:
                if in_speech and speech_frames >= MIN_SPEECH_FRAMES:
                    self._check_wake_word(bytes(speech_buf))
                logger.warning("mic pipe ended")
                break

            if self._is_speech(chunk):
                speech_buf.extend(chunk)
                speech_frames += 1
                silence_frames = 0
                if not in_speech:
                    in_speech = True
                    logger.info(f"Speech START ({'webrtc' if _HAVE_WEBRTC_VAD else 'energy'})")
            elif in_speech:
                silence_frames += 1
                now = time.time()
                if silence_frames >= SILENCE_FRAMES_TO_END:
                    if speech_frames >= MIN_SPEECH_FRAMES and (now - last_utterance_time) >= UTTERANCE_COOLDOWN:
                        logger.info(f"Speech END (frames={speech_frames}), re-recording...")
                        self._check_wake_word(bytes(speech_buf))
                        last_utterance_time = now
                    speech_buf = bytearray()
                    speech_frames = 0
                    silence_frames = 0
                    in_speech = False

        self._kill_process()

    def _chunked_loop(self):
        """Fallback: record fixed chunks using arecord."""
        from silica_assistant.core.voice.voice_manager import _record_audio

        logger.info("Chunked fallback mode active")
        while self._running and not self._stop_event.is_set():
            logger.debug("Chunked: recording...")
            audio = _record_audio(duration=CHUNKED_DURATION)
            if audio is None:
                logger.warning("Chunked: _record_audio failed")
                time.sleep(1.0)
                continue

            logger.debug(f"Chunked: recorded {len(audio.frame_data)} bytes")
            text = _recognize_google(audio)
            if text:
                logger.info(f"Chunked: STT='{text}'")
                self._check_wake_text(text)

            time.sleep(CHUNKED_PAUSE)

    def _phone_mic_loop(self):
        """Phone mic mode: read audio from PhoneMic WebSocket queue."""
        speech_buf = bytearray()
        speech_frames = 0
        silence_frames = 0
        in_speech = False
        last_utterance_time = 0.0
        threshold = MIN_ENERGY

        logger.info("Phone mic loop started")
        while self._running and not self._stop_event.is_set():
            # Read 0.5s of audio from phone mic queue
            chunk = self._read_phone_mic_chunk(FRAME_BYTES)
            if chunk is None:
                time.sleep(0.1)
                continue

            rms = _rms(chunk)
            if rms > threshold:
                speech_buf.extend(chunk)
                speech_frames += 1
                silence_frames = 0
                if not in_speech:
                    in_speech = True
                    logger.info(f"Phone mic: Speech START (RMS={rms:.1f})")
            elif in_speech:
                silence_frames += 1
                now = time.time()
                if silence_frames >= SILENCE_FRAMES_TO_END:
                    if speech_frames >= MIN_SPEECH_FRAMES and (now - last_utterance_time) >= UTTERANCE_COOLDOWN:
                        logger.info(f"Phone mic: Speech END (frames={speech_frames})")
                        self._check_wake_word(bytes(speech_buf))
                        last_utterance_time = now
                    speech_buf = bytearray()
                    speech_frames = 0
                    silence_frames = 0
                    in_speech = False

        logger.info("Phone mic loop ended")

    def _read_phone_mic_chunk(self, target_bytes: int) -> bytes | None:
        """Read exactly target_bytes from phone mic queue."""
        buf = bytearray()
        deadline = time.time() + 1.0
        while len(buf) < target_bytes and time.time() < deadline:
            try:
                loop = asyncio.new_event_loop()
                chunk = loop.run_until_complete(
                    asyncio.wait_for(_phone_mic_ref.get_audio_chunk(timeout=0.3), timeout=0.5)
                )
                loop.close()
                if chunk:
                    buf.extend(chunk)
                else:
                    break
            except Exception:
                break
        return bytes(buf) if buf else None

    def _get_wake_variants(self) -> list[str]:
        variants = [self._wake_word]
        ww = self._wake_word
        if ww == "silica":
            variants.extend(["silika", "sirika", "cilika", "sylica"])
        elif ww == "yami":
            variants.extend(["kami", "yummy", "yam", "yammi"])
        return variants

    def _check_wake_text(self, text: str):
        text_lower = text.lower().strip()
        variants = self._get_wake_variants()
        logger.info(f"Checking wake variants {variants} against '{text_lower}'")
        for wv in variants:
            if wv in text_lower:
                command = text_lower.replace(wv, "", 1).strip()
                logger.info(f"Wake word '{wv}' detected! command='{command}' raw='{text}'")
                if self._on_command:
                    self._on_command(command, text)
                self._listen_mode = False
                return True
        # Listen mode: treat any text as command
        if self._listen_mode:
            if time.time() > self._listen_mode_timeout:
                logger.info("Listen mode expired")
                self._listen_mode = False
            else:
                logger.info(f"Listen mode: forwarding as command '{text}'")
                self._listen_mode = False
                if self._on_command:
                    self._on_command(text_lower, text)
                return True
        logger.info("No wake word match")
        return False

    def _check_wake_word(self, raw_audio: bytes):
        frames = len(raw_audio) // FRAME_BYTES
        logger.info(f"_check_wake_word: {frames} speech frames, STT on parec buffer...")
        audio = _audio_to_audiodata(raw_audio)
        if audio is not None:
            text = _recognize_google(audio)
            if text:
                logger.info(f"_check_wake_word: raw text='{text}'")
                self._check_wake_text(text)
                return

        # Fallback: re-record with arecord (works better for quiet mics)
        if self._recording:
            logger.debug("already recording, skipping re-record fallback")
            if ACK_FRAMES_MIN <= frames <= ACK_FRAMES_MAX:
                self._listen_mode = True
                self._listen_mode_timeout = time.time() + 10.0
                if self._on_command:
                    self._on_command("", "")
            return
        self._recording = True
        try:
            logger.info(f"_check_wake_word: parec STT failed, re-recording with arecord...")
            from silica_assistant.core.voice.voice_manager import _record_audio
            audio2 = _record_audio(duration=1.5)
            if audio2 is None:
                logger.warning("re-recording failed")
                if ACK_FRAMES_MIN <= frames <= ACK_FRAMES_MAX:
                    self._listen_mode = True
                    self._listen_mode_timeout = time.time() + 10.0
                    if self._on_command:
                        self._on_command("", "")
                return

            text2 = _recognize_google(audio2)
            if text2:
                logger.info(f"_check_wake_word: arecord got '{text2}'")
                self._check_wake_text(text2)
                return

            logger.debug(f"both STT failed ({frames} frames)")
            if ACK_FRAMES_MIN <= frames <= ACK_FRAMES_MAX:
                self._listen_mode = True
                self._listen_mode_timeout = time.time() + 10.0
                if self._on_command:
                    self._on_command("", "")
        finally:
            self._recording = False

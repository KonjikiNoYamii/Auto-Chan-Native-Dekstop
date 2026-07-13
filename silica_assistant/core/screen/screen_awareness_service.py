import time
import logging
import threading

from PySide6.QtCore import QObject, Signal

from silica_assistant.core.screen.pixel_analyzer import PixelAnalyzer
from silica_assistant.core.screen.scene_detector import SceneDetector
from silica_assistant.core.screen.object_detector import ObjectDetector
from silica_assistant.core.tracker.object_tracker import ObjectTracker
from silica_assistant.database import save_or_get_scene, get_stable_scenes

logger = logging.getLogger(__name__)


class AwarenessSignal(QObject):
    object_found = Signal(dict)
    commentary_needed = Signal(str, dict)
    scene_changed = Signal(str, str)


class ScreenAwarenessService:
    def __init__(self, config: dict, signal: AwarenessSignal | None = None,
                 personality=None, drive_system=None):
        self.config = config
        self.signal = signal
        self.personality = personality
        self.drive_system = drive_system
        self.pixel_analyzer = PixelAnalyzer()
        self.scene_detector = SceneDetector()
        self.object_detector = ObjectDetector(config)
        self.object_tracker = ObjectTracker()
        self._enabled = True
        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._last_vision_call = 0.0
        self._vision_cooldown = 300
        self._scan_interval = 1.0
        self._vision_interval = 60.0
        self._last_vision_scan = 0.0
        self._consecutive_no_change = 0
        self._max_no_change_before_skip = 30

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._awareness_loop, daemon=True, name="ScreenAwareness")
        self._thread.start()
        logger.info("[Awareness] Service started")

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
        logger.info("[Awareness] Service stopped")

    def set_enabled(self, enabled: bool):
        with self._lock:
            self._enabled = enabled
        logger.info("[Awareness] %s", "enabled" if enabled else "disabled")

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    @property
    def budget_status(self) -> dict:
        return {
            "api_calls_today": self.object_detector.api_calls_today,
            "can_call_api": self.object_detector.can_call_api,
            "enabled": self._enabled,
            "running": self._running,
        }

    def _awareness_loop(self):
        while self._running:
            try:
                if not self._enabled:
                    time.sleep(2)
                    continue
                self._tick()
                time.sleep(self._scan_interval)
            except Exception as e:
                logger.error("[Awareness] Loop error: %s", e, exc_info=True)
                time.sleep(5)

    def _tick(self):
        scene_info = self.scene_detector.detect_current_scene()
        is_game = scene_info["is_game"]
        scene_type = scene_info["scene_type"]
        game_name = scene_info["game_name"]
        is_stable = scene_info["is_stable"]
        fp = scene_info["fingerprint"]
        if fp != self.scene_detector._current_fingerprint:
            self.scene_detector._current_fingerprint = fp
            try:
                scene_id = save_or_get_scene(game_name, scene_type, fp)
                self.object_tracker.set_scene(scene_id)
                self.scene_detector.current_scene_id = scene_id
            except Exception as e:
                logger.debug("[Awareness] Scene save error: %s", e)
        if not is_game:
            self._consecutive_no_change = 0
            return
        has_change, change_magnitude = self.pixel_analyzer.is_significant_change()
        if not has_change:
            self._consecutive_no_change += 1
            return
        self._consecutive_no_change = 0
        now = time.time()
        if now - self._last_vision_scan < self._vision_interval:
            return
        if not self.object_detector.can_call_api:
            return
        self._last_vision_scan = now
        self._perform_vision_scan(scene_type, game_name, scene_info)

    def _perform_vision_scan(self, scene_type: str, game_name: str, scene_info: dict):
        logger.info("[Awareness] Performing vision scan: %s / %s", game_name, scene_type)
        image_b64 = self.pixel_analyzer.capture_full_base64()
        if not image_b64:
            logger.warning("[Awareness] Failed to capture screen")
            return
        scene_hint = self.scene_detector.get_detection_prompt_hint(scene_type)
        personality_name = self.config.get("assistant_name", "Yami")
        objects = self.object_detector.detect_objects(
            image_base64=image_b64,
            scene_type=scene_type,
            game_name=game_name,
            scene_hint=scene_hint,
            personality_name=personality_name,
        )
        if not objects:
            logger.debug("[Awareness] No objects detected")
            return
        openness = 0.5
        curiosity = 50.0
        if self.personality:
            openness = getattr(self.personality, 'openness', 0.5)
        if self.drive_system:
            curiosity = self.drive_system.drives.get("curiosity", 50.0) / 100.0
        tracked = self.object_tracker.track_objects(
            objects, game_context=game_name,
            personality_openness=openness,
            curiosity_drive=curiosity,
        )
        if not tracked:
            return
        best = max(tracked, key=lambda o: o["interest_score"])
        if best["interest_score"] >= 0.5:
            logger.info("[Awareness] Interesting object: %s (score=%.2f)", best["name"], best["interest_score"])
            if self.signal:
                self.signal.object_found.emit(best)
            memory_context = self.object_tracker.build_memory_context(tracked)
            self._last_vision_call = time.time()
            comment_text = self._build_commentary_prompt(best, tracked, scene_type, game_name, memory_context)
            if self.signal:
                self.signal.commentary_needed.emit(comment_text, best)

    def _build_commentary_prompt(self, target: dict, all_objects: list[dict],
                                  scene_type: str, game_name: str, memory_context: str) -> str:
        is_known = target["is_known"]
        obs_count = target["observation_count"]
        name = target["name"]
        desc = target["description"]
        parts = [f"[OBJEK TARGET] {name}: {desc}"]
        parts.append(f"[GAME] {game_name} - scene: {scene_type}")
        if is_known:
            parts.append(f"[MEMORI] {name} sudah dilihat {obs_count} kali.")
            if target.get("past_comments"):
                parts.append(f"[KOMENTAR LAMA] {target['past_comments'][0][:100]}")
            first = target["first_seen"][:10]
            parts.append(f"[PERTAMA KALI] {first}")
        else:
            parts.append(f"[BARU] {name} belum pernah dilihat sebelumnya.")
        if memory_context:
            parts.append(memory_context)
        return "\n".join(parts)

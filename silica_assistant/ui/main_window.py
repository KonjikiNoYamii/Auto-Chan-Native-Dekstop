import sys
import time
import threading
import logging
from pathlib import Path

from silica_assistant.database import save_episode

from PySide6.QtCore import Qt, QTimer, Signal, QObject, Slot, QPropertyAnimation, QEasingCurve, QPoint
from PySide6.QtGui import QAction, QIcon, QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QStackedWidget, QLabel, QSystemTrayIcon, QMenu,
    QFrame, QSizePolicy, QSpacerItem,
)

from silica_assistant.core.command_manager import CommandManager
from silica_assistant.core.overlay.overlay_event_bus import OverlayEventBus
from silica_assistant.core.llm.mood_manager import MoodManager
from silica_assistant.core.llm.llm_client import LlmClient
from silica_assistant.core.memory.memory_manager import MemoryManager
from silica_assistant.core.memory.episodic_memory import EpisodicMemory
from silica_assistant.core.memory.forgetting_curve import ForgettingCurve
from silica_assistant.core.memory.narrative_identity import NarrativeIdentity
from silica_assistant.core.emotion.emotion_engine import EmotionEngine
from silica_assistant.core.emotion.personality import Personality
from silica_assistant.core.tracker.window_tracker import WindowTracker
from silica_assistant.core.tracker.activity_analyzer import ActivityAnalyzer
from silica_assistant.core.tracker.theory_of_mind import TheoryOfMind
from silica_assistant.core.tracker.ritual_recognition import RitualRecognition
from silica_assistant.core.agency.drive_system import DriveSystem
from silica_assistant.core.agency.inner_monologue import InnerMonologue
from silica_assistant.core.relationship.relationship_model import RelationshipModel
from silica_assistant.core.config.assistant_config import AssistantConfig
from silica_assistant.core.command_history_manager import CommandHistoryManager
from silica_assistant.core.voice.voice_manager import VoiceManager
from silica_assistant.core.voice.streaming_listener import StreamingListener
from silica_assistant.core.voice.phone_mic import PhoneMic
from silica_assistant.core.sound.sound_manager import SoundManager
from silica_assistant.core.screen.screen_capture_service import ScreenCaptureService, get_active_window_info, known_game
from silica_assistant.overlay.waifu_state_manager import WaifuStateManager
from silica_assistant.overlay.waifu_expression_controller import WaifuExpressionController
from silica_assistant.overlay.game_mode_manager import GameModeManager
from silica_assistant.ui.chat_screen import ChatScreen
from silica_assistant.ui.profile_screen import ProfileScreen
from silica_assistant.ui.settings_screen import SettingsScreen
from silica_assistant.ui.phone_mic_screen import PhoneMicScreen
from silica_assistant.ui.guide_screen import GuideScreen
from silica_assistant.ui.face_screen import FaceScreen
from silica_assistant.overlay.overlay_window import OverlayWindow
from silica_assistant.core.screen.screen_awareness_service import ScreenAwarenessService, AwarenessSignal
from silica_assistant.core.system.system_controller import SystemController
from silica_assistant.core.automation.automation_engine import AutomationEngine
from silica_assistant.core.events.os_event_listener import OsEventListener
from silica_assistant.core.memory.habit_tracker import HabitTracker
from silica_assistant.core.proactive.proactive_engine import ProactiveEngine
from silica_assistant.core.proactive.idle_activities import IdleActivities

logger = logging.getLogger(__name__)

class SignalBridge(QObject):
    bubble = Signal(str)
    voice_result = Signal(str)
    navigate = Signal(str)
    overlay_state = Signal(bool)
    screen_capture = Signal()
    game_comment = Signal(str)
    overlay_bubble = Signal(str)
    overlay_bubble_styled = Signal(str, str)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Silica Assistant Desktop")
        self.setMinimumSize(900, 600)
        self.resize(1100, 720)

        # Core components
        self.event_bus = OverlayEventBus()
        self.mood_manager = MoodManager()
        self.memory_manager = MemoryManager()
        self.emotion_engine = EmotionEngine(mood_manager=self.mood_manager)
        self.personality = Personality()
        self.episodic_memory = EpisodicMemory()
        self.forgetting_curve = ForgettingCurve()
        self.narrative = NarrativeIdentity()
        self.drive_system = DriveSystem()
        self.relationship = RelationshipModel()
        self.window_tracker = WindowTracker(get_window_fn=get_active_window_info)
        self.activity_analyzer = ActivityAnalyzer()
        self.theory_of_mind = TheoryOfMind()
        self.ritual_recognition = RitualRecognition()
        self.inner_monologue = InnerMonologue(
            get_window_title_fn=lambda: self.window_tracker.current_title,
            get_active_app_fn=lambda: self.window_tracker.current_app,
        )
        self.game_mode_manager = GameModeManager()
        self.waifu_state = WaifuStateManager()
        self.waifu_expressions = WaifuExpressionController()
        self.command_history = CommandHistoryManager()
        self.voice_manager = VoiceManager()
        self.sound_manager = SoundManager()
        self.llm_client = None
        self.signals = SignalBridge()

        # Overlay window
        self.overlay_window: OverlayWindow | None = None
        self._screenshot_busy = False
        self._comment_cooldown_until = 0.0
        self._manual_express_until = 0.0

        # Config (load from DB first so listener gets correct wake word)
        self.config = AssistantConfig.to_dict()
        try:
            from silica_assistant.database import load_config
            db_cfg = load_config()
            self.config.update(db_cfg)
        except Exception:
            pass

        # Auto-load Gemini API key from native SilicaAssistant project if not set
        if not self.config.get("gemini_api_key", ""):
            try:
                native_props = Path.home() / "Documents/SilicaAssistant/local.properties"
                if native_props.exists():
                    with open(native_props) as f:
                        for line in f:
                            line = line.strip()
                            if line.startswith("GEMINI_API_KEY="):
                                key = line.split("=", 1)[1].strip()
                                if key:
                                    self.config["gemini_api_key"] = key
                                    try:
                                        from silica_assistant.database import save_config
                                        save_config("gemini_api_key", key)
                                    except Exception:
                                        pass
                                    logger.info("Auto-loaded Gemini API key from SilicaAssistant/local.properties")
                                break
            except Exception:
                pass

        # Screen awareness service (after config is loaded)
        self.awareness_signal = AwarenessSignal()
        self.awareness_service = ScreenAwarenessService(
            config=self.config, signal=self.awareness_signal,
            personality=self.personality, drive_system=self.drive_system
        )
        self.awareness_signal.object_found.connect(self._on_awareness_object_found)
        self.awareness_signal.commentary_needed.connect(self._on_awareness_commentary)

        # System control + automation
        self.system_controller = SystemController()
        self.automation_engine = AutomationEngine(
            system_controller=self.system_controller,
            bubble_callback=lambda msg: self._safe_bubble(msg),
        )

        # OS event listener
        self.os_event_listener = OsEventListener(self)

        # Habit tracker
        self.habit_tracker = HabitTracker()

        # Proactive engine
        self.proactive_engine = ProactiveEngine(
            habit_tracker=self.habit_tracker,
            bubble_callback=lambda msg, style: self._safe_bubble_styled(msg, style),
        )

        # Idle activities
        self.idle_activities = IdleActivities(
            bubble_callback=lambda msg, style: self._safe_bubble_styled(msg, style),
        )

        # Idle activity timer
        self._idle_activity_timer = QTimer(self)
        self._idle_activity_timer.timeout.connect(self._on_idle_activity_tick)
        self._idle_activity_timer.start(120000)

        # Phone mic (WebSocket server for Android app)
        self.phone_mic = PhoneMic()
        from silica_assistant.core.voice import voice_manager as _vm
        from silica_assistant.core.voice import streaming_listener as _sl
        _vm.set_phone_mic_ref(self.phone_mic)
        _sl.set_phone_mic_ref(self.phone_mic)
        if str(self.config.get("phone_mic_enabled", "false")) == "true":
            port = self.config.get("phone_mic_port", 8765)
            self.phone_mic.start(port=port)

        # Streaming wake word listener (always-on mic, VAD-based)
        self.listener = StreamingListener(wake_word=self.config.get("assistant_name", "Silica"))
        if self.config.get("always_on_mic", "true") == "true":
            self._start_listener()

        # Command manager
        self.command_manager = CommandManager(
            event_bus=self.event_bus,
            mood_manager=self.mood_manager,
            config=self.config,
            game_mode_manager=self.game_mode_manager,
            automation_engine=self.automation_engine,
        )
        self.command_manager.action_executor.overlay_service = self._get_overlay_service()

        # Try init LLM
        self._init_llm()

        # Connect signals
        self.signals.bubble.connect(self._on_bubble)
        self.signals.voice_result.connect(self._on_voice_result)
        self.signals.navigate.connect(self._navigate_to)
        self.signals.overlay_state.connect(self._toggle_overlay)
        self.signals.overlay_bubble.connect(self._on_overlay_bubble)
        self.signals.overlay_bubble_styled.connect(self._on_overlay_bubble_styled)
        self.signals.screen_capture.connect(self._on_screen_capture_request)
        self.signals.game_comment.connect(self._on_game_comment_request)
        self.event_bus.on_bubble = self._on_bubble_event
        self.event_bus.screen_capture_callback = self._on_screen_capture_request
        self.event_bus.game_comment_callback = self._on_game_comment_request

        # Connect OS event listener signals
        self.os_event_listener.window_changed.connect(self._on_os_window_changed)
        self.os_event_listener.file_created.connect(self._on_os_file_created)
        self.os_event_listener.process_started.connect(self._on_os_process_started)
        self.os_event_listener.process_stopped.connect(self._on_os_process_stopped)
        self.os_event_listener.idle_detected.connect(self._on_os_idle)
        self.os_event_listener.schedule_tick.connect(self._on_os_schedule)
        self.os_event_listener.start()

        # Load DB gamification state
        self._load_gamification()

        # Build UI
        self._build_ui()

        # System tray
        self._setup_system_tray()

        # Periodic update
        self._update_timer = QTimer(self)
        self._update_timer.timeout.connect(self._update_status)
        self._update_timer.start(1000)

        # Periodic auto game comment (every 90s when overlay is visible)
        self._auto_comment_timer = QTimer(self)
        self._auto_comment_timer.timeout.connect(self._on_auto_comment_tick)
        self._auto_comment_timer.setInterval(90000)

        # Auto expression timer (every 5s, sync overlay expression with dominant emotion)
        self._express_timer = QTimer(self)
        self._express_timer.timeout.connect(self._on_expression_tick)
        self._express_timer.start(5000)

        # Proactive agency timer (every 5 min, AI initiates conversation)
        self._proactive_timer = QTimer(self)
        self._proactive_timer.timeout.connect(self._on_proactive_tick)
        self._proactive_timer.setInterval(300000)
        self._last_proactive_hour = -1

        # Start background trackers
        self.window_tracker.start()
        self.activity_analyzer.start()
        self.theory_of_mind.start()
        self.ritual_recognition.start()
        self.forgetting_curve.start()
        self.inner_monologue.start()

        self._apply_styles()

    def _on_auto_comment_tick(self):
        """Periodically trigger a spontaneous game comment."""
        if not self.overlay_window or not self.overlay_window.isVisible():
            return
        now = time.time()
        if now < self._comment_cooldown_until:
            logger.debug("[COOLDOWN] auto-comment skipped (%.1fs remaining)",
                         self._comment_cooldown_until - now)
            return
        self._on_game_comment_request()

    def _on_proactive_tick(self):
        """AI kadang ngomong duluan — based on drive system + inner monologue."""
        if not self.overlay_window or not self.overlay_window.isVisible():
            return
        if not self.llm_client:
            return
        now = time.time()
        if now < self._comment_cooldown_until:
            return
        if self.stack.currentIndex() == 1:
            return

        # Decay emotions, drives & personality
        self.emotion_engine.decay()
        self.drive_system.decay()
        self.personality.decay()

        # Check if drive system wants to initiate
        should, reason = self.drive_system.should_initiate()
        if not should:
            return

        # Also check inner monologue for a candidate thought
        thought = self.inner_monologue.get_share_candidate()
        if thought:
            self.drive_system.trigger("chat")

        def _proactive():
            try:
                context = self._build_proactive_context(thought)
                reply = self.llm_client.generate_chat_response(context)
                if reply and self.overlay_window:
                    self._set_cooldown(5.0)
                    self._apply_reply_expression(reply)
                    self.overlay_window.show_bubble(reply)
                    self.drive_system.trigger("chat")
            except Exception as e:
                logger.debug("[PROACTIVE] error: %s", e)

        threading.Thread(target=_proactive, daemon=True).start()

    def _build_proactive_context(self, thought: str | None = None) -> str:
        """Build context for why AI is initiating conversation."""
        hour = time.localtime().tm_hour
        facts = self.memory_manager.get_facts_context() if self.memory_manager else ""

        time_context = ""
        if hour < 6:
            time_context = "subuh, masih gelap"
        elif hour < 10:
            time_context = "pagi hari"
        elif hour < 15:
            time_context = "siang hari"
        elif hour < 18:
            time_context = "sore"
        elif hour < 22:
            time_context = "malam"
        else:
            time_context = "larut malam"

        activity = ""
        try:
            from silica_assistant.core.tracker.activity_analyzer import ActivityAnalyzer
            analyzer = ActivityAnalyzer()
            activity = analyzer.get_activity_context()
        except Exception:
            pass

        current_window = self.window_tracker.current_app if hasattr(self, 'window_tracker') else ""

        drive_info = ""
        if hasattr(self, 'drive_system'):
            drive_info = f"\nDorongan saat ini:\n{self.drive_system.summary()}"

        rel_info = ""
        if hasattr(self, 'relationship'):
            rel_rules = self.relationship.get_behavior_rules()
            if rel_rules:
                rel_info = f"\nHubungan dengan user:\n{rel_rules}"

        thought_info = ""
        if thought:
            thought_info = f"\nPikiran yang terlintas: {thought}"

        parts = [
            f"Situasi: {time_context}. User lagi di depan komputer.",
            f"Window aktif: {current_window}" if current_window else "",
            f"\nAktivitas 2 jam terakhir:\n{activity}" if activity else "",
            f"\nYang kamu ingat tentang user:\n{facts}" if facts else "",
            thought_info,
            drive_info,
            rel_info,
            "",
            "Kamu Yami. Kamu merasa pengen ngomong sesuatu ke user.",
            "Bisa nyapa, nanya kabar, ngeledek, atau ngomongin sesuatu yang kamu ingat atau lihat.",
            "Jawab WAJAR sebagai Yami — singkat, natural, sarkastik kalo pas. Maks 1 kalimat.",
        ]
        return "\n".join(p.strip() for p in parts if p)

    def _set_expression(self, state_key: str, duration_ms: int = 5000):
        if self.overlay_window:
            self.overlay_window.set_state_key(state_key)
            self._manual_express_until = time.time() + (duration_ms / 1000)
            if duration_ms > 0:
                QTimer.singleShot(duration_ms, self._reset_expression)

    def _reset_expression(self):
        self._manual_express_until = 0.0
        if self.overlay_window:
            self.overlay_window.set_state_key("relax")

    def _on_expression_tick(self):
        if not self.overlay_window or not self.overlay_window.isVisible():
            return
        if self.overlay_window._bubble_active:
            return
        if time.time() < self._manual_express_until:
            return
        if not hasattr(self, 'emotion_engine'):
            return
        e = self.emotion_engine.emotions
        threshold = 0.5
        current = self.overlay_window.state_mgr.current_state.value
        target = None
        if e.anger > threshold:
            target = "angry"
        elif e.sadness > threshold or e.fear > threshold:
            target = "sad"
        elif e.disgust > threshold:
            target = "angry"
        elif e.surprise > threshold:
            target = "surprise"
        elif e.joy > threshold:
            target = "happy"
        elif e.trust > threshold:
            target = "smile"
        else:
            if current not in ("relax", "talk", "listen"):
                target = "relax"
        if target and target != current:
            self.overlay_window.set_state_key(target)

    def _trigger_gift_expression(self):
        self._set_expression("surprise", 3000)
        QTimer.singleShot(3000, lambda: self._set_expression("happy", 5000))

    def _check_voice_emotion(self, text: str):
        """Detect emotional content in voice input and trigger all systems."""
        lower = text.lower()
        if any(w in lower for w in ["terima kasih", "makasih", "thank", "keren", "good", "bagus"]):
            self.emotion_engine.trigger("praise")
            self.drive_system.trigger("praise")
            self.relationship.trigger("praise")
            self.personality.trigger("praise")
            self._set_expression("happy")
        elif any(w in lower for w in ["bodoh", "jelek", "benci", "hate", "stupid"]):
            self.emotion_engine.trigger("insult")
            self.drive_system.trigger("insult")
            self.relationship.trigger("insult")
            self.personality.trigger("insult")
            self._set_expression("angry")
        elif any(w in lower for w in ["maaf", "sorry"]):
            self.emotion_engine.trigger("apologize")
            self.drive_system.trigger("apologize")
            self.relationship.trigger("apologize")
            self.personality.trigger("apologize")
            self._set_expression("blush")
        elif any(w in lower for w in ["tolong", "bantu", "help"]):
            self.emotion_engine.trigger("help")
            self.drive_system.trigger("help")
            self.relationship.trigger("help")
            self.personality.trigger("help")
            self._set_expression("smile")
        elif any(w in lower for w in ["gift", "hadiah", "kado"]):
            self.emotion_engine.trigger("gift")
            self.drive_system.trigger("gift")
            self.relationship.trigger("gift")
            self.personality.trigger("gift")
            self._trigger_gift_expression()
        elif any(w in lower for w in ["pergi", "tinggal", "cabut"]):
            self.emotion_engine.trigger("ignore")
            self.drive_system.trigger("ignore")
            self.relationship.trigger("ignore")
            self.personality.trigger("ignore")
            self._set_expression("sad")

    def _init_llm(self):
        try:
            from silica_assistant.core.llm.llm_client import LlmClient
            self.llm_client = LlmClient(
                config=self.config, memory_manager=self.memory_manager,
                mood_manager=self.mood_manager, emotion_engine=self.emotion_engine,
                episodic_memory=self.episodic_memory,
                relationship=self.relationship, drive_system=self.drive_system,
                theory_of_mind=self.theory_of_mind,
                ritual_recognition=self.ritual_recognition,
                personality=self.personality,
                narrative=self.narrative,
            )
            self.command_manager.llm_client = self.llm_client
            self.memory_manager.set_llm_call_fn(self.llm_client.chat)
        except Exception as e:
            logger.warning(f"LLM init skipped: {e}")

    def _load_gamification(self):
        try:
            from silica_assistant.database import load_gamification, load_achievements
            data = load_gamification()
            if data:
                self.mood_manager.level = data.get("level", 1)
                self.mood_manager.xp = data.get("xp", 0)
                self.mood_manager.affinity = data.get("affinity", 50)
                self.mood_manager.stamina = data.get("stamina", 1.0)
                self.mood_manager.mood = data.get("mood", 0.5)
            achievements = load_achievements()
            if achievements:
                self.mood_manager.achievements = achievements
        except Exception as e:
            logger.warning(f"Could not load gamification: {e}")

    def _save_gamification(self):
        try:
            from silica_assistant.database import save_gamification
            m = self.mood_manager
            last_active = str(m.last_active_date) if m.last_active_date else None
            save_gamification(m.level, m.xp, m.affinity, m.stamina, m.mood, m.daily_streak, last_active)
        except Exception as e:
            logger.warning(f"Could not save gamification: {e}")

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(60)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(4, 8, 4, 8)
        sidebar_layout.setSpacing(4)

        self.nav_btn_home = self._nav_button("Hm", "Home")
        self.nav_btn_chat = self._nav_button("Ch", "Chat")
        self.nav_btn_profile = self._nav_button("Pr", "Profile")
        self.nav_btn_settings = self._nav_button("St", "Settings")
        self.nav_btn_guide = self._nav_button("Gd", "Guide")
        self.nav_btn_face = self._nav_button("Ex", "Expressions")
        self.nav_btn_mic = self._nav_button("Mc", "Phone Mic")

        sidebar_layout.addWidget(self.nav_btn_home)
        sidebar_layout.addWidget(self.nav_btn_chat)
        sidebar_layout.addWidget(self.nav_btn_profile)
        sidebar_layout.addWidget(self.nav_btn_settings)
        sidebar_layout.addWidget(self.nav_btn_guide)
        sidebar_layout.addWidget(self.nav_btn_face)
        sidebar_layout.addWidget(self.nav_btn_mic)
        sidebar_layout.addStretch()

        # Stacked widget for pages
        self.stack = QStackedWidget()

        # Create pages
        from silica_assistant.ui.home_screen import HomeScreen
        self.home_screen = HomeScreen(self)
        self.chat_screen = ChatScreen(self)
        self.profile_screen = ProfileScreen(self)
        self.settings_screen = SettingsScreen(self)
        self.guide_screen = GuideScreen(self)
        self.face_screen = FaceScreen(self)
        self.phone_mic_screen = PhoneMicScreen(self)

        self.stack.addWidget(self.home_screen)      # 0
        self.stack.addWidget(self.chat_screen)       # 1
        self.stack.addWidget(self.profile_screen)    # 2
        self.stack.addWidget(self.settings_screen)   # 3
        self.stack.addWidget(self.guide_screen)      # 4
        self.stack.addWidget(self.face_screen)       # 5
        self.stack.addWidget(self.phone_mic_screen)  # 6

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack, 1)

        self._nav_to(0)
        self.nav_btn_home.setProperty("active", True)
        self.nav_btn_home.style().unpolish(self.nav_btn_home)
        self.nav_btn_home.style().polish(self.nav_btn_home)

    def _nav_button(self, icon_text: str, tooltip: str) -> QPushButton:
        btn = QPushButton(icon_text)
        btn.setToolTip(tooltip)
        btn.setFixedSize(48, 48)
        btn.setObjectName("navButton")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: self._on_nav_click(btn))
        return btn

    def _on_nav_click(self, btn: QPushButton):
        mapping = {
            self.nav_btn_home: 0,
            self.nav_btn_chat: 1,
            self.nav_btn_profile: 2,
            self.nav_btn_settings: 3,
            self.nav_btn_guide: 4,
            self.nav_btn_face: 5,
            self.nav_btn_mic: 6,
        }
        idx = mapping.get(btn, 0)
        self._nav_to(idx)

    def _nav_to(self, idx: int):
        for b in [self.nav_btn_home, self.nav_btn_chat,
                  self.nav_btn_profile, self.nav_btn_settings, self.nav_btn_guide, self.nav_btn_face, self.nav_btn_mic]:
            b.setProperty("active", False)
            b.style().unpolish(b)
            b.style().polish(b)
        mapping = {0: self.nav_btn_home, 1: self.nav_btn_chat, 2: self.nav_btn_profile,
                   3: self.nav_btn_settings, 4: self.nav_btn_guide, 5: self.nav_btn_face, 6: self.nav_btn_mic}
        if idx in mapping:
            mapping[idx].setProperty("active", True)
            mapping[idx].style().unpolish(mapping[idx])
            mapping[idx].style().polish(mapping[idx])
        self.stack.setCurrentIndex(idx)

    def _navigate_to(self, screen: str):
        mapping = {"home": 0, "chat": 1, "profile": 2, "settings": 3, "guide": 4, "face": 5, "expressions": 5, "mic": 6, "phonemic": 6}
        idx = mapping.get(screen.lower(), 0)
        self._nav_to(idx)

    def _on_bubble_event(self, message: str):
        self.signals.bubble.emit(message)

    def _start_listener(self):
        self.listener.wake_word = self.config.get("assistant_name", "Silica")
        self._set_expression("listen", 0)
        self.listener.start(
            on_command=self._on_wake_command,
            on_error=self._on_wake_error,
        )

    def _stop_listener(self):
        self.listener.stop()

    def toggle_listener(self, enable: bool):
        if enable:
            self._start_listener()
        else:
            self._stop_listener()

    def start_phone_mic(self, port: int = 8765):
        self.phone_mic.start(port=port)
        self.config["phone_mic_enabled"] = True
        self.config["phone_mic_port"] = port
        logger.info(f"Phone mic started on port {port}")

    def stop_phone_mic(self):
        self.phone_mic.stop()
        self.config["phone_mic_enabled"] = False
        logger.info("Phone mic stopped")

    @Slot()
    def _on_screen_capture_request(self):
        """Handle screen_info command: capture screen -> LLM -> bubble."""
        threading.Thread(target=self._do_screen_comment, daemon=True).start()

    @Slot(str)
    def _on_game_comment_request(self, context: str = ""):
        """Handle game_comment command: capture screen -> LLM -> bubble."""
        threading.Thread(target=self._do_game_comment, args=(context,), daemon=True).start()

    def _apply_reply_expression(self, text: str):
        trigger = self._detect_reply_tone(text)
        expr = "talk" if trigger == "neutral" else trigger
        self.overlay_window.set_state_key(expr)

    def _detect_reply_tone(self, text: str) -> str:
        import re
        lower = text.lower()

        patterns = {
            "blush": [
                r"\b(imut|lucu|gemas|manis)\w*\b",
                r"\b(malu|minder|grogi|rikuh|sungkan|pemalu)\w*\b",
                r"\b(sayang|sayank|cinta|cinte|love|luv)\b",
                r"\b(peluk|cium|dekap|gendong)\w*\b",
                r"\b(bae|bubu|baebae)\b",
                r"\bsuami\b", r"\bistri\b", r"\bpacarku\b",
                r"\bmaumu?\b", r"\bplease\b", r"\bplis\b",
                r"\bkak\b", r"\bdek\b", r"\bade?\b",
                r"\behehe\b", r"\bhehe\b", r"\bhehehe\b",
                r"\bbenci\w*\s*aku\b",
                r"\bnakal\b",
                r"\bpelan[\-\s]pelan\b",
                r"\bbikin\s+(gemas|lucu|iba|sayang)\b",
                r"\baku\s+suka\b", r"\bg?ak? suka\b",
                r"\bkangen\w*\b",
                r"\bimut\w*\s*(banget|sekali|bet)\b",
            ],
            "sad": [
                r"\bmaaf\w*\b", r"\bsorry\b", r"\bsori\b",
                r"\b(gagal|gagall)\b", r"\berror\b", r"\bfail\b", r"\bbug\b",
                r"\bsedih\b", r"\bkecewa\b", r"\bhiks?\b", r"\bhuft?\b",
                r"\bhadeh\b", r"\bnyesel\b", r"\bmenyesal\b",
                r"\bpayah\b", r"\blemah\b", r"\b(ga?|ngg?)bisa\b",
                r"\b(kok|knp|kenapa)\s+(gitu|begitu)\b",
                r"\b(tinggal|pergi|jauh|ditinggal)\w*\b",
                r"\baku\s+(sedih|kecewa|sakit hati)\b",
                r"\bsakit\s*hati\b",
                r"\b(kesepian|sendirian|sepi)\b",
                r"\b(lelah|cape[ek]|letih)\b",
                r"\bhuh[\.\s]",
                r"\b:\'\(|:\(|;\(|;n;|t\(t\b",
                r"\b(menangis|nangis|ngambek)\b",
                r"\bgagal\s+(terus|lagi|mulai)\b",
            ],
            "angry": [
                r"\b(brengsek|bangsat|keparat|mampus)\b",
                r"\b(tolol|bodoh|bego|dongo|idiot)\b",
                r"\b(anjing|anjir|anying|babi)\b",
                r"\b(kesal|sebal|jengkel|geram|gemas)\b",
                r"\bmarah\b", r"\bngamuk\b",
                r"\b(ngawur|sembarangan|asalan)\b",
                r"\bsial\b", r"\bsialan\b",
                r"\bnajis\b", r"\btai\b",
                r"\b(cukimai|kampret|kentu)\b",
                r"\bg?ak? (terima|suka|betah)\b",
                r"\bpergi\s+(sana|aja|situ)\b",
                r"\b(diam|diem|bisu)\b",
                r"\btutup\s+mulut\b",
                r"\b(berisik|ribut|ramai)\b",
                r"\bbikin\s+(marah|kesal|sebal)\b",
            ],
            "smile": [
                r"\b(tentu|past[ie])\b",
                r"\b(mudah|gampang|enteng|sepele)\b",
                r"\b(pintar|cerdas|jenius|brilian)\b",
                r"\b(hebat|keren|mantap|mantu[pl])\b",
                r"\bsiapa\s+dulu\b",
                r"\b(tuh|nih|nah|itu|ini)\s+(kan|dia|tuh)\b",
                r"\bkan\s+(sudah|udah|uda)\b",
                r"\bmasa\s+sih\b", r"\biya\s+dong\b",
                r"\b(tau|tahu)\b",
                r"\b(cepet|cepat|gesit|lincah)\b",
                r"\bgampang\s+(banget|aja|kok)\b",
                r"\bmudah\s+(aja|kok|saja)\b",
                r"\btentu\s+(aja|saja|dong|sih)\b",
                r"\b(lihat|lihatlah|lihatkan|lihatin)\b",
                r"\b(aja|saja|doang)\s+(begitu|gitu)\b",
                r"\bg?ak? (sangka|nyangka|duga)\b",
            ],
            "surprise": [
                r"\b(astaga|astagfirullah|astaghfirullah)\b",
                r"\b(wow|waah|waaw|waw)\b",
                r"\b(serius|seriusan|sungguh|benarkah)\b",
                r"\b(eh|loh|lho|oh|ohh|ooh)\b",
                r"\b(allahu?akbar|subhanallah|masyaallah)\b",
                r"\b(gila|buset|anjir|wih|wadidaw|wuid|cihuy)\b",
                r"\b(g?ak? salah|g?ak? percaya|g?ak? nyangka)\b",
                r"\b(kaget|terkejut|terperanjat|melongo)\b",
                r"\b(beneran|sungguhan|seriusan)\b",
                r"\b(masa|masak)\s+(sih|gitu|begitu)\b",
                r"\?\s*(serius|sungguh|bener|betul)\b",
                r"\bkoq?\s+?(bisa|gitu)\b",
            ],
            "happy": [
                r"\b(hore|ye?[ae]?y|yay|yey)\b",
                r"\b(ma?nt[uo][pl]?|mantab)\b",
                r"\b(as[yi]k|asyik|asikk)\b",
                r"\bseru\b", r"\bfun\b",
                r"\b(oke|ok|okey|okay|okelah)\b",
                r"\bsiap\b", r"\b(g[ao]skeun|gas)\b",
                r"\blanjut\b", r"\blanjutkan\b",
                r"\b(semangat|semangad|semnagat)\b",
                r"\b(bangga|bangge)\b",
                r"\b(senang|seneng|suka)\b",
                r"\b(asik|asyikk|asyiiik)\b",
                r"\bbagus\b", r"\bkeren\b",
                r"\bsip\b", r"\bgass\b",
                r"\b(berhasil|sukses|jadi)\b",
                r"\b(hepi|happy|bahagia|senang)\b",
            ],
        }

        scores = {emotion: 0 for emotion in patterns}
        for emotion, pats in patterns.items():
            for p in pats:
                if re.search(p, lower):
                    scores[emotion] += 1

        code_pats = [
            r"```",
            r"\b(def|function|import|class|const|let|var|return|if|for|while)\b",
            r"\b(npm|pip|git|yarn|pnpm|bun)\b",
            r"\bprint\(|echo\b|console\.log\b|printf?\b",
            r"\b\d+\s*[=+\-*/%<>!]=?\s*\d+",
            r"\bstruct\b|\benum\b|\binterface\b|\btype\b|\btrait\b",
            r"\b(try|catch|throw|finally|raise|except)\b",
            r"\b(import|from|require|include|using)\s+",
        ]
        code_score = sum(1 for p in code_pats if re.search(p, lower))

        if code_score >= 2:
            return "blush"
        if code_score == 1:
            scores["smile"] += 1

        best = max(scores, key=scores.get)
        return "neutral" if scores[best] == 0 else best

    def _set_cooldown(self, seconds: float = 5.0):
        """Block auto-comments and overlay output for N seconds."""
        self._comment_cooldown_until = time.time() + seconds

    def _shorten(self, text: str, max_chars: int = 200) -> str:
        if len(text) <= max_chars:
            return text
        return text[:max_chars].rsplit(' ', 1)[0] + '...'

    def _strip_markdown(self, text: str) -> str:
        """Strip *bold* markdown from LLM output. Bubble is already bold+colored."""
        import re
        return re.sub(r'\*([^*]+)\*', r'\1', text)

    def _limit_kaomoji(self, text: str) -> str:
        """Limit kaomoji to max 1 per output. Remove extras."""
        import re
        kaomoji_pattern = re.compile(
            r'[\(（][^)\)（）]{0,8}[)）]'
            r'|[╯╰┳┻━┯┯├┤┘┌┐└raquo«〈〉】「」【〔〕〈〉《》〈〉〈〉]'
            r'|[¯\\]/[_¯\\]'
            r'|[◕‿◕◠◡╥tearDown∩∪≈∴∵]'
            r'|(?:[oxX0OПп][._-]?[)(\[\]{}]|[)(\[\]{}][._-]?[oxX0OПп])'
            r'|(?:>|<|;|=)-*(?:D|d|P|p|/|\\|_|O|o|0)'
            r'|(?:XD|xD|XD|Pp|PP|TT|DD)'
            r'|\b[.][_.,]{2,}\b'
        )
        matches = list(kaomoji_pattern.finditer(text))
        if len(matches) <= 1:
            return text
        result = text
        for m in reversed(matches[1:]):
            result = result[:m.start()] + result[m.end():]
        return result.strip()

    def _on_bubble(self, message: str):
        """Handle bubble message from signal."""
        self.home_screen.add_bubble(message)
        self.sound_manager.play("pop")
        self._set_cooldown(5.0)

    def _parse_and_move_overlay(self, text: str) -> tuple[str, bool]:
        """Parse #POS: or #XY: tag from text, move overlay to position.
        Returns: (clean_text, moved)
        """
        if not text or not self.overlay_window:
            return text, False
        if "#POS:" in text:
            try:
                pos_part, clean = text.split("|", 1)
                pos_str = pos_part.replace("#POS:", "").strip().lower()
                clean = clean.strip()
                if not clean:
                    return text, False
                self._move_overlay_to_position(pos_str)
                return clean, True
            except Exception:
                return text, False
        if "#XY:" in text:
            try:
                coord_part, clean = text.split("|", 1)
                coord_str = coord_part.replace("#XY:", "").strip()
                clean = clean.strip()
                if not clean:
                    return text, False
                parts = coord_str.split(",")
                if len(parts) == 2:
                    x_pct = float(parts[0].strip()) / 100.0
                    y_pct = float(parts[1].strip()) / 100.0
                    x_pct = max(0.0, min(1.0, x_pct))
                    y_pct = max(0.0, min(1.0, y_pct))
                    self.overlay_window.move_to_coordinate(x_pct, y_pct)
                    return clean, True
            except Exception:
                return text, False
        return text, False

    def _move_overlay_to_position(self, pos_str: str):
        """Move overlay to screen position based on position string."""
        if not self.overlay_window:
            return
        # Screen dimensions
        screen = QApplication.primaryScreen().geometry()
        sw, sh = screen.width(), screen.height()
        ow, oh = self.overlay_window.width(), self.overlay_window.height()
        
        # Position mapping (normalized 0-1)
        pos_map = {
            "kiri": (0.05, 0.5),
            "kanan": (0.85, 0.5),
            "tengah": (0.5, 0.5),
            "atas": (0.5, 0.1),
            "bawah": (0.5, 0.8),
            "kiri atas": (0.05, 0.1),
            "kanan atas": (0.85, 0.1),
            "kiri bawah": (0.05, 0.8),
            "kanan bawah": (0.85, 0.8),
        }
        
        # Find best match
        best = None
        for key, (nx, ny) in pos_map.items():
            if key in pos_str:
                best = (nx, ny)
                break
        
        if best:
            nx, ny = best
            x = int(nx * (sw - ow))
            y = int(ny * (sh - oh))
            self.overlay_window.move_overlay(x, y)

    def _on_overlay_bubble(self, text: str):
        text = self._strip_markdown(text)
        text = self._shorten(text)
        text = self._limit_kaomoji(text)
        if not self.overlay_window:
            self._toggle_overlay(True)
        if self.overlay_window:
            self.overlay_window.show()
            clean_text, moved = self._parse_and_move_overlay(text)
            self._apply_reply_expression(clean_text)
            self.overlay_window.show_bubble(clean_text)
            self._set_cooldown(5.0)
        else:
            self.signals.bubble.emit(text)

    def _on_overlay_bubble_styled(self, text: str, style: str):
        text = self._strip_markdown(text)
        text = self._shorten(text)
        text = self._limit_kaomoji(text)
        if not self.overlay_window:
            self._toggle_overlay(True)
        if self.overlay_window:
            self.overlay_window.show()
            clean_text, moved = self._parse_and_move_overlay(text)
            self._apply_reply_expression(clean_text)
            self.overlay_window.show_bubble(clean_text, style=style)
            self._set_cooldown(5.0)
        else:
            self.signals.bubble.emit(text)

    def _should_refuse(self, text: str) -> str | None:
        """Check if Yami should refuse based on emotional state + relationship + drives."""
        command_keywords = ["buka", "matikan", "stop", "jalan", "tutup", "bantu", "kerjakan"]
        if not any(kw in text.lower() for kw in command_keywords):
            return None

        if hasattr(self, 'relationship') and self.relationship.trust < 25:
            return "Hmph. Lagi males. (\u30fc\u03c9\u30fc)"

        if hasattr(self, 'emotion_engine'):
            anger = self.emotion_engine.emotions.anger
            disgust = self.emotion_engine.emotions.disgust
            if anger > 0.6:
                return "Jangan suruh-suruh. Aku bukan pembantumu. (\u256f\u00b0\u25a1\u00b0\uff09\u256f"
            if disgust > 0.5:
                return "Ew, no. (\uff9f\u0414\uff9f)"

        if hasattr(self, 'drive_system') and self.drive_system.drives.get("autonomy", 0) > 70:
            return "Aku mau diem dulu. Jangan ganggu. (\u0ca0\u76ca\u0ca0)"

        return None

    def _on_voice_result(self, text: str):
        self.home_screen.add_bubble(f"> {text}")
        self._set_cooldown(5.0)

        # Check if Yami should refuse
        refusal = self._should_refuse(text)
        if refusal:
            if self.overlay_window:
                self.overlay_window.show_bubble(refusal)
            self.drive_system.trigger("refuse")
            self.relationship.trigger("refuse")
            self.emotion_engine.trigger("conflict")
            self.personality.trigger("refuse")
            self._set_expression("angry")
            save_episode("conflict", "Yami menolak", f"Menolak perintah: {text[:50]}", -0.3)
            return

        self.command_manager.execute(text, from_voice=True)
        # Extract facts from voice input
        if self.llm_client and self.memory_manager:
            threading.Thread(target=self.memory_manager.extract_facts, args=(text,), daemon=True).start()
        self.emotion_engine.trigger("chat")
        self.drive_system.trigger("chat")
        self.relationship.trigger("chat")
        self.personality.trigger("chat")
        self._check_voice_emotion(text)

    def _do_screen_comment(self):
        """Take screenshot and ask LLM to describe it (screen_info command)."""
        if self._screenshot_busy:
            logger.debug("[TIER] screen_comment skipped: busy")
            return
        self._screenshot_busy = True
        try:
            now = time.time()
            if now < self._comment_cooldown_until:
                logger.debug("[COOLDOWN] screen_comment skipped (%.1fs remaining)",
                             self._comment_cooldown_until - now)
                return
            logger.info("[TIER-1] screen_comment: mencoba screenshot + LLM vision")
            if not self.llm_client:
                logger.warning("[TIER-1] gagal: LLM tidak tersedia")
                self.signals.bubble.emit("AI tidak tersedia")
                return
            b64 = ScreenCaptureService.capture_to_base64()
            if not b64:
                logger.warning("[TIER-1] gagal: screenshot null")
                self.signals.bubble.emit("Gagal mengambil screenshot")
                return

            # Show thinking + stream
            if self.overlay_window:
                self.overlay_window.show_bubble("Mmm...")
                QApplication.processEvents()

            # Try direct Gemini API first (faster, no proxy)
            reply = None
            if self.llm_client.config.get("gemini_api_key"):
                reply = self.llm_client.generate_screen_comment_direct("", b64)
            
            # Fallback to regular method if direct fails or no API key
            if not reply:
                reply = self.llm_client.generate_screen_comment(
                    "Desktop", "", image_base64=b64
                )
            if reply:
                logger.info("[TIER-1] berhasil: %s", reply[:80])
                self.signals.bubble.emit(reply)
                if self.overlay_window:
                    clean_reply, moved = self._parse_and_move_overlay(reply)
                    self._apply_reply_expression(clean_reply)
                    self.overlay_window.finalize_stream(clean_reply)
                else:
                    self.signals.overlay_bubble.emit(reply)
            else:
                logger.warning("[TIER-1] gagal: LLM return None (cookies mungkin expired?)")
                self.signals.bubble.emit("Maaf, tidak bisa mendeskripsikan layar.")
        except Exception as e:
            logger.error("[TIER-1] exception: %s", e)
        finally:
            self._screenshot_busy = False

    def _do_game_comment(self, context: str = ""):
        """Take screenshot and ask LLM for a spontaneous game comment."""
        if self._screenshot_busy:
            logger.debug("[TIER] game_comment skipped: busy")
            return
        now = time.time()
        if now < self._comment_cooldown_until:
            logger.debug("[COOLDOWN] game_comment skipped (%.1fs remaining)",
                         self._comment_cooldown_until - now)
            return
        self._screenshot_busy = True
        try:
            logger.info("[TIER-1] game_comment: mencoba screenshot + LLM vision")
            if not self.llm_client:
                logger.warning("[TIER-1] gagal: LLM tidak tersedia")
                return
            b64 = ScreenCaptureService.capture_to_base64()
            if not b64:
                logger.warning("[TIER-1] gagal: screenshot null")
                return

            if self.overlay_window:
                self.signals.overlay_bubble.emit("Mmm...")

            win_info = get_active_window_info()
            game = known_game(win_info["app_class"], win_info["title"])
            ctx = f"Game: {game}" if game else f"Window: {win_info['title']}"
            logger.debug("[TIER-1] window: %s | game: %s", win_info['title'], game)
            if context:
                ctx += f" | User: {context}"
            
            reply = self.llm_client.generate_game_comment(ctx, image_base64=b64)
            
            if reply:
                logger.info("[TIER-1] berhasil: %s", reply[:80])
                self.signals.overlay_bubble.emit(reply)
            else:
                logger.warning("[TIER-1] gagal: LLM return None (cookies mungkin expired?)")
                self._fallback_text_comment(win_info, context)
        except Exception as e:
            logger.error("[TIER-1] exception: %s", e)
            self._fallback_text_comment(get_active_window_info(), context)
        finally:
            self._screenshot_busy = False

    def _fallback_text_comment(self, win_info: dict | None = None, context: str = ""):
        """Fallback Tier-2: text-only comment tanpa screenshot (lebih cepat)."""
        if not self.llm_client:
            return
        if not win_info:
            win_info = get_active_window_info()
        game = known_game(win_info["app_class"], win_info["title"])
        ctx = f"Game: {game}" if game else f"Window: {win_info['title']}"
        if context:
            ctx += f" | User: {context}"
        logger.info("[TIER-2] fallback: text-only comment untuk %s", ctx)
        reply = self.llm_client.generate_game_comment(ctx, image_base64=None)
        if reply:
            logger.info("[TIER-2] berhasil: %s", reply[:80])
            self.signals.overlay_bubble.emit(reply)
        else:
            logger.warning("[TIER-2] gagal juga: LLM return None")

    def _on_wake_command(self, command: str, raw_text: str):
        if command:
            self.signals.voice_result.emit(raw_text)
        else:
            self.signals.overlay_bubble.emit("Mm?")

    def _on_wake_error(self, error: str):
        logger.warning(f"Wake word listener error: {error}")

    def _on_awareness_object_found(self, obj: dict):
        """Handle interesting object found by awareness service."""
        if not self.overlay_window or not self.overlay_window.isVisible():
            return
        name = obj.get("name", "unknown")
        score = obj.get("interest_score", 0)
        logger.info("[AWARENESS] Object found: %s (score=%.2f)", name, score)
        self.drive_system.trigger("interesting_object", intensity=score)
        x_pct = obj.get("cx", 0.5)
        y_pct = obj.get("cy", 0.5) - 0.1
        y_pct = max(0.0, min(0.9, y_pct))
        self.overlay_window.move_to_coordinate(x_pct, y_pct)

    def _on_awareness_commentary(self, context_text: str, obj: dict):
        """Generate and display awareness commentary."""
        if not self.overlay_window or not self.overlay_window.isVisible():
            return
        now = time.time()
        if now < self._comment_cooldown_until:
            return
        if not self.llm_client:
            return
        def _generate():
            try:
                if self.overlay_window:
                    self.overlay_window.show_thinking("Mmm...", style="thinking")
                reply = self.llm_client.generate_awareness_comment(context_text)
                if reply:
                    self.drive_system.trigger("memory_recall" if obj.get("is_known") else "scene_change")
                    self.signals.overlay_bubble_styled.emit(reply, "awareness")
            except Exception as e:
                logger.error("[AWARENESS] Commentary error: %s", e)
        threading.Thread(target=_generate, daemon=True).start()

    def play_sound(self, name: str):
        self.sound_manager.play(name)

    def _toggle_overlay(self, show: bool):
        if show:
            if not self.overlay_window:
                self.overlay_window = OverlayWindow(self)
                self.overlay_window.show()
            else:
                self.overlay_window.show()
            self._auto_comment_timer.start()
            self.awareness_service.start()
        else:
            if self.overlay_window:
                self.overlay_window.hide()
            self._auto_comment_timer.stop()
            self.awareness_service.stop()
            self._stop_listener()

    def _get_overlay_service(self):
        class OverlayServiceStub:
            def __init__(self, parent):
                self.parent = parent
            def start(self):
                self.parent.signals.overlay_state.emit(True)
            def stop(self):
                self.parent.signals.overlay_state.emit(False)
        return OverlayServiceStub(self)

    def _setup_system_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setToolTip("Silica Assistant")
        icon_path = Path(__file__).parent.parent / "assets" / "icongamemode.png"
        if icon_path.exists():
            self.tray_icon.setIcon(QIcon(str(icon_path)))
        tray_menu = QMenu()
        show_action = tray_menu.addAction("Show Window")
        show_action.triggered.connect(self.show)
        toggle_overlay = tray_menu.addAction("Toggle Waifu")
        toggle_overlay.triggered.connect(lambda: self.signals.overlay_state.emit(
            self.overlay_window is None or not self.overlay_window.isVisible()
        ))
        tray_menu.addSeparator()
        quit_action = tray_menu.addAction("Quit")
        quit_action.triggered.connect(QApplication.quit)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(lambda reason: self.show() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray_icon.show()

    def _update_status(self):
        if not hasattr(self, '_last_save_time'):
            self._last_save_time = 0
        now = time.time()
        if now - self._last_save_time < 30:
            return
        self._last_save_time = now
        self._save_gamification()

    def _apply_styles(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #0d0015;
                color: #f0e6d0;
            }
            #sidebar {
                background-color: #1a0a2e;
                border-right: 1px solid #DAA520;
            }
            #navButton {
                background-color: transparent;
                border: none;
                border-radius: 8px;
                font-size: 20px;
                padding: 4px;
            }
            #navButton:hover {
                background-color: #2d1b4e;
            }
            #navButton[active="true"] {
                background-color: #DAA520;
            }
            QPushButton {
                background-color: #2d1b4e;
                color: #f0e6d0;
                border: 1px solid #DAA520;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #DAA520;
                color: #0d0015;
            }
            QPushButton:pressed {
                background-color: #FFD700;
                color: #0d0015;
            }
            QLineEdit, QTextEdit, QPlainTextEdit {
                background-color: #1a0a2e;
                color: #f0e6d0;
                border: 1px solid #DAA520;
                border-radius: 6px;
                padding: 8px;
                font-size: 13px;
            }
            QListWidget {
                background-color: #1a0a2e;
                color: #f0e6d0;
                border: 1px solid #DAA520;
                border-radius: 6px;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #2d1b4e;
            }
            QListWidget::item:selected {
                background-color: #DAA520;
                color: #0d0015;
            }
            QScrollBar:vertical {
                background: #1a0a2e;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #DAA520;
                border-radius: 4px;
                min-height: 30px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

    def closeEvent(self, event):
        self._save_gamification()
        self.listener.stop()
        self.phone_mic.stop()
        self.window_tracker.stop()
        self.activity_analyzer.stop()
        self.theory_of_mind.stop()
        self.ritual_recognition.stop()
        self.forgetting_curve.stop()
        self.inner_monologue.stop()
        self.os_event_listener.stop()
        self._idle_activity_timer.stop()
        if self.overlay_window:
            self.overlay_window.close()
        event.accept()

    # ── System Control + Automation ──

    def _safe_bubble(self, msg: str):
        """Send bubble message safely."""
        if self.overlay_window and self.overlay_window.isVisible():
            self.overlay_window.show_bubble(msg)
        elif self.event_bus:
            self.event_bus.bubble(msg)

    def _safe_bubble_styled(self, msg: str, style: str):
        """Send styled bubble message safely."""
        if self.overlay_window and self.overlay_window.isVisible():
            self.overlay_window.show_bubble(msg, style=style)

    def _on_automation_command(self, text: str) -> bool:
        """Try to match automation. Returns True if matched."""
        if self.automation_engine.config.match(text):
            def run_auto():
                start = time.time()
                self.automation_engine.match_and_execute(text)
                elapsed = int((time.time() - start) * 1000)
                matched = self.automation_engine.config.match(text)
                name = matched.get("name", "unknown") if matched else "unknown"
                from silica_assistant.database import log_automation
                log_automation(name, "success", len(matched.get("steps", [])) if matched else 0, elapsed)
            threading.Thread(target=run_auto, daemon=True).start()
            return True
        return False

    # ── OS Event Handlers ──

    def _on_os_window_changed(self, old_title: str, new_title: str):
        """React to window focus change."""
        self.habit_tracker.track_app_usage(new_title)
        self.proactive_engine.on_window_changed(old_title, new_title)
        self.drive_system.trigger("scene_change")

    def _on_os_file_created(self, filepath: str):
        """React to file download."""
        import os
        filename = os.path.basename(filepath)
        self.proactive_engine.on_file_downloaded(filepath)

    def _on_os_process_started(self, process_name: str):
        self.proactive_engine.on_process_started(process_name)

    def _on_os_process_stopped(self, process_name: str):
        self.proactive_engine.on_process_stopped(process_name)

    def _on_os_idle(self, idle_seconds: int):
        """React to user being idle."""
        self.proactive_engine.on_idle(idle_seconds)

    def _on_os_schedule(self, period: str):
        self.proactive_engine.on_schedule_tick(period)

    def _on_idle_activity_tick(self):
        """Periodic tick for idle activities."""
        if not self.overlay_window or not self.overlay_window.isVisible():
            return
        idle_secs = self.os_event_listener.get_idle_seconds()
        if idle_secs >= 120:
            self.idle_activities.on_idle_tick(idle_secs)

    # ── Command Manager Integration ──

    def execute_command_with_automation(self, text: str):
        """Execute a command, trying automation first."""
        if self._on_automation_command(text):
            return
        if self.command_manager:
            self.command_manager.execute(text)

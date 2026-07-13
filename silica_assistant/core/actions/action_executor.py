"""
ActionExecutor - Executes Action objects in the desktop environment.
Ported from Kotlin com.silica.assistant.core.action.ActionExecutor

Desktop implementations replace Android-specific APIs (intents, overlays,
accessibility services) with platform-appropriate equivalents.
"""

import threading
import webbrowser
import subprocess
import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING

from silica_assistant.core.actions.action import (
    OpenSpotify, OpenYoutube, OpenBrowser, OpenSettings, OpenApp,
    StartOverlay, StopOverlay,
    VolumeUp, VolumeDown, MuteVolume, MaxVolume,
    BrightnessUp, BrightnessDown, BrightnessMax, BrightnessMin,
    MediaPlayPause, MediaNext, MediaPrevious,

    Chat, AiTaskTyping, AiTask,
    OpenDebug,
    GameMode, StopGameMode, SetGameModeApp, ClearGameModeApp,
    ScreenInfo, GameComment,
    ClickCoordinate, ClickRegion, SwipeGesture, SwipeDirection, LongPress,
    TypeText, TypeInto,
    WaitForText,
    Macro,
    ClickElement, ScrollDown, ScrollUp, GoBack,
    Unknown,
)
from silica_assistant.core.system.system_controller import SystemController

logger = logging.getLogger(__name__)

REGION_MAP = {
    "kiri atas": (0.25, 0.25), "kiri bawah": (0.25, 0.75),
    "kanan atas": (0.75, 0.25), "kanan bawah": (0.75, 0.75),
    "tengah": (0.5, 0.5), "tengah atas": (0.5, 0.25),
    "tengah bawah": (0.5, 0.75), "kiri tengah": (0.25, 0.5),
    "kanan tengah": (0.75, 0.5),
    "pojok kiri": (0.1, 0.1), "pojok kanan": (0.9, 0.1),
    "kiri": (0.25, 0.5), "kanan": (0.75, 0.5),
    "atas": (0.5, 0.25), "bawah": (0.5, 0.75),
}


class ActionExecutor:
    """Executes actions in the desktop environment."""

    def __init__(self, event_bus=None, mood_manager=None,
                 game_mode_manager=None, overlay_service=None,
                 screen_capture=None, accessibility_service=None,
                 system_controller=None):
        self.event_bus = event_bus
        self.mood_manager = mood_manager
        self.game_mode_manager = game_mode_manager
        self.overlay_service = overlay_service
        self.screen_capture = screen_capture
        self.accessibility_service = accessibility_service
        self.sys = system_controller or SystemController()

    def _bubble(self, message: str):
        """Send a bubble/speech message through the event bus."""
        if self.event_bus and hasattr(self.event_bus, 'on_bubble'):
            self.event_bus.on_bubble(message)
        logger.info(f"[Bubble] {message}")

    def _navigate(self, screen: str):
        """Navigate to a screen through the event bus."""
        if self.event_bus and hasattr(self.event_bus, 'navigate_screen'):
            self.event_bus.navigate_screen = screen

    def _safe_screen_capture(self):
        """Safely invoke screen capture callback if available."""
        if self.event_bus and hasattr(self.event_bus, 'screen_capture_callback') and self.event_bus.screen_capture_callback:
            self.event_bus.screen_capture_callback()

    def _safe_game_comment(self, context: str):
        """Safely invoke game comment callback if available."""
        if self.event_bus and hasattr(self.event_bus, 'game_comment_callback') and self.event_bus.game_comment_callback:
            self.event_bus.game_comment_callback(context)

    def execute(self, action):
        """Execute an action."""
        # ── App Launchers ──
        if isinstance(action, OpenSpotify):
            self._launch_app("spotify")
        elif isinstance(action, OpenYoutube):
            webbrowser.open("https://www.youtube.com")
            self._bubble("Opening YouTube")
        elif isinstance(action, OpenBrowser):
            webbrowser.open("https://google.com")
            self._bubble("Opening Browser")
        elif isinstance(action, OpenSettings):
            self.sys.launch_app("gnome-control-center")
            self._bubble("Opening Settings")
        elif isinstance(action, OpenApp):
            self._bubble("App apa yang ingin dibuka?")

        # ── Overlay ──
        elif isinstance(action, StartOverlay):
            if self.overlay_service:
                self.overlay_service.start()
                self._bubble("Waifu activated! (^-^)")
            else:
                self._bubble("Overlay service not available")
        elif isinstance(action, StopOverlay):
            if self.overlay_service:
                self.overlay_service.stop()
                self._bubble("Overlay closed")
            else:
                self._bubble("Overlay service not available")

        # ── Volume ──
        elif isinstance(action, VolumeUp):
            self._change_volume(5)
            self._bubble("Volume Naik")
        elif isinstance(action, VolumeDown):
            self._change_volume(-5)
            self._bubble("Volume Turun")
        elif isinstance(action, MuteVolume):
            self._change_volume(0, mute=True)
            self._bubble("Mute")
        elif isinstance(action, MaxVolume):
            self._change_volume(100)
            self._bubble("Volume Maksimal")

        # ── Brightness ──
        elif isinstance(action, BrightnessUp):
            self._change_brightness(10)
            self._bubble("Brightness Naik")
        elif isinstance(action, BrightnessDown):
            self._change_brightness(-10)
            self._bubble("Brightness Turun")
        elif isinstance(action, BrightnessMax):
            self._change_brightness(100)
            self._bubble("Brightness Maksimal")
        elif isinstance(action, BrightnessMin):
            self._change_brightness(0)
            self._bubble("Brightness Minimum")

        # ── Media ──
        elif isinstance(action, MediaPlayPause):
            self._media_key("XF86AudioPlay")
            self._bubble("Toggle Music")
        elif isinstance(action, MediaNext):
            self._media_key("XF86AudioNext")
            self._bubble("Next Song")
        elif isinstance(action, MediaPrevious):
            self._media_key("XF86AudioPrev")
            self._bubble("Previous Song")

        # ── AI ──
        elif isinstance(action, Chat):
            self._navigate("chat")
            self._bubble("Membuka Chat AI...")
        elif isinstance(action, AiTask):
            if self.mood_manager:
                self.mood_manager.consume_stamina(0.2)
            context = action.context if action.context else action.raw_input
            if self.event_bus:
                self.event_bus.ai_terminal_prompt = context
            self._bubble("Sedang merencanakan...")
            self._navigate("chat")
        elif isinstance(action, AiTaskTyping):
            if self.event_bus:
                self.event_bus.ai_terminal_prompt = ""
            self._navigate("chat")

        # ── Debug ──
        elif isinstance(action, OpenDebug):
            self._navigate("debug")
            self._bubble("Membuka debug AI...")

        # ── Game Mode ──
        elif isinstance(action, GameMode):
            if self.game_mode_manager:
                self.game_mode_manager.set_game_mode(True)
            self._bubble("Mode game diaktifkan")
        elif isinstance(action, StopGameMode):
            if self.game_mode_manager:
                self.game_mode_manager.set_game_mode(False)
            self._bubble("Mode game dinonaktifkan")
        elif isinstance(action, SetGameModeApp):
            if self.game_mode_manager:
                pkg = self.game_mode_manager.current_app_package
                if pkg:
                    self.game_mode_manager.game_mode_app_package = pkg
                    name = self.game_mode_manager.current_app_name or pkg
                    self._bubble(f"Game mode terdeteksi dari {name}")
                else:
                    self._bubble("Tidak ada aplikasi terdeteksi. Coba buka game mode dulu.")
        elif isinstance(action, ClearGameModeApp):
            if self.game_mode_manager:
                self.game_mode_manager.game_mode_app_package = None
            self._bubble("Game mode app direset")

        # ── Screen ──
        elif isinstance(action, ScreenInfo):
            if self.mood_manager:
                self.mood_manager.consume_stamina(0.1)
            self._bubble("...")
            if self.event_bus and hasattr(self.event_bus, 'screen_capture_callback'):
                self._safe_screen_capture()
        elif isinstance(action, GameComment):
            if self.mood_manager:
                self.mood_manager.consume_stamina(0.05)
            if self.event_bus and hasattr(self.event_bus, 'game_comment_callback'):
                self._safe_game_comment(action.context)

        # ── Accessibility / Gesture ──
        elif isinstance(action, ClickElement):
            self._action_click_element(action)
        elif isinstance(action, ScrollDown):
            self.sys.scroll(-3)
            self._bubble("Scroll ke bawah")
        elif isinstance(action, ScrollUp):
            self.sys.scroll(3)
            self._bubble("Scroll ke atas")
        elif isinstance(action, GoBack):
            self.sys.hotkey("alt", "left")
            self._bubble("Kembali")
        elif isinstance(action, ClickCoordinate):
            self.sys.click(action.x, action.y)
            self._bubble(f"Click ({action.x}, {action.y})")
        elif isinstance(action, ClickRegion):
            self._action_click_region(action)
        elif isinstance(action, SwipeGesture):
            self.sys.drag(action.from_x, action.from_y, action.to_x, action.to_y,
                          action.duration_ms / 1000.0)
            self._bubble("Swipe")
        elif isinstance(action, SwipeDirection):
            self.sys.swipe(action.direction)
            self._bubble(f"Swipe {action.direction}")
        elif isinstance(action, LongPress):
            self.sys.long_click(action.x, action.y, action.duration_ms / 1000.0)
            self._bubble(f"Long press ({action.x}, {action.y})")
        elif isinstance(action, TypeText):
            self.sys.type_text(action.text)
            self._bubble(f"Ketik: {action.text[:30]}")
        elif isinstance(action, TypeInto):
            self._action_type_into(action)
        elif isinstance(action, WaitForText):
            found = self.sys.wait_for(action.text, action.timeout_ms)
            if found:
                self._bubble(f"Ditemukan: {action.text}")
            else:
                self._bubble(f"Tidak ditemukan: {action.text}")
        elif isinstance(action, Macro):
            self._bubble(f"Menjalankan {len(action.steps)} langkah...")
            for i, step in enumerate(action.steps):
                self.execute(step)
                time.sleep(0.5)
            self._bubble(f"Selesai: {action.description or f'{len(action.steps)} langkah'}")

        # ── Unknown ──
        elif isinstance(action, Unknown):
            logger.warning(f"Unknown action: {action.raw}")
            self._bubble(f'Maaf, saya tidak mengerti "{action.raw}"')

        else:
            logger.warning(f"Unhandled action type: {type(action).__name__}")

    def _action_click_element(self, action):
        """Click an element by keyword — find window containing keyword then click center."""
        keyword = action.keyword.lower()
        win = self.sys.find_window(keyword)
        if win:
            x = win.get("X", 0) + win.get("WIDTH", 800) // 2
            y = win.get("Y", 0) + win.get("HEIGHT", 600) // 2
            self.sys.click(x, y)
            self._bubble(f"Click: {keyword}")
        else:
            self._bubble(f"Window '{keyword}' tidak ditemukan")

    def _action_click_region(self, action):
        """Click a named screen region."""
        region = action.region.lower().strip()
        coords = REGION_MAP.get(region)
        if not coords:
            self._bubble(f"Region '{action.region}' tidak dikenal")
            return
        sw, sh = self.sys.get_screen_size()
        x = int(coords[0] * sw)
        y = int(coords[1] * sh)
        self.sys.click(x, y)
        self._bubble(f"Click region: {action.region}")

    def _action_type_into(self, action):
        """Type into a field — find window by hint, focus, clear, type."""
        hint = action.field_hint.lower()
        win = self.sys.find_window(hint)
        if win:
            self.sys.focus_window(win["wid"])
            time.sleep(0.3)
            self.sys.hotkey("ctrl", "a")
            time.sleep(0.05)
            self.sys.type_text(action.text)
            self._bubble(f"Ketik di {action.field_hint}: {action.text[:30]}")
        else:
            self._bubble(f"Field '{action.field_hint}' tidak ditemukan, ketik di active window")
            self.sys.type_text(action.text)

    def _launch_app(self, app_name: str):
        """Launch a desktop application."""
        if self.sys.launch_app(app_name):
            self._bubble(f"Membuka {app_name}")
        else:
            self._bubble(f"Gagal membuka {app_name}, tidak ditemukan")

    def _change_volume(self, delta: int, mute: bool = False):
        """Change system volume using amixer/pactl."""
        try:
            if mute:
                subprocess.run(["amixer", "-q", "set", "Master", "mute"],
                             capture_output=True)
            else:
                if delta >= 0:
                    subprocess.run(["amixer", "-q", "set", "Master", f"{delta}%+"],
                                 capture_output=True)
                else:
                    subprocess.run(["amixer", "-q", "set", "Master", f"{abs(delta)}%-"],
                                 capture_output=True)
        except FileNotFoundError:
            logger.warning("amixer not found, volume control unavailable")

    def _change_brightness(self, value: int):
        """Change screen brightness."""
        try:
            max_brightness_path = Path("/sys/class/backlight/intel_backlight/max_brightness")
            if max_brightness_path.exists():
                max_val = int(max_brightness_path.read_text().strip())
                target = int(max_val * value / 100)
                Path("/sys/class/backlight/intel_backlight/brightness").write_text(str(target))
        except Exception as e:
            logger.warning(f"Brightness control unavailable: {e}")

    def _media_key(self, key: str):
        """Simulate media key press."""
        try:
            subprocess.run(["xdotool", "key", key], capture_output=True)
        except FileNotFoundError:
            logger.warning("xdotool not found, media key unavailable")

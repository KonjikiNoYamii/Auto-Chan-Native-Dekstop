"""
SystemController - Low-level keyboard, mouse, and window control.
Uses pynput for input simulation and xdotool for window management.
All actions are platform-specific (Linux/X11).
"""

import subprocess
import time
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from pynput.keyboard import Key, Controller as KeyboardController
    from pynput.mouse import Button, Controller as MouseController
    _PYNPUT_AVAILABLE = True
except ImportError:
    _PYNPUT_AVAILABLE = False
    logger.warning("pynput not available, input simulation disabled")

_KEY_MAP = {
    "enter": Key.enter, "return": Key.enter,
    "tab": Key.tab,
    "space": Key.space,
    "backspace": Key.backspace,
    "delete": Key.delete,
    "escape": Key.esc, "esc": Key.esc,
    "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
    "home": Key.home, "end": Key.end,
    "page_up": Key.page_up, "page_down": Key.page_down,
    "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4,
    "f5": Key.f5, "f6": Key.f6, "f7": Key.f7, "f8": Key.f8,
    "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,
    "ctrl": Key.ctrl_l, "ctrl_l": Key.ctrl_l, "ctrl_r": Key.ctrl_r,
    "alt": Key.alt_l, "alt_l": Key.alt_l, "alt_r": Key.alt_r,
    "shift": Key.shift_l, "shift_l": Key.shift_l, "shift_r": Key.shift_r,
    "cmd": Key.cmd, "super": Key.cmd, "win": Key.cmd,
    "caps_lock": Key.caps_lock,
    "print_screen": Key.print_screen,
    "scroll_lock": Key.scroll_lock,
    "pause": Key.pause,
    "insert": Key.insert,
    "menu": Key.menu,
}


class SystemController:
    """Low-level system control: keyboard, mouse, windows, processes."""

    def __init__(self):
        self._keyboard = KeyboardController() if _PYNPUT_AVAILABLE else None
        self._mouse = MouseController() if _PYNPUT_AVAILABLE else None
        self._xdotool_available = self._check_xdotool()

    @staticmethod
    def _check_xdotool() -> bool:
        try:
            subprocess.run(["xdotool", "version"], capture_output=True, timeout=3)
            return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def _resolve_key(self, key_str: str):
        """Resolve a key string to a pynput Key or character."""
        k = key_str.lower().strip()
        if k in _KEY_MAP:
            return _KEY_MAP[k]
        if len(k) == 1:
            return k
        if k.startswith("ctrl+") or k.startswith("alt+") or k.startswith("shift+"):
            return k
        return k

    # ── Keyboard ──

    def type_text(self, text: str, interval: float = 0.03):
        """Type text character by character."""
        if not self._keyboard:
            logger.warning("pynput keyboard not available")
            return
        for ch in text:
            self._keyboard.type(ch)
            if interval > 0:
                time.sleep(interval)

    def press_key(self, key_str: str):
        """Press and release a single key."""
        if not self._keyboard:
            return
        key = self._resolve_key(key_str)
        try:
            self._keyboard.press(key)
            self._keyboard.release(key)
        except Exception as e:
            logger.warning(f"press_key error: {e}")

    def hotkey(self, *keys: str):
        """Press a key combination (e.g., hotkey('ctrl', 'c'))."""
        if not self._keyboard:
            return
        resolved = []
        for k in keys:
            r = self._resolve_key(k)
            if isinstance(r, str) and len(r) == 1:
                resolved.append(r)
            else:
                resolved.append(r)
        for k in resolved:
            try:
                self._keyboard.press(k)
            except Exception as e:
                logger.warning(f"hotkey press error: {e}")
        for k in reversed(resolved):
            try:
                self._keyboard.release(k)
            except Exception as e:
                logger.warning(f"hotkey release error: {e}")

    def type_and_enter(self, text: str, interval: float = 0.03):
        """Type text then press Enter."""
        self.type_text(text, interval)
        time.sleep(0.1)
        self.press_key("enter")

    # ── Mouse ──

    def click(self, x: int, y: int, button: str = "left"):
        """Click at screen coordinates."""
        if not self._mouse:
            return
        self._mouse.position = (x, y)
        time.sleep(0.05)
        btn = Button.left if button == "left" else Button.right if button == "right" else Button.middle
        self._mouse.click(btn)
        time.sleep(0.05)

    def double_click(self, x: int, y: int):
        """Double-click at screen coordinates."""
        if not self._mouse:
            return
        self._mouse.position = (x, y)
        time.sleep(0.05)
        self._mouse.click(Button.left, 2)
        time.sleep(0.05)

    def right_click(self, x: int, y: int):
        """Right-click at screen coordinates."""
        self.click(x, y, "right")

    def long_click(self, x: int, y: int, duration: float = 0.5):
        """Click and hold at screen coordinates."""
        if not self._mouse:
            return
        self._mouse.position = (x, y)
        time.sleep(0.05)
        self._mouse.press(Button.left)
        time.sleep(duration)
        self._mouse.release(Button.left)
        time.sleep(0.05)

    def move_mouse(self, x: int, y: int):
        """Move mouse to screen coordinates."""
        if not self._mouse:
            return
        self._mouse.position = (x, y)

    def scroll(self, clicks: int, x: Optional[int] = None, y: Optional[int] = None):
        """Scroll at current position or given coordinates."""
        if not self._mouse:
            return
        if x is not None and y is not None:
            self._mouse.position = (x, y)
            time.sleep(0.05)
        self._mouse.scroll(clicks)

    def drag(self, x1: int, y1: int, x2: int, y2: int, duration: float = 0.5):
        """Drag from (x1,y1) to (x2,y2)."""
        if not self._mouse:
            return
        self._mouse.position = (x1, y1)
        time.sleep(0.05)
        self._mouse.press(Button.left)
        steps = max(10, int(duration / 0.02))
        dx = (x2 - x1) / steps
        dy = (y2 - y1) / steps
        for i in range(steps):
            self._mouse.position = (int(x1 + dx * (i + 1)), int(y1 + dy * (i + 1)))
            time.sleep(duration / steps)
        self._mouse.release(Button.left)
        time.sleep(0.05)

    def swipe(self, direction: str, distance: int = 200, duration: float = 0.4):
        """Swipe from center of screen in a direction."""
        sw, sh = self.get_screen_size()
        cx, cy = sw // 2, sh // 2
        d = direction.lower()
        if "kiri" in d or "left" in d:
            self.drag(cx + distance // 2, cy, cx - distance // 2, cy, duration)
        elif "kanan" in d or "right" in d:
            self.drag(cx - distance // 2, cy, cx + distance // 2, cy, duration)
        elif "atas" in d or "up" in d:
            self.drag(cx, cy + distance // 2, cx, cy - distance // 2, duration)
        elif "bawah" in d or "down" in d:
            self.drag(cx, cy - distance // 2, cx, cy + distance // 2, duration)

    # ── Window Management (xdotool) ──

    def find_window(self, title: str) -> Optional[dict]:
        """Find a window by title substring. Returns dict with wid, title, geometry."""
        if not self._xdotool_available:
            return None
        try:
            result = subprocess.run(
                ["xdotool", "search", "--name", title],
                capture_output=True, text=True, timeout=5
            )
            wids = result.stdout.strip().split("\n")
            if not wids or wids[0] == "":
                return None
            wid = int(wids[0])
            geom = subprocess.run(
                ["xdotool", "getwindowgeometry", "--shell", str(wid)],
                capture_output=True, text=True, timeout=3
            )
            info = {"wid": wid, "title": title}
            for line in geom.stdout.strip().split("\n"):
                if "=" in line:
                    k, v = line.split("=", 1)
                    info[k.strip().lower()] = int(v.strip())
            return info
        except Exception as e:
            logger.warning(f"find_window error: {e}")
            return None

    def find_window_by_class(self, wm_class: str) -> Optional[dict]:
        """Find a window by WM_CLASS."""
        if not self._xdotool_available:
            return None
        try:
            result = subprocess.run(
                ["xdotool", "search", "--class", wm_class],
                capture_output=True, text=True, timeout=5
            )
            wids = result.stdout.strip().split("\n")
            if not wids or wids[0] == "":
                return None
            wid = int(wids[0])
            name = subprocess.run(
                ["xdotool", "getwindowname", str(wid)],
                capture_output=True, text=True, timeout=3
            )
            return {"wid": wid, "title": name.stdout.strip(), "wm_class": wm_class}
        except Exception as e:
            logger.warning(f"find_window_by_class error: {e}")
            return None

    def focus_window(self, wid: int) -> bool:
        """Bring window to front and focus it."""
        if not self._xdotool_available:
            return False
        try:
            subprocess.run(["xdotool", "windowactivate", "--sync", str(wid)],
                           capture_output=True, timeout=5)
            time.sleep(0.2)
            return True
        except Exception as e:
            logger.warning(f"focus_window error: {e}")
            return False

    def focus_window_by_title(self, title: str) -> bool:
        """Find and focus a window by title substring."""
        win = self.find_window(title)
        if win:
            return self.focus_window(win["wid"])
        return False

    def move_window(self, wid: int, x: int, y: int):
        """Move window to position."""
        if not self._xdotool_available:
            return
        try:
            subprocess.run(["xdotool", "windowmove", str(wid), str(x), str(y)],
                           capture_output=True, timeout=5)
        except Exception as e:
            logger.warning(f"move_window error: {e}")

    def resize_window(self, wid: int, w: int, h: int):
        """Resize window."""
        if not self._xdotool_available:
            return
        try:
            subprocess.run(["xdotool", "windowsize", str(wid), str(w), str(h)],
                           capture_output=True, timeout=5)
        except Exception as e:
            logger.warning(f"resize_window error: {e}")

    def close_window(self, wid: int):
        """Close a window."""
        if not self._xdotool_available:
            return
        try:
            subprocess.run(["xdotool", "windowclose", str(wid)],
                           capture_output=True, timeout=5)
        except Exception as e:
            logger.warning(f"close_window error: {e}")

    def list_windows(self) -> list[dict]:
        """List all visible windows."""
        if not self._xdotool_available:
            return []
        try:
            result = subprocess.run(
                ["xdotool", "search", "--name", ""],
                capture_output=True, text=True, timeout=5
            )
            windows = []
            for wid_str in result.stdout.strip().split("\n"):
                if not wid_str:
                    continue
                wid = int(wid_str)
                name = subprocess.run(
                    ["xdotool", "getwindowname", str(wid)],
                    capture_output=True, text=True, timeout=3
                )
                title = name.stdout.strip()
                if title:
                    windows.append({"wid": wid, "title": title})
            return windows
        except Exception as e:
            logger.warning(f"list_windows error: {e}")
            return []

    def get_active_window(self) -> Optional[dict]:
        """Get the currently active/focused window info."""
        if not self._xdotool_available:
            return None
        try:
            wid = subprocess.run(
                ["xdotool", "getactivewindow"],
                capture_output=True, text=True, timeout=3
            ).stdout.strip()
            if not wid:
                return None
            name = subprocess.run(
                ["xdotool", "getwindowname", wid],
                capture_output=True, text=True, timeout=3
            ).stdout.strip()
            return {"wid": int(wid), "title": name}
        except Exception as e:
            return None

    # ── Screen ──

    def get_screen_size(self) -> tuple[int, int]:
        """Get screen resolution."""
        try:
            from PySide6.QtWidgets import QApplication
            screen = QApplication.primaryScreen().geometry()
            return screen.width(), screen.height()
        except Exception:
            return 1920, 1080

    # ── Process Management ──

    def run_command(self, cmd: str, timeout: float = 30, shell: bool = True) -> tuple[int, str, str]:
        """Run a shell command. Returns (returncode, stdout, stderr)."""
        try:
            result = subprocess.run(
                cmd, shell=shell, capture_output=True, text=True, timeout=timeout
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "timeout"
        except Exception as e:
            return -1, "", str(e)

    def launch_app(self, name: str) -> bool:
        """Launch an application by name."""
        try:
            subprocess.Popen([name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except FileNotFoundError:
            return False

    def find_process(self, name: str) -> bool:
        """Check if a process is running."""
        try:
            result = subprocess.run(
                ["pgrep", "-f", name], capture_output=True, timeout=5
            )
            return result.returncode == 0
        except Exception:
            return False

    def kill_process(self, name: str) -> bool:
        """Kill a process by name."""
        try:
            subprocess.run(["pkill", "-f", name], capture_output=True, timeout=5)
            return True
        except Exception:
            return False

    # ── Utilities ──

    def wait_for(self, text: str, timeout_ms: int = 5000, interval_ms: int = 500) -> bool:
        """Wait for text to appear in the active window title."""
        start = time.time()
        timeout_s = timeout_ms / 1000.0
        interval_s = interval_ms / 1000.0
        while time.time() - start < timeout_s:
            win = self.get_active_window()
            if win and text.lower() in win.get("title", "").lower():
                return True
            time.sleep(interval_s)
        return False

    def wait_for_process(self, name: str, timeout_ms: int = 10000) -> bool:
        """Wait for a process to start."""
        start = time.time()
        timeout_s = timeout_ms / 1000.0
        while time.time() - start < timeout_s:
            if self.find_process(name):
                return True
            time.sleep(0.5)
        return False

    def wait_and_click_text(self, text: str, timeout_ms: int = 10000) -> bool:
        """Wait for a window containing text, then click its center."""
        start = time.time()
        timeout_s = timeout_ms / 1000.0
        while time.time() - start < timeout_s:
            win = self.find_window(text)
            if win:
                x = win.get("X", 0) + win.get("WIDTH", 800) // 2
                y = win.get("Y", 0) + win.get("HEIGHT", 600) // 2
                self.click(x, y)
                return True
            time.sleep(0.5)
        return False

"""
AutomationEngine - Execute configurable automation step sequences.
Reads JSON configs and runs steps like: run_command, type_text, press_key, click, wait, etc.
"""

import logging
import time
from typing import Optional, Callable

from silica_assistant.core.automation.automation_config import AutomationConfig
from silica_assistant.core.system.system_controller import SystemController

logger = logging.getLogger(__name__)


class AutomationEngine:
    """Execute automation sequences from JSON configs."""

    def __init__(self, system_controller: Optional[SystemController] = None,
                 bubble_callback: Optional[Callable[[str], None]] = None):
        self.config = AutomationConfig()
        self.sys = system_controller or SystemController()
        self._bubble = bubble_callback or (lambda msg: None)
        self._running = False

    def match_and_execute(self, text: str) -> bool:
        """Try to match text to an automation and execute it. Returns True if matched."""
        cfg = self.config.match(text)
        if not cfg:
            return False
        self.execute_automation(cfg)
        return True

    def execute_automation(self, config: dict):
        """Execute an automation config's steps."""
        name = config.get("name", "Unknown")
        steps = config.get("steps", [])
        if not steps:
            self._bubble(f"Automation '{name}' punya 0 langkah")
            return

        self._running = True
        self._bubble(f"Menjalankan: {name}...")

        for i, step in enumerate(steps):
            if not self._running:
                self._bubble(f"Dibatalkan di langkah {i + 1}")
                return

            ok = self._execute_step(step)
            if not ok:
                action_type = step.get("action", "unknown")
                self._bubble(f"Gagal di langkah {i + 1}: {action_type}")
                return

        self._running = False
        self._bubble(f"Selesai: {name}")

    def _execute_step(self, step: dict) -> bool:
        """Execute a single automation step. Returns True on success."""
        action = step.get("action", "")
        try:
            if action == "run_command":
                cmd = step["cmd"]
                timeout = step.get("timeout", 30)
                rc, stdout, stderr = self.sys.run_command(cmd, timeout=timeout)
                if rc != 0 and step.get("fail_ok", False):
                    return True
                return rc == 0

            elif action == "type_text":
                text = step["text"]
                interval = step.get("interval", 0.03)
                self.sys.type_text(text, interval)
                return True

            elif action == "type_and_enter":
                text = step["text"]
                self.sys.type_and_enter(text)
                return True

            elif action == "press_key":
                key = step["key"]
                self.sys.press_key(key)
                return True

            elif action == "hotkey":
                keys = step["keys"]
                self.sys.hotkey(*keys)
                return True

            elif action == "click":
                x, y = step["x"], step["y"]
                self.sys.click(x, y)
                return True

            elif action == "double_click":
                x, y = step["x"], step["y"]
                self.sys.double_click(x, y)
                return True

            elif action == "right_click":
                x, y = step["x"], step["y"]
                self.sys.right_click(x, y)
                return True

            elif action == "long_click":
                x, y, dur = step["x"], step["y"], step.get("duration", 0.5)
                self.sys.long_click(x, y, dur)
                return True

            elif action == "scroll":
                clicks = step.get("clicks", -3)
                self.sys.scroll(clicks)
                return True

            elif action == "drag":
                self.sys.drag(step["x1"], step["y1"], step["x2"], step["y2"],
                             step.get("duration", 0.5))
                return True

            elif action == "swipe":
                self.sys.swipe(step["direction"], step.get("distance", 200),
                              step.get("duration", 0.4))
                return True

            elif action == "focus_window":
                title = step["title"]
                found = self.sys.focus_window_by_title(title)
                if not found and step.get("fail_ok", False):
                    return True
                return found

            elif action == "find_and_click":
                title = step["title"]
                win = self.sys.find_window(title)
                if win:
                    x = win.get("X", 0) + win.get("WIDTH", 800) // 2
                    y = win.get("Y", 0) + win.get("HEIGHT", 600) // 2
                    self.sys.click(x, y)
                    return True
                if step.get("fail_ok", False):
                    return True
                return False

            elif action == "wait":
                ms = step.get("ms", 1000)
                time.sleep(ms / 1000.0)
                return True

            elif action == "wait_for":
                text = step["text"]
                timeout = step.get("timeout_ms", 10000)
                return self.sys.wait_for(text, timeout)

            elif action == "wait_for_process":
                name = step["name"]
                timeout = step.get("timeout_ms", 10000)
                return self.sys.wait_for_process(name, timeout)

            elif action == "wait_and_click":
                text = step["text"]
                timeout = step.get("timeout_ms", 10000)
                return self.sys.wait_and_click_text(text, timeout)

            elif action == "launch":
                name = step["name"]
                return self.sys.launch_app(name)

            elif action == "bubble":
                msg = step.get("text", "")
                self._bubble(msg)
                return True

            elif action == "kill_process":
                name = step["name"]
                return self.sys.kill_process(name)

            else:
                logger.warning(f"Unknown automation action: {action}")
                return True

        except Exception as e:
            logger.error(f"Automation step error ({action}): {e}")
            return False

    def stop(self):
        """Stop the current automation."""
        self._running = False

"""
OsEventListener - Monitor OS-level events and emit signals.
Tracks window focus changes, file downloads, process changes, and schedule ticks.
"""

import os
import time
import logging
import subprocess
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

logger = logging.getLogger(__name__)

DOWNLOADS_DIR = Path.home() / "Downloads"
DESKTOP_DIR = Path.home() / "Desktop"


class OsEventListener(QObject):
    """Monitor OS events and emit Qt signals."""

    window_changed = Signal(str, str)
    file_created = Signal(str)
    process_started = Signal(str)
    process_stopped = Signal(str)
    schedule_tick = Signal(str)
    idle_detected = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last_window_title = ""
        self._last_window_wid = 0
        self._known_processes: set[str] = set()
        self._known_files: set[str] = set()
        self._last_schedule_check = 0
        self._idle_start = 0
        self._is_idle = False
        self._running = False

        self._window_timer = QTimer(self)
        self._window_timer.timeout.connect(self._check_window)

        self._process_timer = QTimer(self)
        self._process_timer.timeout.connect(self._check_processes)

        self._file_timer = QTimer(self)
        self._file_timer.timeout.connect(self._check_files)

        self._idle_timer = QTimer(self)
        self._idle_timer.timeout.connect(self._check_idle)

        self._snapshot_processes()

    def start(self, window_interval_ms: int = 2000, process_interval_ms: int = 5000,
              file_interval_ms: int = 3000, idle_interval_ms: int = 10000):
        if self._running:
            return
        self._running = True
        self._window_timer.start(window_interval_ms)
        self._process_timer.start(process_interval_ms)
        self._file_timer.start(file_interval_ms)
        self._idle_timer.start(idle_interval_ms)
        self._snapshot_files()
        self._check_schedule()
        logger.info("[OsEvent] Listener started")

    def stop(self):
        self._running = False
        self._window_timer.stop()
        self._process_timer.stop()
        self._file_timer.stop()
        self._idle_timer.stop()
        logger.info("[OsEvent] Listener stopped")

    def _check_window(self):
        try:
            result = subprocess.run(
                ["xdotool", "getactivewindow", "getwindowname"],
                capture_output=True, text=True, timeout=2
            )
            title = result.stdout.strip()
            if not title:
                return
            wid_result = subprocess.run(
                ["xdotool", "getactivewindow"],
                capture_output=True, text=True, timeout=2
            )
            wid = int(wid_result.stdout.strip()) if wid_result.stdout.strip() else 0
            if wid != self._last_window_wid and title != self._last_window_title:
                old = self._last_window_title
                self._last_window_title = title
                self._last_window_wid = wid
                self._idle_start = time.time()
                self._is_idle = False
                self.window_changed.emit(old, title)
        except Exception:
            pass

    def _snapshot_processes(self):
        try:
            result = subprocess.run(
                ["ps", "-eo", "comm="], capture_output=True, text=True, timeout=3
            )
            for line in result.stdout.strip().split("\n"):
                name = line.strip()
                if name:
                    self._known_processes.add(name)
        except Exception:
            pass

    def _check_processes(self):
        try:
            result = subprocess.run(
                ["ps", "-eo", "comm="], capture_output=True, text=True, timeout=3
            )
            current = set()
            for line in result.stdout.strip().split("\n"):
                name = line.strip()
                if name:
                    current.add(name)

            for p in current - self._known_processes:
                self.process_started.emit(p)
            for p in self._known_processes - current:
                self.process_stopped.emit(p)

            self._known_processes = current
        except Exception:
            pass

    def _snapshot_files(self):
        for d in [DOWNLOADS_DIR, DESKTOP_DIR]:
            if d.exists():
                for f in d.iterdir():
                    if f.is_file():
                        self._known_files.add(str(f))

    def _check_files(self):
        for d in [DOWNLOADS_DIR, DESKTOP_DIR]:
            if not d.exists():
                continue
            for f in d.iterdir():
                if f.is_file():
                    path = str(f)
                    if path not in self._known_files:
                        self._known_files.add(path)
                        self.file_created.emit(path)

    def _check_idle(self):
        now = time.time()
        idle_secs = int(now - self._idle_start) if self._idle_start > 0 else 0
        if idle_secs >= 300 and not self._is_idle:
            self._is_idle = True
            self.idle_detected.emit(idle_secs)
        if self._is_idle:
            self._check_schedule()

    def _check_schedule(self):
        now = time.time()
        if now - self._last_schedule_check < 600:
            return
        self._last_schedule_check = now
        hour = time.localtime().tm_hour
        if 5 <= hour < 12:
            self.schedule_tick.emit("morning")
        elif 12 <= hour < 17:
            self.schedule_tick.emit("afternoon")
        elif 17 <= hour < 21:
            self.schedule_tick.emit("evening")
        else:
            self.schedule_tick.emit("night")

    def reset_idle(self):
        self._idle_start = time.time()
        self._is_idle = False

    def get_active_window_title(self) -> str:
        return self._last_window_title

    def get_idle_seconds(self) -> int:
        if self._idle_start == 0:
            return 0
        return int(time.time() - self._idle_start)

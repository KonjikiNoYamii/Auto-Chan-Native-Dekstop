import io
import re
import base64
import logging
import subprocess

from PySide6.QtGui import QPixmap, QImage, Qt as QtGui
from PySide6.QtCore import QRect, QBuffer, QIODevice, Qt
from PySide6.QtWidgets import QApplication

logger = logging.getLogger(__name__)


def get_active_window_info() -> dict:
    """Detect the currently active window title and application class."""
    title = ""
    app_class = ""
    try:
        title = subprocess.run(
            ["xdotool", "getactivewindow", "getwindowname"],
            capture_output=True, text=True, timeout=2
        ).stdout.strip()
    except Exception:
        pass
    try:
        wid = subprocess.run(
            ["xdotool", "getactivewindow"],
            capture_output=True, text=True, timeout=2
        ).stdout.strip()
        out = subprocess.run(
            ["xprop", "-id", wid],
            capture_output=True, text=True, timeout=2
        ).stdout
        m = re.search(r'WM_CLASS\(STRING\)\s*=\s*"([^"]+)",\s*"([^"]+)"', out)
        if m:
            app_class = m.group(2)
    except Exception:
        pass
    return {"title": title, "app_class": app_class}


def known_game(app_class: str, title: str) -> str | None:
    """Return a friendly game name if the active window matches a known game."""
    lower_title = title.lower()
    lower_class = app_class.lower()
    known = {
        "honkai": "Honkai Star Rail",
        "hsr": "Honkai Star Rail",
        "star rail": "Honkai Star Rail",
        "starrail": "Honkai Star Rail",
        "genshin": "Genshin Impact",
        "genshin impact": "Genshin Impact",
        "yuanshen": "Genshin Impact",
        "hoyoplay": "HoYoPlay",
        "hoyoverse": "HoYoPlay",
        "zenless": "Zenless Zone Zero",
        "zzz": "Zenless Zone Zero",
        "wuthering": "Wuthering Waves",
        "wuthering waves": "Wuthering Waves",
        "wuwa": "Wuthering Waves",
        "roblox": "Roblox",
        "minecraft": "Minecraft",
        "valorant": "Valorant",
        "dota": "Dota 2",
        "counter-strike": "Counter-Strike 2",
        "cs2": "Counter-Strike 2",
        "steam": "Steam",
        "epicgames": "Epic Games",
        "epic games": "Epic Games",
    }
    for key, name in known.items():
        if key in lower_title or key in lower_class:
            return name
    return None


class ScreenCaptureService:
    """Captures screenshots using Qt and returns base64 JPEG or raw bytes."""

    @staticmethod
    def capture(region: QRect | None = None) -> bytes | None:
        """Capture a screenshot region (or full screen if region is None)."""
        screen = QApplication.primaryScreen()
        if not screen:
            logger.warning("No primary screen available")
            return None
        if region:
            pixmap = screen.grabWindow(0, region.x(), region.y(), region.width(), region.height())
        else:
            pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            logger.warning("Captured pixmap is null")
            return None
        return ScreenCaptureService._pixmap_to_jpeg_bytes(pixmap)

    @staticmethod
    def capture_to_base64(region: QRect | None = None) -> str | None:
        """Capture and return a base64-encoded JPEG string."""
        data = ScreenCaptureService.capture(region)
        if data is None:
            return None
        return base64.b64encode(data).decode("utf-8")

    @staticmethod
    def _pixmap_to_jpeg_bytes(pixmap: QPixmap, quality: int = 50, max_width: int = 800) -> bytes:
        """Convert QPixmap to JPEG bytes, scaled down if wider than max_width."""
        img = pixmap.toImage()
        if img.width() > max_width:
            ratio = max_width / img.width()
            new_w = int(img.width() * ratio)
            new_h = int(img.height() * ratio)
            img = img.scaled(new_w, new_h,
                             Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "JPEG", quality)
        buf.close()
        return buf.data().data() if buf.data() else b""

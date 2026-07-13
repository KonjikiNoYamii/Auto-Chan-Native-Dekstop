import time
import logging
import numpy as np

from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QApplication

logger = logging.getLogger(__name__)

CHANGE_THRESHOLD = 0.03
SCAN_WIDTH = 200
MIN_REGION_AREA = 500


class PixelAnalyzer:
    def __init__(self):
        self._prev_bytes: bytes | None = None
        self._prev_hash: int = 0
        self._last_capture_time: float = 0.0
        self._min_interval: float = 1.0

    def capture_to_small_bytes(self) -> bytes | None:
        screen = QApplication.primaryScreen()
        if not screen:
            return None
        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            return None
        img = pixmap.toImage()
        ratio = SCAN_WIDTH / img.width()
        small = img.scaled(
            int(img.width() * ratio), int(img.height() * ratio),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        return bytes(small.bits())

    def is_significant_change(self, current_bytes: bytes | None = None) -> tuple[bool, float]:
        if current_bytes is None:
            current_bytes = self.capture_to_small_bytes()
        if current_bytes is None:
            return False, 0.0
        if self._prev_bytes is None:
            self._prev_bytes = current_bytes
            self._prev_hash = hash(current_bytes)
            return True, 1.0
        if current_bytes == self._prev_bytes:
            return False, 0.0
        prev_arr = np.frombuffer(self._prev_bytes, dtype=np.uint8).astype(np.float32)
        curr_arr = np.frombuffer(current_bytes, dtype=np.uint8).astype(np.float32)
        min_len = min(len(prev_arr), len(curr_arr))
        if min_len == 0:
            self._prev_bytes = current_bytes
            self._prev_hash = hash(current_bytes)
            return False, 0.0
        diff = np.abs(prev_arr[:min_len] - curr_arr[:min_len])
        mae = float(np.mean(diff)) / 255.0
        self._prev_bytes = current_bytes
        self._prev_hash = hash(current_bytes)
        return mae > CHANGE_THRESHOLD, mae

    def get_changed_regions(self, change_percent: float) -> list[dict]:
        screen = QApplication.primaryScreen()
        if not screen:
            return []
        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            return []
        img = pixmap.toImage()
        sw, sh = img.width(), img.height()
        grid_w, grid_h = 4, 3
        cell_w = sw // grid_w
        cell_h = sh // grid_h
        regions = []
        for gy in range(grid_h):
            for gx in range(grid_w):
                x = gx * cell_w
                y = gy * cell_h
                w = min(cell_w, sw - x)
                h = min(cell_h, sh - y)
                region = img.copy(QRect(x, y, w, h))
                small = region.scaled(
                    20, 20,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                avg = self._average_color(small)
                brightness = (avg[0] + avg[1] + avg[2]) / 3.0
                if brightness > 20 or change_percent > 0.05:
                    regions.append({
                        "x": x / sw,
                        "y": y / sh,
                        "w": w / sw,
                        "h": h / sh,
                        "cx": (x + w / 2) / sw,
                        "cy": (y + h / 2) / sh,
                        "brightness": brightness,
                    })
        if not regions:
            regions.append({"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0, "cx": 0.5, "cy": 0.5, "brightness": 128})
        return regions

    def capture_full_base64(self) -> str | None:
        import base64
        screen = QApplication.primaryScreen()
        if not screen:
            return None
        pixmap = screen.grabWindow(0)
        if pixmap.isNull():
            return None
        img = pixmap.toImage()
        if img.width() > 800:
            ratio = 800 / img.width()
            img = img.scaled(
                int(img.width() * ratio), int(img.height() * ratio),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        buf = img.bits().asstring()
        import io
        from PySide6.QtCore import QBuffer, QIODevice
        qbuf = QBuffer()
        qbuf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(qbuf, "JPEG", 50)
        qbuf.close()
        raw = qbuf.data().data()
        return base64.b64encode(raw).decode("utf-8") if raw else None

    def _average_color(self, img: QImage) -> tuple[float, float, float]:
        w, h = img.width(), img.height()
        if w == 0 or h == 0:
            return (0, 0, 0)
        total_r, total_g, total_b = 0, 0, 0
        count = 0
        for y in range(0, h, max(1, h // 5)):
            for x in range(0, w, max(1, w // 5)):
                c = img.pixelColor(x, y)
                total_r += c.red()
                total_g += c.green()
                total_b += c.blue()
                count += 1
        if count == 0:
            return (0, 0, 0)
        return (total_r / count, total_g / count, total_b / count)

    @property
    def should_scan(self) -> bool:
        now = time.time()
        if now - self._last_capture_time < self._min_interval:
            return False
        self._last_capture_time = now
        return True

    @should_scan.setter
    def should_scan(self, value: bool):
        pass

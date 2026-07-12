import os
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QImage

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

STATE_IMAGE_MAP = {
    "relax":    os.path.join(ASSETS_DIR, "icongamemode.png"),
    "talk":     os.path.join(ASSETS_DIR, "bicara.png"),
    "listen":   os.path.join(ASSETS_DIR, "listening.png"),
    "happy":    os.path.join(ASSETS_DIR, "senang.png"),
    "angry":    os.path.join(ASSETS_DIR, "marah.png"),
    "blush":    os.path.join(ASSETS_DIR, "malu.png"),
    "sad":      os.path.join(ASSETS_DIR, "sedih.png"),
    "surprise": os.path.join(ASSETS_DIR, "terkejut.png"),
    "smile":    os.path.join(ASSETS_DIR, "tersenyum.png"),
}

STATE_BUBBLE_TEXT = {
    "relax":    "Hmph. Santai aja.",
    "talk":     "Nih, aku bicara.",
    "listen":   "Hmm? Ada apa?",
    "happy":    "Hehe, senang deh~",
    "angry":    "Jangan macam-macam!",
    "blush":    "J-jangan bilang gitu...",
    "sad":      "Hu... sedih.",
    "surprise": "Eh!? Serius?!",
    "smile":    "Hmm... lumayan.",
}


def _find_visible_bounds(img: QImage):
    w, h = img.width(), img.height()
    has_alpha = img.hasAlphaChannel()

    if not has_alpha:
        return 0, 0, w, h

    ymin = 0
    for y in range(h):
        for x in range(w):
            if img.pixelColor(x, y).alpha() > 0:
                ymin = y
                break
        else:
            continue
        break
    else:
        return 0, 0, w, h

    ymax = h - 1
    for y in range(h - 1, -1, -1):
        for x in range(w):
            if img.pixelColor(x, y).alpha() > 0:
                ymax = y
                break
        else:
            continue
        break

    xmin = 0
    for x in range(w):
        for y in range(ymin, ymax + 1):
            if img.pixelColor(x, y).alpha() > 0:
                xmin = x
                break
        else:
            continue
        break

    xmax = w - 1
    for x in range(w - 1, -1, -1):
        for y in range(ymin, ymax + 1):
            if img.pixelColor(x, y).alpha() > 0:
                xmax = x
                break
        else:
            continue
        break

    return xmin, ymin, xmax - xmin + 1, ymax - ymin + 1


class WaifuExpressionController:
    def __init__(self):
        self._cache: dict[str, QPixmap] = {}

    def _load_cropped(self, state_key: str) -> QPixmap:
        path = STATE_IMAGE_MAP.get(state_key)
        if not path or not os.path.exists(path):
            path = STATE_IMAGE_MAP["relax"]
        raw = QPixmap(path)
        if raw.isNull():
            raw = QPixmap(STATE_IMAGE_MAP["relax"])
        if not raw.hasAlpha():
            return raw
        img = raw.toImage()
        x, y, w, h = _find_visible_bounds(img)
        cropped = raw.copy(x, y, w, h)
        return cropped

    def get_unscaled(self, state_key: str) -> QPixmap:
        cache_key = f"{state_key}_unscaled"
        if cache_key in self._cache:
            return self._cache[cache_key]
        pix = self._load_cropped(state_key)
        self._cache[cache_key] = pix
        return pix

    def get_pixmap(self, state_key: str, target_size: int) -> QPixmap:
        cache_key = f"{state_key}_{target_size}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        cropped = self._load_cropped(state_key)
        scaled = cropped.scaled(
            target_size, target_size,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self._cache[cache_key] = scaled
        return scaled

    def get_available_states(self):
        return list(STATE_IMAGE_MAP.keys())

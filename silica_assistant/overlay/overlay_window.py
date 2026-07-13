import re
import time

from PySide6.QtCore import Qt, QTimer, QPoint, QPropertyAnimation, QEasingCurve, Property
from PySide6.QtGui import QPainter, QColor, QBitmap, QPixmap, QPolygon, QFont, QFontMetrics
from PySide6.QtWidgets import QApplication, QLabel, QWidget, QMenu, QGraphicsOpacityEffect

from silica_assistant.overlay.waifu_state import WaifuState
from silica_assistant.overlay.waifu_expression_controller import WaifuExpressionController
from silica_assistant.overlay.waifu_state_manager import WaifuStateManager

SIZE_GAME = 200
FADE_DURATION = 120
CHAR_OPACITY = 0.40
CHAR_OPACITY_TALK = 1.0
CHAR_OPACITY_IDLE = 0.08
IDLE_TIMEOUT_MS = 120_000

BUBBLE_STYLES = {
    "default": {
        "bg": "rgba(26, 10, 46, 240)",
        "color": "#FFD700",
        "border": "rgba(218, 165, 32, 220)",
    },
    "awareness": {
        "bg": "rgba(20, 30, 60, 240)",
        "color": "#87CEEB",
        "border": "rgba(100, 149, 237, 220)",
    },
    "error": {
        "bg": "rgba(60, 15, 15, 240)",
        "color": "#FF6B6B",
        "border": "rgba(200, 80, 80, 220)",
    },
    "success": {
        "bg": "rgba(15, 40, 20, 240)",
        "color": "#90EE90",
        "border": "rgba(80, 180, 100, 220)",
    },
    "thinking": {
        "bg": "rgba(30, 30, 40, 220)",
        "color": "#B0B0B0",
        "border": "rgba(120, 120, 140, 200)",
    },
}

BUBBLE_MIN_W = 160
BUBBLE_MAX_W = 380
BUBBLE_PAD_X = 36
BUBBLE_PAD_Y = 28


class OverlayWindow(QWidget):
    def __init__(self, main_window=None):
        super().__init__()
        self.main = main_window
        self._snap_enabled = True
        self._last_state: WaifuState | None = None
        self._bubble_text = ""
        self._bubble_persistent = False
        self._bubble_active = False
        self._bubble_style = "default"
        self._is_moving = False
        self._long_press_triggered = False
        self._press_pos = None
        self._initial_pos = None
        self._touch_start_time = 0
        self._display_w = 0
        self._display_h = 0
        self._tap_count = 0
        self._thinking_active = False
        self._thinking_base_text = ""
        self._bubble_anim = None
        self._char_anim = None

        self.expression_ctrl = WaifuExpressionController()
        self.state_mgr = WaifuStateManager()
        self.state_mgr.current_state = WaifuState.RELAX
        self.state_mgr.add_listener(lambda old, new: self._apply_expression_now())

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAutoFillBackground(False)
        self.setStyleSheet("OverlayWindow { background: transparent; }")

        self._current_pixmap = None
        self._build_ui()

        screen = QApplication.primaryScreen().geometry()
        self._display_w = screen.width()
        self._display_h = screen.height()
        self._target_x = self._display_w - self.width()
        self._target_y = self._display_h - self.height()
        self.move(self._target_x, self._target_y)

        self._double_tap_timer = QTimer(self)
        self._double_tap_timer.setSingleShot(True)
        self._double_tap_timer.setInterval(300)
        self._double_tap_timer.timeout.connect(self._on_single_tap)

        self._bubble_timer = QTimer(self)
        self._bubble_timer.timeout.connect(self._hide_bubble)
        self._bubble_timer.setSingleShot(True)

        self._typewriter_idx = 0
        self._typewriter_full = ""
        self._typewriter_timer = QTimer(self)
        self._typewriter_timer.timeout.connect(self._on_typewriter_tick)

        self._ellipsis_state = 0
        self._ellipsis_timer = QTimer(self)
        self._ellipsis_timer.timeout.connect(self._on_ellipsis_tick)

        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.timeout.connect(self._on_idle_timeout)
        self._idle_timer.start(IDLE_TIMEOUT_MS)

        QTimer.singleShot(1500, self._show_greeting)

    def _apply_mask(self):
        if self.width() < 1 or self.height() < 1:
            return
        from PySide6.QtGui import QPainterPath
        full = QBitmap(self.width(), self.height())
        full.clear()
        p = QPainter(full)
        if self._current_pixmap and not self._current_pixmap.isNull():
            m = self._current_pixmap.mask()
            if m and not m.isNull():
                p.drawPixmap(self._char_x, self._char_y, m)
        if self._bubble_active:
            bl = self.bubble_label
            if bl.text().strip():
                path = QPainterPath()
                r = 12
                bw = bl.width() + 12
                bh = bl.height() + 12
                bx = bl.x() - 6
                by = bl.y() - 6
                path.addRoundedRect(bx, by, bw, bh, r, r)
                p.setClipPath(path)
                p.fillRect(bx, by, bw, bh, Qt.color1)
                p.setClipping(False)
            bp = self.bubble_pointer
            p.fillRect(bp.x(), bp.y(), bp.width(), bp.height(), Qt.color1)
        p.end()
        self.setMask(full)

    def _build_ui(self):
        self._current_pixmap = self.expression_ctrl.get_pixmap("relax", SIZE_GAME)
        pix_w = self._current_pixmap.width()
        pix_h = self._current_pixmap.height()

        self._bubble_extra = 300
        self._char_x = self._bubble_extra
        self._char_y = 80

        win_w = pix_w + self._bubble_extra
        win_h = pix_h + self._char_y
        self.setFixedSize(win_w, win_h)

        self._bubble_y = 2

        self.bubble_label = QLabel(self)
        self.bubble_label.setObjectName("bubbleText")
        self._apply_bubble_style("default")
        self.bubble_label.setWordWrap(True)
        self.bubble_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.bubble_label.setMinimumWidth(BUBBLE_MIN_W)
        self.bubble_label.setMaximumWidth(BUBBLE_MAX_W)
        self.bubble_label.adjustSize()
        self.bubble_label.hide()

        self._bubble_opacity = QGraphicsOpacityEffect()
        self._bubble_opacity.setOpacity(1.0)
        self.bubble_label.setGraphicsEffect(self._bubble_opacity)

        self.bubble_pointer = QLabel(self)
        self.bubble_pointer.setObjectName("bubblePointer")
        self.bubble_pointer.setFixedSize(12, 8)
        self.bubble_pointer.setStyleSheet("background: transparent; border: none;")
        tri = QPixmap(12, 8)
        tri.fill(Qt.transparent)
        tp = QPainter(tri)
        tp.setBrush(QColor(218, 165, 32, 220))
        tp.setPen(Qt.NoPen)
        tp.drawPolygon(QPolygon([QPoint(0, 0), QPoint(6, 8), QPoint(12, 0)]))
        tp.end()
        self.bubble_pointer.setPixmap(tri)
        self.bubble_pointer.hide()

        self.char_label = QLabel(self)
        self.char_label.setObjectName("waifuImage")
        self.char_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.char_label.setFixedSize(pix_w, pix_h)
        self.char_label.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.char_label.setStyleSheet("background: transparent; border: none;")
        self.char_label.setPixmap(self._current_pixmap)
        self.char_label.move(self._char_x, self._char_y)

        self._char_opacity = CHAR_OPACITY
        self._char_opacity_effect = QGraphicsOpacityEffect()
        self._char_opacity_effect.setOpacity(CHAR_OPACITY)
        self.char_label.setGraphicsEffect(self._char_opacity_effect)

        self.bubble_label.raise_()
        self._apply_mask()

    def _apply_bubble_style(self, style_name: str):
        s = BUBBLE_STYLES.get(style_name, BUBBLE_STYLES["default"])
        self.bubble_label.setStyleSheet(f"""
            QLabel {{
                background-color: {s['bg']};
                color: {s['color']};
                border: 2px solid {s['border']};
                border-radius: 12px;
                padding: 14px 18px;
                font-size: 15px;
                font-weight: bold;
            }}
        """)

    @staticmethod
    def _strip_html(text: str) -> str:
        return re.sub(r'<[^>]+>', '', text)

    def _calc_dynamic_width(self, text: str) -> int:
        fm = QFontMetrics(self.bubble_label.font())
        text_w = fm.horizontalAdvance(self._strip_html(text)) + BUBBLE_PAD_X
        return max(BUBBLE_MIN_W, min(BUBBLE_MAX_W, int(text_w)))

    def _calc_adaptive_duration(self, text: str) -> int:
        words = text.split()
        word_count = len(words)
        base_ms = word_count * 700
        q_count = text.count('?') * 1000
        excl_count = text.count('!') * 500
        return max(3500, min(15000, base_ms + q_count + excl_count + 2000))

    def _apply_rich_formatting(self, text: str) -> str:
        s = BUBBLE_STYLES.get(self._bubble_style, BUBBLE_STYLES["default"])
        color = s["color"]
        text = re.sub(r'(\b\d+[\.,]?\d*\b)', rf'<span style="color:#FF6B6B">\1</span>', text)
        text = re.sub(r'[*]([^*]+)[*]', rf'<span style="color:#FFD700;text-decoration:underline">\1</span>', text)
        return text

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._bubble_active:
            bw = self.bubble_label.width()
            bx = (self.width() - bw) // 2
            self.bubble_label.move(bx, self._bubble_y)

    def _set_char_opacity(self, value: float):
        self._char_opacity = value
        self._char_opacity_effect.setOpacity(value)

    def _apply_expression_now(self):
        if not self.isVisible():
            return
        state_key = self.state_mgr.current_state.value
        self._current_pixmap = self.expression_ctrl.get_pixmap(state_key, SIZE_GAME)
        self.char_label.setPixmap(self._current_pixmap)
        target = CHAR_OPACITY_TALK if self._bubble_active or state_key in ("listen", "talk") else CHAR_OPACITY
        self._set_char_opacity(target)
        self._apply_mask()

    def _fade_char_to(self, target_alpha: float, duration_ms: int, callback=None):
        if hasattr(self, '_char_anim') and self._char_anim:
            try:
                self._char_anim.stop()
            except RuntimeError:
                pass
        anim = QPropertyAnimation(self._char_opacity_effect, b"opacity")
        anim.setDuration(duration_ms)
        anim.setStartValue(self._char_opacity_effect.opacity())
        anim.setEndValue(target_alpha)
        anim.setEasingCurve(QEasingCurve.Type.Linear)
        if callback:
            anim.finished.connect(callback)
        anim.start()
        self._char_anim = anim

    def mousePressEvent(self, event):
        self._reset_idle()
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_moving = False
            self._long_press_triggered = False
            self._press_pos = event.globalPosition().toPoint()
            self._initial_pos = QPoint(self.x(), self.y())
            self._touch_start_time = time.time() * 1000
            self._long_press_timer = QTimer(self)
            self._long_press_timer.setSingleShot(True)
            self._long_press_timer.timeout.connect(self._on_long_press)
            self._long_press_timer.start(600)
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton:
            dx = event.globalPosition().toPoint().x() - self._press_pos.x()
            dy = event.globalPosition().toPoint().y() - self._press_pos.y()
            if dx * dx + dy * dy > 400:
                self._is_moving = True

            new_x = self._initial_pos.x() + dx
            new_y = self._initial_pos.y() + dy
            max_x = self._display_w - self.width()
            max_y = self._display_h - self.height()
            new_x = max(0, min(new_x, max_x))
            new_y = max(0, min(new_y, max_y))
            self._target_x = new_x
            self._target_y = new_y
            self.move(new_x, new_y)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            dist = (event.globalPosition().toPoint() - self._press_pos).manhattanLength()

            if not self._is_moving and not self._long_press_triggered and dist < 20:
                if hasattr(self, '_long_press_timer') and self._long_press_timer:
                    self._long_press_timer.stop()
                self._tap_count += 1
                if self._tap_count == 1:
                    self._double_tap_timer.start()
                elif self._tap_count >= 2:
                    self._double_tap_timer.stop()
                    self._tap_count = 0
                    self._on_double_tap()
            elif self._is_moving and self._snap_enabled:
                self._snap_to_edge()

            event.accept()

    def _on_single_tap(self):
        self._reset_idle()
        self._tap_count = 0
        if not self.main or not self.main.voice_manager:
            return
        self.state_mgr.set_listen()
        self.show_bubble("Iya?")
        self.main.play_sound("pop")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        result = self.main.voice_manager.listen_once(timeout=5)
        if result:
            self.state_mgr.set_talk()
            self.show_bubble(f"{result}")
            if self.main.command_manager:
                self.main.command_manager.execute(result, from_voice=True)
            QTimer.singleShot(2000, lambda: self.state_mgr.set_relax())
        else:
            self.state_mgr.set_relax()
            self.show_bubble("Hmph, aku nggak denger apa-apa...")
            QTimer.singleShot(2000, self._hide_bubble)

    def _on_double_tap(self):
        self._reset_idle()
        if not self.main:
            return
        self.state_mgr.set_surprise()
        self.show_bubble("Melihat...", style="thinking")
        self.main.play_sound("pop")
        if self.main.command_manager:
            from silica_assistant.core.actions.action import GameComment
            action = GameComment(context="", raw_input="komentar")
            self.main.command_manager.action_executor.execute(action)
        QTimer.singleShot(3000, lambda: self.state_mgr.set_relax())

    def _on_long_press(self):
        if self._is_moving or self._long_press_triggered:
            return
        if time.time() * 1000 - self._touch_start_time < 600:
            return
        self._long_press_triggered = True
        self._on_single_tap()

    def _snap_to_edge(self):
        cx = self._target_x + self.width() // 2
        mid = self._display_w // 2
        target_x = 0 if cx < mid else self._display_w - self.width()
        target_y = self._display_h - self.height()

        anim = QPropertyAnimation(self, b"pos")
        anim.setDuration(200)
        anim.setStartValue(QPoint(self.x(), self.y()))
        anim.setEndValue(QPoint(target_x, target_y))
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._snap_anim = anim
        self._target_x = target_x
        self._target_y = target_y

    def _move_to_position(self, position: str):
        if not position:
            return
        pos = position.lower().strip()

        h = "tengah"
        v = "tengah"
        if "kiri" in pos:
            h = "kiri"
        elif "kanan" in pos:
            h = "kanan"
        if "atas" in pos:
            v = "atas"
        elif "bawah" in pos:
            v = "bawah"

        margin = 20
        if h == "kiri":
            target_x = margin
        elif h == "kanan":
            target_x = self._display_w - self.width() - margin
        else:
            target_x = (self._display_w - self.width()) // 2

        if v == "atas":
            target_y = margin
        elif v == "bawah":
            target_y = self._display_h - self.height() - margin
        else:
            target_y = (self._display_h - self.height()) // 2

        target_x = max(margin, min(target_x, self._display_w - self.width() - margin))
        target_y = max(margin, min(target_y, self._display_h - self.height() - margin))

        anim = QPropertyAnimation(self, b"pos")
        anim.setDuration(300)
        anim.setStartValue(QPoint(self.x(), self.y()))
        anim.setEndValue(QPoint(target_x, target_y))
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._move_anim = anim
        self._target_x = target_x
        self._target_y = target_y

    def move_overlay(self, x: int, y: int):
        anim = QPropertyAnimation(self, b"pos")
        anim.setDuration(300)
        anim.setStartValue(QPoint(self.x(), self.y()))
        anim.setEndValue(QPoint(x, y))
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._move_anim = anim
        self._target_x = x
        self._target_y = y

    def move_to_position(self, position: str):
        self._move_to_position(position)

    def move_to_coordinate(self, x_pct: float, y_pct: float):
        margin = 10
        ow, oh = self.width(), self.height()
        target_x = int(x_pct * (self._display_w - ow))
        target_y = int(y_pct * (self._display_h - oh))
        target_x = max(margin, min(target_x, self._display_w - ow - margin))
        target_y = max(margin, min(target_y, self._display_h - oh - margin))
        anim = QPropertyAnimation(self, b"pos")
        anim.setDuration(400)
        anim.setStartValue(QPoint(self.x(), self.y()))
        anim.setEndValue(QPoint(target_x, target_y))
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._move_anim = anim
        self._target_x = target_x
        self._target_y = target_y

    def show_bubble(self, text: str, persistent: bool = False, style: str = "default"):
        self._ellipsis_timer.stop()
        self._thinking_active = False
        self._typewriter_timer.stop()
        self._bubble_timer.stop()
        self._bubble_text = text
        self._bubble_persistent = persistent
        self._bubble_active = True
        self._bubble_style = style

        self._apply_bubble_style(style)
        self._apply_pointer_color(style)

        self._typewriter_idx = 0
        self._typewriter_full = text

        self.bubble_label.setText("")
        self._position_bubble_now()
        self.bubble_label.show()
        self.bubble_pointer.show()
        self.char_label.raise_()

        self._bubble_opacity.setOpacity(0.0)
        self._animate_bubble_in()

        self._set_char_opacity(CHAR_OPACITY_TALK)
        self._reset_idle()

        if not text:
            self._typewriter_timer.stop()
            return

        if len(text) < 5:
            self.bubble_label.setText(text)
            self._position_bubble_now()
            self._apply_mask()
            if not self._bubble_persistent:
                dur = self._calc_adaptive_duration(text)
                self._bubble_timer.start(dur)
        else:
            self._typewriter_timer.start(20)

    def _apply_pointer_color(self, style: str):
        s = BUBBLE_STYLES.get(style, BUBBLE_STYLES["default"])
        border_str = s["border"]
        m = re.search(r'rgba?\((\d+),\s*(\d+),\s*(\d+)', border_str)
        if m:
            r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
            tri = QPixmap(12, 8)
            tri.fill(Qt.transparent)
            tp = QPainter(tri)
            tp.setBrush(QColor(r, g, b, 220))
            tp.setPen(Qt.NoPen)
            tp.drawPolygon(QPolygon([QPoint(0, 0), QPoint(6, 8), QPoint(12, 0)]))
            tp.end()
            self.bubble_pointer.setPixmap(tri)

    def _animate_bubble_in(self):
        if self._bubble_anim:
            try:
                self._bubble_anim.stop()
            except RuntimeError:
                pass
        anim = QPropertyAnimation(self._bubble_opacity, b"opacity")
        anim.setDuration(200)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._bubble_anim = anim

    def _animate_bubble_out(self, callback=None):
        if self._bubble_anim:
            try:
                self._bubble_anim.stop()
            except RuntimeError:
                pass
        anim = QPropertyAnimation(self._bubble_opacity, b"opacity")
        anim.setDuration(150)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.InCubic)
        if callback:
            anim.finished.connect(callback)
        anim.start()
        self._bubble_anim = anim

    def _position_bubble_now(self):
        text = self.bubble_label.text().strip()
        plain = self._strip_html(text)
        if plain:
            bw = self._calc_dynamic_width(plain)
        else:
            bw = BUBBLE_MIN_W
        self.bubble_label.setFixedWidth(bw)

        fm = QFontMetrics(self.bubble_label.font())
        content_w = max(1, bw - BUBBLE_PAD_X)
        rect = fm.boundingRect(0, 0, content_w, 10000, Qt.TextWordWrap, plain)
        bh = max(40, rect.height() + BUBBLE_PAD_Y + 10)
        self.bubble_label.setFixedHeight(bh)

        bubble_bottom = self._char_y - 5
        bubble_y = bubble_bottom - bh
        if bubble_y < 2:
            bubble_y = 2
        bx = (self.width() - bw) // 2
        self.bubble_label.move(bx, bubble_y)
        self.bubble_pointer.move(bx + bw // 2 - 6, bubble_bottom)
        self._apply_mask()

    def show_thinking(self, base_text: str = "Mmmm...", style: str = "thinking"):
        self._ellipsis_timer.stop()
        self._typewriter_timer.stop()
        self._bubble_timer.stop()
        self._thinking_active = True
        self._thinking_base_text = base_text
        self._bubble_style = style
        self._ellipsis_state = 0

        self._apply_bubble_style(style)
        self._apply_pointer_color(style)

        self.bubble_label.setText(base_text + ".")
        self._position_bubble_now()
        self._bubble_opacity.setOpacity(0.0)
        self.bubble_label.show()
        self.bubble_pointer.show()
        self._animate_bubble_in()
        self._set_char_opacity(CHAR_OPACITY_TALK)
        self._apply_mask()
        self._reset_idle()
        self._ellipsis_timer.start(500)

    def _on_ellipsis_tick(self):
        if not self._thinking_active:
            self._ellipsis_timer.stop()
            return
        self._ellipsis_state = (self._ellipsis_state + 1) % 4
        dots = "." * (self._ellipsis_state + 1)
        self.bubble_label.setText(self._thinking_base_text + dots)
        self._position_bubble_now()

    def _on_typewriter_tick(self):
        idx = self._typewriter_idx
        full = self._typewriter_full
        if idx < len(full):
            self.bubble_label.setText(full[:idx + 1])
            self._position_bubble_now()
            self._typewriter_idx = idx + 1
            ch = full[idx]
            length = len(full)
            if length > 40:
                delay = 15
            elif length > 15:
                delay = 22
            else:
                delay = 30
            if ch in ".!?,":
                delay = 120
            elif ch in ";:":
                delay = 60
            self._typewriter_timer.start(delay)
        else:
            self._typewriter_timer.stop()
            rich = self._apply_rich_formatting(full)
            self.bubble_label.setText(rich)
            self._position_bubble_now()
            self._apply_mask()
            if not self._bubble_persistent:
                duration = self._calc_adaptive_duration(full)
                self._bubble_timer.start(duration)

    def set_bubble_text(self, text: str):
        self._typewriter_timer.stop()
        self._bubble_text = text
        self._bubble_active = True
        self.bubble_label.setText(text)
        self._position_bubble_now()
        if not self.bubble_label.isVisible():
            self.bubble_label.show()

    def stream_token(self, token: str):
        self.set_bubble_text(self._bubble_text + token)

    def finalize_stream(self, final_text: str):
        self.set_bubble_text(final_text)
        if not self._bubble_persistent:
            duration = self._calc_adaptive_duration(final_text)
            self._bubble_timer.start(duration)

    def _reset_idle(self):
        self._set_char_opacity(CHAR_OPACITY_TALK)
        self._idle_timer.stop()
        self._idle_timer.start(IDLE_TIMEOUT_MS)

    def _on_idle_timeout(self):
        if self._bubble_active:
            return
        self._fade_char_to(CHAR_OPACITY_IDLE, 2000)

    def _hide_bubble(self):
        self._ellipsis_timer.stop()
        self._thinking_active = False
        self._typewriter_timer.stop()
        self._bubble_timer.stop()
        self._animate_bubble_out(callback=self._hide_bubble_now)

    def _hide_bubble_now(self):
        self._bubble_active = False
        self.bubble_label.hide()
        self.bubble_pointer.hide()
        self._apply_mask()
        self._set_char_opacity(CHAR_OPACITY)

    def _show_greeting(self):
        hour = time.localtime().tm_hour
        if hour < 12:
            greet = "Selamat pagi"
        elif hour < 15:
            greet = "Selamat siang"
        elif hour < 18:
            greet = "Selamat sore"
        else:
            greet = "Selamat malam"
        self.show_bubble(f"{greet}~ Hmph. Ada perlu apa?")
        QTimer.singleShot(5000, self._hide_bubble)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet("background-color: #16213e; color: #e0e0e0; border: 1px solid #0f3460;")

        show_action = menu.addAction("Show Main Window")
        show_action.triggered.connect(lambda: self.main.show() if self.main else None)

        voice_action = menu.addAction("Voice")
        voice_action.triggered.connect(self._on_single_tap)

        menu.addSeparator()
        close_action = menu.addAction("Close Overlay")
        close_action.triggered.connect(self.close)

        menu.exec(event.globalPos())

    def set_state(self, state: WaifuState):
        self.state_mgr.current_state = state

    def set_state_key(self, key: str):
        try:
            state = WaifuState(key)
            self.set_state(state)
        except ValueError:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        self._last_state = None
        self._set_char_opacity(CHAR_OPACITY)
        QTimer.singleShot(0, self._apply_expression_now)

    def hideEvent(self, event):
        super().hideEvent(event)

    def _on_wake_status(self, active: bool):
        pass

    def closeEvent(self, event):
        super().closeEvent(event)

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QGridLayout, QFrame,
)

from silica_assistant.overlay.waifu_expression_controller import (
    WaifuExpressionController, STATE_BUBBLE_TEXT
)


class FaceScreen(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self.expression_ctrl = WaifuExpressionController()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        title = QLabel("Ekspresi Yami")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #FFD700;")
        layout.addWidget(title)

        desc = QLabel("Klik salah satu untuk menampilkan ekspresi di overlay + bubble text")
        desc.setStyleSheet("font-size: 13px; color: #b0a0c0;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        grid_widget = QWidget()
        grid_widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        grid_widget.setStyleSheet("background: transparent;")
        grid = QGridLayout(grid_widget)
        grid.setSpacing(16)

        states = self.expression_ctrl.get_available_states()

        for i, key in enumerate(states):
            row, col = divmod(i, 3)

            card = QFrame()
            card.setObjectName("faceCard")
            card.setFixedSize(200, 260)
            card.setStyleSheet("""
                #faceCard {
                    background-color: #1a0a2e;
                    border: 2px solid #DAA520;
                    border-radius: 12px;
                    padding: 8px;
                }
                #faceCard:hover {
                    background-color: #2d1b4e;
                    border-color: #FFD700;
                }
            """)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(8, 8, 8, 8)
            card_layout.setSpacing(6)
            card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

            label = key.capitalize()
            name_label = QLabel(label)
            name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #FFD700; border: none;")
            card_layout.addWidget(name_label)

            pixmap = self.expression_ctrl.get_pixmap(key, 140)
            if pixmap and not pixmap.isNull():
                img_label = QLabel()
                img_label.setPixmap(pixmap)
                img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                img_label.setFixedSize(150, 150)
                img_label.setStyleSheet("border: none; background: transparent;")
                card_layout.addWidget(img_label)
            else:
                placeholder = QLabel("[no image]")
                placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
                placeholder.setFixedSize(150, 150)
                placeholder.setStyleSheet("border: 1px dashed #555; color: #888; font-size: 12px; border-radius: 8px; background: transparent;")
                card_layout.addWidget(placeholder)

            bubble_text = STATE_BUBBLE_TEXT.get(key, "")
            text_preview = QLabel(bubble_text)
            text_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            text_preview.setWordWrap(True)
            text_preview.setStyleSheet("font-size: 11px; color: #d0c0e0; font-style: italic; border: none; padding: 2px;")
            text_preview.setFixedHeight(36)
            card_layout.addWidget(text_preview)

            btn = QPushButton("Tampilkan")
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #DAA520;
                    color: #0d0015;
                    border: none;
                    border-radius: 6px;
                    padding: 6px;
                    font-size: 12px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #FFD700;
                }
            """)
            btn.clicked.connect(lambda _, k=key, bt=bubble_text: self._show_expression(k, bt))
            card_layout.addWidget(btn)

            grid.addWidget(card, row, col)

        scroll.setWidget(grid_widget)
        layout.addWidget(scroll, 1)

    def _show_expression(self, state_key: str, bubble_text: str):
        if self.main.overlay_window:
            self.main.overlay_window.set_state_key(state_key)
            self.main.overlay_window.show_bubble(bubble_text, persistent=True)
            QTimer.singleShot(8000, self.main.overlay_window._hide_bubble)

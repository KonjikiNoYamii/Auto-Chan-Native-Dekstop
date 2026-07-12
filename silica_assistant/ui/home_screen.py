from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy, QLineEdit, QTextEdit,
)

from silica_assistant.core.overlay.overlay_event_bus import OverlayEventBus


class HomeScreen(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self._bubbles: list[str] = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header
        header = QLabel("Silica Assistant Desktop")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #FFD700; padding: 10px 0;")
        layout.addWidget(header)

        # Status row
        status_frame = QFrame()
        status_frame.setStyleSheet("background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 10px; padding: 12px;")
        status_layout = QHBoxLayout(status_frame)

        self.status_label = QLabel("Status: Ready (^-^)")
        self.status_label.setStyleSheet("font-size: 14px; color: #f0e6d0;")
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()

        self.affinity_label = QLabel("Affinity: 50")
        self.affinity_label.setStyleSheet("font-size: 14px; color: #FFD700; padding: 0 12px;")
        status_layout.addWidget(self.affinity_label)

        self.level_label = QLabel("Lv.1")
        self.level_label.setStyleSheet("font-size: 14px; color: #FFD700;")
        status_layout.addWidget(self.level_label)

        layout.addWidget(status_frame)

        # Quick actions
        actions_label = QLabel("Quick Actions")
        actions_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f0e6d0; padding: 12px 0 8px 0;")
        layout.addWidget(actions_label)

        actions_frame = QFrame()
        actions_frame.setStyleSheet("background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 10px; padding: 12px;")
        actions_layout = QHBoxLayout(actions_frame)

        btn_spotify = QPushButton("Spotify")
        btn_youtube = QPushButton("YouTube")
        btn_browser = QPushButton("Browser")
        btn_overlay = QPushButton("Waifu")
        btn_mic = QPushButton("Voice")

        btn_spotify.clicked.connect(lambda: self.main.command_manager.execute("spotify"))
        btn_youtube.clicked.connect(lambda: self.main.command_manager.execute("youtube"))
        btn_browser.clicked.connect(lambda: self.main.command_manager.execute("browser"))
        btn_overlay.clicked.connect(lambda: self.main.signals.overlay_state.emit(True))
        btn_mic.clicked.connect(self._toggle_voice)

        for b in [btn_spotify, btn_youtube, btn_browser, btn_overlay, btn_mic]:
            b.setStyleSheet("""
                QPushButton {
                    background-color: #2d1b4e;
                    border: 1px solid #DAA520;
                    border-radius: 8px;
                    padding: 12px 18px;
                    font-size: 14px;
                    min-width: 100px;
                }
                QPushButton:hover { background-color: #DAA520; color: #0d0015; }
            """)
        actions_layout.addWidget(btn_spotify)
        actions_layout.addWidget(btn_youtube)
        actions_layout.addWidget(btn_browser)
        actions_layout.addWidget(btn_overlay)
        actions_layout.addWidget(btn_mic)

        layout.addWidget(actions_frame)

        # Command input
        input_label = QLabel("Command")
        input_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f0e6d0; padding: 12px 0 8px 0;")
        layout.addWidget(input_label)

        input_layout = QHBoxLayout()
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Ketik perintah... (contoh: silica buka spotify)")
        self.cmd_input.returnPressed.connect(self._execute_command)
        self.cmd_input.setStyleSheet("font-size: 14px; padding: 10px;")
        input_layout.addWidget(self.cmd_input, 1)

        btn_send = QPushButton("Kirim")
        btn_send.setStyleSheet("""
            QPushButton {
                background-color: #DAA520; border-radius: 8px; padding: 10px 24px;
                font-size: 14px; font-weight: bold; color: #0d0015;
            }
            QPushButton:hover { background-color: #FFD700; color: #0d0015; }
        """)
        btn_send.clicked.connect(self._execute_command)
        input_layout.addWidget(btn_send)

        layout.addLayout(input_layout)

        # Bubble output
        bubble_label = QLabel("Messages")
        bubble_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #f0e6d0; padding: 12px 0 8px 0;")
        layout.addWidget(bubble_label)

        self.bubble_area = QTextEdit()
        self.bubble_area.setReadOnly(True)
        self.bubble_area.setStyleSheet("""
            background-color: #1a0a2e; border: 1px solid #DAA520;
            border-radius: 10px; padding: 14px; font-size: 15px;
            color: #f0e6d0;
        """)
        self.bubble_area.setMaximumHeight(280)
        layout.addWidget(self.bubble_area, 1)

    def _execute_command(self):
        text = self.cmd_input.text().strip()
        if text:
            self.cmd_input.clear()
            self.add_bubble(f"You> {text}")
            self.main.command_manager.execute(text, from_voice=False)

    def _toggle_voice(self):
        if self.main.voice_manager._listening:
            self.main.voice_manager.stop_listening()
            self.add_bubble("Voice recognition stopped")
        else:
            self.main.voice_manager.start_listening(
                on_result=self._on_voice,
                on_error=lambda e: self.add_bubble(f"Voice Error: {e}")
            )
            self.add_bubble("Listening...")

    def _on_voice(self, text: str):
        self.add_bubble(f"> {text}")
        self.main.command_manager.execute(text, from_voice=True)

    def add_bubble(self, message: str):
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        self._bubbles.append(message)
        self.bubble_area.append(f"[{ts}] {message}")
        scrollbar = self.bubble_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def update_status(self):
        m = self.main.mood_manager
        self.affinity_label.setText(f"Affinity: {m.affinity}")
        self.level_label.setText(f"Lv.{m.level} ({m.xp}/{m.xp_to_next_level} XP)")

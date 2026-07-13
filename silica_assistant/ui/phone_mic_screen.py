"""
PhoneMicScreen — Dedicated phone microphone management screen.
Beautiful, clear UI with status, connection info, volume meter, and instructions.
"""

import socket
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QFrame, QScrollArea, QProgressBar,
)

GROUP_STYLE = """
    QGroupBox {
        background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 10px;
        padding: 16px; font-size: 16px; font-weight: bold; color: #FFD700; margin-top: 8px;
    }
    QGroupBox::title { subcontrol-origin: margin; padding: 0 8px; }
"""

STATUS_STYLE = """
    QLabel {
        font-size: 15px; font-weight: bold; padding: 8px 16px; border-radius: 8px;
        background-color: #1a0a2e; border: 1px solid #555;
    }
"""


class PhoneMicScreen(QWidget):
    status_changed = Signal(str)

    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self._build_ui()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._refresh_status)
        self._refresh_timer.start(1000)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        # Header
        header = QLabel("Phone Mic")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #FFD700;")
        root.addWidget(header)

        subtitle = QLabel("Gunakan HP sebagai microphone wireless untuk PC")
        subtitle.setStyleSheet("color: #b8860b; font-size: 13px; margin-bottom: 8px;")
        root.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none;")
        scroll_w = QWidget()
        col = QVBoxLayout(scroll_w)
        col.setSpacing(14)

        # ─── Status Card ───
        self.status_card = QFrame()
        self.status_card.setStyleSheet("""
            QFrame { background-color: #1a0a2e; border: 2px solid #555; border-radius: 12px; padding: 20px; }
        """)
        card_layout = QVBoxLayout(self.status_card)

        row_top = QHBoxLayout()

        self.status_dot = QLabel("\u25cf")
        self.status_dot.setStyleSheet("color: #555; font-size: 28px;")
        self.status_dot.setFixedWidth(40)
        row_top.addWidget(self.status_dot)

        self.status_label = QLabel("Disconnected")
        self.status_label.setStyleSheet("color: #999; font-size: 20px; font-weight: bold;")
        row_top.addWidget(self.status_label)
        row_top.addStretch()

        self.client_count_label = QLabel("0 client")
        self.client_count_label.setStyleSheet("color: #888; font-size: 13px;")
        row_top.addWidget(self.client_count_label)
        card_layout.addLayout(row_top)

        self.volume_bar = QProgressBar()
        self.volume_bar.setRange(0, 100)
        self.volume_bar.setValue(0)
        self.volume_bar.setTextVisible(False)
        self.volume_bar.setFixedHeight(6)
        self.volume_bar.setStyleSheet("""
            QProgressBar { background-color: #2d1b4e; border: none; border-radius: 3px; }
            QProgressBar::chunk { background-color: #4CAF50; border-radius: 3px; }
        """)
        card_layout.addWidget(self.volume_bar)

        self.detail_label = QLabel("")
        self.detail_label.setStyleSheet("color: #888; font-size: 12px;")
        card_layout.addWidget(self.detail_label)

        col.addWidget(self.status_card)

        # ─── Server Controls ───
        ctrl_frame = QFrame()
        ctrl_frame.setStyleSheet(GROUP_STYLE)
        ctrl_layout = QVBoxLayout(ctrl_frame)

        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Port:"))
        self.port_edit = QLineEdit("8765")
        self.port_edit.setMaximumWidth(100)
        self.port_edit.setStyleSheet("""
            QLineEdit { background-color: #2d1b4e; color: #f0e6d0; border: 1px solid #DAA520;
                         border-radius: 4px; padding: 6px 12px; font-size: 14px; }
        """)
        port_row.addWidget(self.port_edit)
        port_row.addStretch()
        ctrl_layout.addLayout(port_row)

        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("Start Server")
        self.start_btn.setStyleSheet("""
            QPushButton { background-color: #4CAF50; border-radius: 8px; padding: 12px 24px;
                          font-size: 15px; font-weight: bold; color: white; }
            QPushButton:hover { background-color: #45a049; }
            QPushButton:disabled { background-color: #333; color: #666; }
        """)
        self.start_btn.clicked.connect(self._on_start)
        btn_row.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop Server")
        self.stop_btn.setStyleSheet("""
            QPushButton { background-color: #F44336; border-radius: 8px; padding: 12px 24px;
                          font-size: 15px; font-weight: bold; color: white; }
            QPushButton:hover { background-color: #d32f2f; }
            QPushButton:disabled { background-color: #333; color: #666; }
        """)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._on_stop)
        btn_row.addWidget(self.stop_btn)
        ctrl_layout.addLayout(btn_row)

        self.server_url_label = QLabel("")
        self.server_url_label.setStyleSheet("color: #4CAF50; font-size: 13px; font-weight: bold;")
        self.server_url_label.setWordWrap(True)
        ctrl_layout.addWidget(self.server_url_label)

        col.addWidget(ctrl_frame)

        # ─── How to Connect ───
        how_frame = QFrame()
        how_frame.setStyleSheet(GROUP_STYLE)
        how_layout = QVBoxLayout(how_frame)
        how_layout.setSpacing(10)

        how_title = QLabel("Cara Menghubungkan")
        how_title.setStyleSheet("color: #FFD700; font-size: 16px; font-weight: bold;")
        how_layout.addWidget(how_title)

        steps = [
            "1.  Tekan Start Server di atas",
            "2.  Buka app PhoneMic di HP Android",
            "3.  Ketik IP PC dan port yang sama",
            "4.  Tekan Connect",
            "5.  Bicara lewat HP, overlay akan merespon",
        ]
        for s in steps:
            lbl = QLabel(s)
            lbl.setStyleSheet("color: #f0e6d0; font-size: 14px; padding-left: 8px;")
            how_layout.addWidget(lbl)

        col.addWidget(how_frame)

        # ─── Notes ───
        note_frame = QFrame()
        note_frame.setStyleSheet(GROUP_STYLE)
        note_layout = QVBoxLayout(note_frame)

        notes = [
            "Pastikan HP dan PC terhubung ke WiFi yang sama",
            "Jika tidak bisa connect, cek firewall PC",
            "Aplikasi Android sudah terinstall otomatis via ADB",
        ]
        for n in notes:
            lbl = QLabel("\u2022  " + n)
            lbl.setStyleSheet("color: #b8860b; font-size: 13px;")
            note_layout.addWidget(lbl)

        col.addWidget(note_frame)
        col.addStretch()

        scroll.setWidget(scroll_w)
        root.addWidget(scroll, 1)

    def _refresh_status(self):
        mic = self.main.phone_mic
        if not mic:
            return

        status = mic.get_status()
        running = status["running"]
        clients = status["connected_clients"]
        qsize = status["queue_size"]

        if running and clients > 0:
            self.status_dot.setStyleSheet("color: #4CAF50; font-size: 28px;")
            self.status_label.setText("Streaming")
            self.status_label.setStyleSheet("color: #4CAF50; font-size: 20px; font-weight: bold;")
            self.client_count_label.setText(f"{clients} client connected")
        elif running:
            self.status_dot.setStyleSheet("color: #FFC107; font-size: 28px;")
            self.status_label.setText("Waiting for phone...")
            self.status_label.setStyleSheet("color: #FFC107; font-size: 20px; font-weight: bold;")
            self.client_count_label.setText("0 client — buka app di HP")
        else:
            self.status_dot.setStyleSheet("color: #555; font-size: 28px;")
            self.status_label.setText("Disconnected")
            self.status_label.setStyleSheet("color: #999; font-size: 20px; font-weight: bold;")
            self.client_count_label.setText("")

        self.detail_label.setText(f"Queue: {qsize} chunks  |  Port: {status['port']}")

    def _on_start(self):
        port = self.port_edit.text().strip()
        port_int = int(port) if port.isdigit() else 8765
        self.main.config["phone_mic_port"] = port_int
        self.main.config["phone_mic_enabled"] = "true"
        self.main.start_phone_mic(port_int)

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.port_edit.setEnabled(False)

        ip = self._get_lan_ip()
        url = f"ws://{ip}:{port_int}/audio"
        self.server_url_label.setText(f"Server: {url}")
        self.server_url_label.setStyleSheet("color: #4CAF50; font-size: 13px; font-weight: bold;")

    def _on_stop(self):
        self.main.stop_phone_mic()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.port_edit.setEnabled(True)
        self.server_url_label.setText("")

    def _get_lan_ip(self) -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "localhost"

"""
PhoneMicScreen — Dedicated phone microphone management screen.
"""

import socket
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QFrame, QScrollArea, QProgressBar,
)


GROUP_STYLE = """
    QFrame {
        background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 10px;
        padding: 16px; margin-top: 8px;
    }
"""


class PhoneMicScreen(QWidget):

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
        root.setSpacing(12)

        header = QLabel("Phone Mic")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #FFD700;")
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none;")
        sw = QWidget()
        col = QVBoxLayout(sw)
        col.setSpacing(12)

        # ─── Status Card ───
        status_frame = QFrame()
        status_frame.setStyleSheet(GROUP_STYLE)
        status_layout = QVBoxLayout(status_frame)

        row = QHBoxLayout()
        self.status_dot = QLabel("\u25cf")
        self.status_dot.setStyleSheet("color: #555; font-size: 24px;")
        self.status_dot.setFixedWidth(32)
        row.addWidget(self.status_dot)
        self.status_label = QLabel("Disconnected")
        self.status_label.setStyleSheet("color: #666; font-size: 18px; font-weight: bold;")
        row.addWidget(self.status_label)
        row.addStretch()
        self.client_label = QLabel("")
        self.client_label.setStyleSheet("color: #888; font-size: 12px;")
        row.addWidget(self.client_label)
        status_layout.addLayout(row)

        self.volume_bar = QProgressBar()
        self.volume_bar.setRange(0, 100)
        self.volume_bar.setValue(0)
        self.volume_bar.setTextVisible(False)
        self.volume_bar.setFixedHeight(4)
        self.volume_bar.setStyleSheet("""
            QProgressBar { background-color: #2d1b4e; border: none; border-radius: 2px; }
            QProgressBar::chunk { background-color: #4CAF50; border-radius: 2px; }
        """)
        status_layout.addWidget(self.volume_bar)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #F44336; font-size: 12px;")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        status_layout.addWidget(self.error_label)

        self.detail_label = QLabel("")
        self.detail_label.setStyleSheet("color: #666; font-size: 11px;")
        status_layout.addWidget(self.detail_label)

        col.addWidget(status_frame)

        # ─── PC IP (big, prominent) ───
        ip_frame = QFrame()
        ip_frame.setStyleSheet(GROUP_STYLE)
        ip_layout = QVBoxLayout(ip_frame)

        ip_hint = QLabel("IP PC kamu:")
        ip_hint.setStyleSheet("color: #b8860b; font-size: 12px;")
        ip_layout.addWidget(ip_hint)

        self.pc_ip_label = QLabel(self._get_lan_ip())
        self.pc_ip_label.setStyleSheet("color: #4CAF50; font-size: 28px; font-weight: bold; font-family: monospace;")
        self.pc_ip_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        ip_layout.addWidget(self.pc_ip_label)

        copy_hint = QLabel("IP ini harus dimasukkan di app PhoneMic di HP")
        copy_hint.setStyleSheet("color: #888; font-size: 12px;")
        ip_layout.addWidget(copy_hint)

        col.addWidget(ip_frame)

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
            QPushButton { background-color: #4CAF50; border-radius: 8px; padding: 14px 32px;
                          font-size: 16px; font-weight: bold; color: white; }
            QPushButton:hover { background-color: #45a049; }
            QPushButton:disabled { background-color: #333; color: #666; }
        """)
        self.start_btn.clicked.connect(self._on_start)
        btn_row.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop Server")
        self.stop_btn.setStyleSheet("""
            QPushButton { background-color: #F44336; border-radius: 8px; padding: 14px 32px;
                          font-size: 16px; font-weight: bold; color: white; }
            QPushButton:hover { background-color: #d32f2f; }
            QPushButton:disabled { background-color: #333; color: #666; }
        """)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._on_stop)
        btn_row.addWidget(self.stop_btn)
        ctrl_layout.addLayout(btn_row)

        col.addWidget(ctrl_frame)

        # ─── How to Connect ───
        how_frame = QFrame()
        how_frame.setStyleSheet(GROUP_STYLE)
        how_layout = QVBoxLayout(how_frame)

        how_title = QLabel("Cara Menghubungkan")
        how_title.setStyleSheet("color: #FFD700; font-size: 15px; font-weight: bold;")
        how_layout.addWidget(how_title)

        steps = [
            "1.  Tekan Start Server di atas",
            "2.  Buka app PhoneMic di HP Android",
            "3.  Masukkan IP PC yang tertera di atas",
            "4.  Tekan Connect",
            "5.  Bicara lewat HP, Silica akan merespon",
        ]
        for s in steps:
            lbl = QLabel(s)
            lbl.setStyleSheet("color: #f0e6d0; font-size: 13px; padding-left: 4px;")
            how_layout.addWidget(lbl)

        col.addWidget(how_frame)

        # ─── Notes ───
        note_frame = QFrame()
        note_frame.setStyleSheet(GROUP_STYLE)
        note_layout = QVBoxLayout(note_frame)

        for n in [
            "Pastikan HP dan PC di WiFi yang sama",
            "Jika gagal connect, cek firewall PC (port harus terbuka)",
            "App Android sudah terinstall via ADB",
        ]:
            lbl = QLabel("\u2022  " + n)
            lbl.setStyleSheet("color: #b8860b; font-size: 12px;")
            note_layout.addWidget(lbl)

        col.addWidget(note_frame)
        col.addStretch()

        scroll.setWidget(sw)
        root.addWidget(scroll, 1)

    def _refresh_status(self):
        mic = self.main.phone_mic
        if not mic:
            return

        status = mic.get_status()
        running = status["running"]
        clients = status["connected_clients"]
        qsize = status["queue_size"]
        error = status.get("error")

        if error and not running:
            self.status_dot.setStyleSheet("color: #F44336; font-size: 24px;")
            self.status_label.setText("Server Error")
            self.status_label.setStyleSheet("color: #F44336; font-size: 18px; font-weight: bold;")
            self.error_label.setText(error)
            self.error_label.setVisible(True)
            self.client_label.setText("")
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
        elif running and clients > 0:
            self.status_dot.setStyleSheet("color: #4CAF50; font-size: 24px;")
            self.status_label.setText("Streaming")
            self.status_label.setStyleSheet("color: #4CAF50; font-size: 18px; font-weight: bold;")
            self.error_label.setVisible(False)
            self.client_label.setText(f"{clients} client")
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
        elif running:
            self.status_dot.setStyleSheet("color: #FFC107; font-size: 24px;")
            self.status_label.setText("Menunggu HP...")
            self.status_label.setStyleSheet("color: #FFC107; font-size: 18px; font-weight: bold;")
            self.error_label.setVisible(False)
            self.client_label.setText("buka PhoneMic di HP")
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
        else:
            self.status_dot.setStyleSheet("color: #555; font-size: 24px;")
            self.status_label.setText("Stopped")
            self.status_label.setStyleSheet("color: #666; font-size: 18px; font-weight: bold;")
            self.error_label.setVisible(False)
            self.client_label.setText("")
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)

        self.detail_label.setText(f"Queue: {qsize} chunks  |  Port: {status['port']}")

    def _on_start(self):
        port = self.port_edit.text().strip()
        port_int = int(port) if port.isdigit() else 8765
        self.main.config["phone_mic_port"] = port_int
        self.main.config["phone_mic_enabled"] = "true"
        self.main.start_phone_mic(port_int)

    def _on_stop(self):
        self.main.stop_phone_mic()

    def _get_lan_ip(self) -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

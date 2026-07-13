from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QCheckBox, QFrame, QScrollArea, QTextEdit,
    QComboBox, QSlider, QGroupBox, QStackedWidget,
)

from silica_assistant.core.config.assistant_config import AssistantConfig
from silica_assistant.database import load_config, save_config


class SettingsScreen(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self._build_ui()
        self._load_settings()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        header = QLabel("Settings")
        header.setStyleSheet("font-size: 22px; font-weight: bold; color: #FFD700; padding-bottom: 10px;")
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none;")
        scroll_widget = QWidget()
        s_layout = QVBoxLayout(scroll_widget)
        s_layout.setSpacing(12)

        # General
        gen_group = QGroupBox("General")
        gen_group.setStyleSheet("""
            QGroupBox { background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 10px; padding: 16px;
                        font-size: 16px; font-weight: bold; color: #FFD700; margin-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; padding: 0 8px; }
        """)
        gen_layout = QVBoxLayout(gen_group)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Assistant Name:"))
        self.name_edit = QLineEdit(AssistantConfig.assistant_name)
        name_layout.addWidget(self.name_edit, 1)
        gen_layout.addLayout(name_layout)

        self.wake_check = QCheckBox("Require wake word on tap")
        self.wake_check.setStyleSheet("color: #f0e6d0;")
        gen_layout.addWidget(self.wake_check)

        self.always_on_mic_check = QCheckBox("Always-on mic (wake word detection)")
        self.always_on_mic_check.setStyleSheet("color: #f0e6d0;")
        gen_layout.addWidget(self.always_on_mic_check)

        self.sound_check = QCheckBox("Sound effects")
        self.sound_check.setStyleSheet("color: #f0e6d0;")
        gen_layout.addWidget(self.sound_check)

        s_layout.addWidget(gen_group)

        # LLM Settings - Cloud First (no local RAM usage!)
        llm_group = QGroupBox("AI / LLM — Cloud API (ringan, tanpa beban RAM)")
        llm_group.setStyleSheet("""
            QGroupBox { background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 10px; padding: 16px;
                        font-size: 16px; font-weight: bold; color: #FFD700; margin-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; padding: 0 8px; }
        """)
        llm_layout = QVBoxLayout(llm_group)

        # Provider dropdown
        prov_row = QHBoxLayout()
        prov_row.addWidget(QLabel("Provider:"))
        self.provider_combo = QComboBox()
        self.provider_combo.addItems([
            "gemini-server (Default) — lokal proxy, gratis, zero RAM",
            "Gemini API langsung (butuh API key)",
            "OpenRouter (butuh API key)",
            "Local / Ollama (berat RAM!)",
        ])
        self.provider_combo.setStyleSheet("""
            QComboBox { background-color: #2d1b4e; color: #f0e6d0; border: 1px solid #DAA520;
                        border-radius: 4px; padding: 6px 12px; font-size: 13px; }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #1a0a2e; color: #f0e6d0;
                                          selection-background-color: #DAA520; selection-color: #0d0015; }
        """)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_change)
        prov_row.addWidget(self.provider_combo, 1)

        # Status indicator
        self.server_status = QLabel("[OFFLINE]")
        self.server_status.setToolTip("gemini-server status")
        self.server_status.setStyleSheet("font-size: 16px; padding: 4px;")
        prov_row.addWidget(self.server_status)
        llm_layout.addLayout(prov_row)

        info_label = QLabel("Default: gemini-server di localhost:8000 (cookie-based, gratis, tanpa RAM)")
        info_label.setStyleSheet("color: #b8860b; font-size: 11px; padding-left: 2px;")
        llm_layout.addWidget(info_label)

        # Stacked settings for each provider
        self.provider_stack = QStackedWidget()

        # Page 0: gemini-server (default)
        gs_widget = QWidget()
        gs_layout = QVBoxLayout(gs_widget)
        gs_layout.setContentsMargins(0, 4, 0, 4)
        gs_endpoint = QHBoxLayout()
        gs_endpoint.addWidget(QLabel("Endpoint:"))
        self.gs_endpoint_edit = QLineEdit("http://localhost:8000/v1/chat/completions")
        gs_endpoint.addWidget(self.gs_endpoint_edit, 1)
        gs_layout.addLayout(gs_endpoint)
        gs_model = QHBoxLayout()
        gs_model.addWidget(QLabel("Model:"))
        self.gs_model_edit = QLineEdit("gemini-2.0-flash")
        gs_model.addWidget(self.gs_model_edit, 1)
        gs_layout.addLayout(gs_model)
        gs_note = QLabel("Pastikan gemini-server jalan: cd ~/Documents/gemini-server && python3 server.py")
        gs_note.setStyleSheet("color: #b8860b; font-size: 11px; padding: 2px;")
        gs_layout.addWidget(gs_note)
        self.provider_stack.addWidget(gs_widget)

        # Page 1: Gemini API langsung
        gemini_widget = QWidget()
        gemini_layout = QVBoxLayout(gemini_widget)
        gemini_layout.setContentsMargins(0, 4, 0, 4)
        gemini_key = QHBoxLayout()
        gemini_key.addWidget(QLabel("API Key:"))
        self.gemini_key_edit = QLineEdit()
        self.gemini_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_key_edit.setPlaceholderText("AIzaSy... (aistudio.google.com)")
        gemini_key.addWidget(self.gemini_key_edit, 1)
        gemini_layout.addLayout(gemini_key)
        gemini_model = QHBoxLayout()
        gemini_model.addWidget(QLabel("Model:"))
        self.gemini_model_edit = QLineEdit("gemini-2.0-flash")
        gemini_model.addWidget(self.gemini_model_edit, 1)
        gemini_layout.addLayout(gemini_model)
        self.provider_stack.addWidget(gemini_widget)

        # Page 2: OpenRouter
        or_widget = QWidget()
        or_layout = QVBoxLayout(or_widget)
        or_layout.setContentsMargins(0, 4, 0, 4)
        or_key = QHBoxLayout()
        or_key.addWidget(QLabel("API Key:"))
        self.or_key_edit = QLineEdit()
        self.or_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.or_key_edit.setPlaceholderText("sk-or-v1-... (openrouter.ai/keys)")
        or_key.addWidget(self.or_key_edit, 1)
        or_layout.addLayout(or_key)
        or_model = QHBoxLayout()
        or_model.addWidget(QLabel("Model:"))
        self.or_model_edit = QLineEdit("google/gemini-2.0-flash-exp:free")
        or_model.addWidget(self.or_model_edit, 1)
        or_layout.addLayout(or_model)
        self.provider_stack.addWidget(or_widget)

        # Page 3: Local (Ollama)
        local_widget = QWidget()
        local_layout = QVBoxLayout(local_widget)
        local_layout.setContentsMargins(0, 4, 0, 4)
        local_endpoint = QHBoxLayout()
        local_endpoint.addWidget(QLabel("Endpoint:"))
        self.local_endpoint_edit = QLineEdit()
        self.local_endpoint_edit.setPlaceholderText("http://localhost:11434/v1/chat/completions")
        local_endpoint.addWidget(self.local_endpoint_edit, 1)
        local_layout.addLayout(local_endpoint)
        local_model = QHBoxLayout()
        local_model.addWidget(QLabel("Model:"))
        self.local_model_edit = QLineEdit("llama3.2")
        local_model.addWidget(self.local_model_edit, 1)
        local_layout.addLayout(local_model)
        warn = QLabel("[!] Local AI (Ollama/dll) MEMAKAN RAM. Pilih gemini-server jika RAM terbatas.")
        warn.setStyleSheet("color: #DAA520; font-size: 11px; padding: 4px;")
        local_layout.addWidget(warn)
        self.provider_stack.addWidget(local_widget)

        llm_layout.addWidget(self.provider_stack)
        s_layout.addWidget(llm_group)

        # Personality
        pers_group = QGroupBox("Personality")
        pers_group.setStyleSheet(gen_group.styleSheet())
        pers_layout = QVBoxLayout(pers_group)

        self.personality_edit = QTextEdit()
        self.personality_edit.setMaximumHeight(150)
        self.personality_edit.setStyleSheet("background-color: #2d1b4e; color: #f0e6d0; border: 1px solid #DAA520; border-radius: 6px; padding: 8px;")
        pers_layout.addWidget(self.personality_edit)

        s_layout.addWidget(pers_group)

        # Overlay settings
        overlay_group = QGroupBox("Overlay Waifu")
        overlay_group.setStyleSheet(gen_group.styleSheet())
        overlay_layout = QVBoxLayout(overlay_group)

        opacity_layout = QHBoxLayout()
        opacity_layout.addWidget(QLabel("Game Mode Opacity:"))
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(10, 100)
        self.opacity_slider.setValue(55)
        opacity_layout.addWidget(self.opacity_slider, 1)
        self.opacity_label = QLabel("55%")
        self.opacity_label.setStyleSheet("color: #f0e6d0; min-width: 40px;")
        opacity_layout.addWidget(self.opacity_label)
        self.opacity_slider.valueChanged.connect(lambda v: self.opacity_label.setText(f"{v}%"))
        overlay_layout.addLayout(opacity_layout)

        s_layout.addWidget(overlay_group)

        # Phone Mic
        mic_group = QGroupBox("Phone Mic (Android)")
        mic_group.setStyleSheet(gen_group.styleSheet())
        mic_layout = QVBoxLayout(mic_group)

        self.phone_mic_check = QCheckBox("Enable Phone Mic")
        self.phone_mic_check.setStyleSheet("color: #f0e6d0;")
        mic_layout.addWidget(self.phone_mic_check)

        port_layout = QHBoxLayout()
        port_layout.addWidget(QLabel("Port:"))
        self.phone_mic_port_edit = QLineEdit("8765")
        self.phone_mic_port_edit.setMaximumWidth(100)
        port_layout.addWidget(self.phone_mic_port_edit)
        port_layout.addStretch()
        mic_layout.addLayout(port_layout)

        self.phone_mic_status = QLabel("Status: Stopped")
        self.phone_mic_status.setStyleSheet("color: #f0e6d0; font-size: 13px;")
        mic_layout.addWidget(self.phone_mic_status)

        self.phone_mic_url = QLabel("URL: -")
        self.phone_mic_url.setStyleSheet("color: #b8860b; font-size: 12px;")
        self.phone_mic_url.setWordWrap(True)
        mic_layout.addWidget(self.phone_mic_url)

        mic_btn_layout = QHBoxLayout()
        self.phone_mic_start_btn = QPushButton("Start Server")
        self.phone_mic_start_btn.setStyleSheet("""
            QPushButton { background-color: #4CAF50; border-radius: 6px; padding: 8px 16px;
                          font-size: 13px; font-weight: bold; color: white; }
            QPushButton:hover { background-color: #45a049; }
            QPushButton:disabled { background-color: #555; color: #999; }
        """)
        self.phone_mic_start_btn.clicked.connect(self._on_phone_mic_start)
        mic_btn_layout.addWidget(self.phone_mic_start_btn)

        self.phone_mic_stop_btn = QPushButton("Stop Server")
        self.phone_mic_stop_btn.setStyleSheet("""
            QPushButton { background-color: #F44336; border-radius: 6px; padding: 8px 16px;
                          font-size: 13px; font-weight: bold; color: white; }
            QPushButton:hover { background-color: #d32f2f; }
            QPushButton:disabled { background-color: #555; color: #999; }
        """)
        self.phone_mic_stop_btn.setEnabled(False)
        self.phone_mic_stop_btn.clicked.connect(self._on_phone_mic_stop)
        mic_btn_layout.addWidget(self.phone_mic_stop_btn)
        mic_layout.addLayout(mic_btn_layout)

        mic_note = QLabel("Install APK di HP > ketik IP PC > tap Connect > bicara!")
        mic_note.setStyleSheet("color: #b8860b; font-size: 11px; padding: 2px;")
        mic_layout.addWidget(mic_note)

        s_layout.addWidget(mic_group)

        # Save button
        btn_save = QPushButton("Save Settings")
        btn_save.setStyleSheet("""
            QPushButton { background-color: #DAA520; border-radius: 8px; padding: 12px;
                          font-size: 16px; font-weight: bold; color: #0d0015; }
            QPushButton:hover { background-color: #FFD700; }
        """)
        btn_save.clicked.connect(self._save_settings)
        s_layout.addWidget(btn_save)

        # Reset button
        btn_reset = QPushButton("Reset to Defaults")
        btn_reset.setStyleSheet("""
            QPushButton { background-color: #2d1b4e; border: 1px solid #DAA520; border-radius: 8px; padding: 10px;
                          font-size: 13px; font-weight: bold; color: #DAA520; }
            QPushButton:hover { background-color: #DAA520; color: #0d0015; }
        """)
        btn_reset.clicked.connect(self._reset_settings)
        s_layout.addWidget(btn_reset)

        s_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll, 1)

    def _on_provider_change(self, idx: int):
        self.provider_stack.setCurrentIndex(idx)
        self._check_server_status()

    def _check_server_status(self):
        """Check if gemini-server is running."""
        if self.provider_combo.currentIndex() != 0:
            self.server_status.setText("⚪")
            self.server_status.setToolTip("Not using gemini-server")
            return
        try:
            import requests
            r = requests.get("http://localhost:8000/health", timeout=2)
            if r.status_code == 200:
                self.server_status.setText("[ONLINE]")
                self.server_status.setStyleSheet("color: #00ff00;")
                self.server_status.setToolTip("gemini-server: RUNNING")
            else:
                self.server_status.setText("[OFFLINE]")
                self.server_status.setStyleSheet("color: #ff4444;")
                self.server_status.setToolTip(f"gemini-server: error {r.status_code}")
        except Exception:
            self.server_status.setText("[OFFLINE]")
            self.server_status.setStyleSheet("color: #ff4444;")
            self.server_status.setToolTip("gemini-server: not responding.\nRun: cd ~/Documents/gemini-server && python3 server.py")

    def _on_phone_mic_start(self):
        port = self.phone_mic_port_edit.text().strip()
        port_int = int(port) if port.isdigit() else 8765
        self.main.config["phone_mic_port"] = port_int
        self.main.config["phone_mic_enabled"] = True
        self.main.start_phone_mic(port_int)
        self.phone_mic_start_btn.setEnabled(False)
        self.phone_mic_stop_btn.setEnabled(True)
        self.phone_mic_status.setText("Status: Running")
        self.phone_mic_status.setStyleSheet("color: #4CAF50; font-size: 13px;")
        import socket
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
        except Exception:
            ip = "localhost"
        self.phone_mic_url.setText(f"URL: ws://{ip}:{port_int}/audio")

    def _on_phone_mic_stop(self):
        self.main.stop_phone_mic()
        self.phone_mic_start_btn.setEnabled(True)
        self.phone_mic_stop_btn.setEnabled(False)
        self.phone_mic_status.setText("Status: Stopped")
        self.phone_mic_status.setStyleSheet("color: #f0e6d0; font-size: 13px;")
        self.phone_mic_url.setText("URL: -")

    def _load_settings(self):
        try:
            db_config = load_config()
            AssistantConfig.require_wake_word = db_config.get("require_wake_word", "true") == "true"
            AssistantConfig.assistant_name = db_config.get("assistant_name", "Silica")
            AssistantConfig.personality_prompt = db_config.get("personality_prompt", AssistantConfig.personality_prompt)
            self.main.config["provider"] = db_config.get("provider", "gemini-server")
            self.main.config["gemini_server_endpoint"] = db_config.get("gemini_server_endpoint", "http://localhost:8000/v1/chat/completions")
            self.main.config["gemini_server_model"] = db_config.get("gemini_server_model", "gemini-2.0-flash")
            db_api_key = db_config.get("gemini_api_key", "")
            if db_api_key:
                self.main.config["gemini_api_key"] = db_api_key
            self.main.config["gemini_api_model"] = db_config.get("gemini_api_model", "gemini-2.0-flash")
            self.main.config["openrouter_api_key"] = db_config.get("openrouter_api_key", "")
            self.main.config["openrouter_model"] = db_config.get("openrouter_model", "google/gemini-2.0-flash-exp:free")
            self.main.config["local_endpoint"] = db_config.get("local_endpoint", "")
            self.main.config["local_model"] = db_config.get("local_model", "llama3.2")
        except Exception:
            pass

        self.name_edit.setText(AssistantConfig.assistant_name)
        self.wake_check.setChecked(AssistantConfig.require_wake_word)
        self.always_on_mic_check.setChecked(self.main.config.get("always_on_mic", "false") == "true")
        self.sound_check.setChecked(self.main.sound_manager.enabled)
        self.personality_edit.setPlainText(AssistantConfig.personality_prompt)

        provider = self.main.config.get("provider", "gemini-server")
        provider_map = {"gemini-server": 0, "gemini-api": 1, "openrouter": 2, "local": 3}
        self.provider_combo.setCurrentIndex(provider_map.get(provider, 0))
        self._on_provider_change(self.provider_combo.currentIndex())

        self.gs_endpoint_edit.setText(self.main.config.get("gemini_server_endpoint", "http://localhost:8000/v1/chat/completions"))
        self.gs_model_edit.setText(self.main.config.get("gemini_server_model", "gemini-2.0-flash"))
        self.gemini_key_edit.setText(self.main.config.get("gemini_api_key", ""))
        self.gemini_model_edit.setText(self.main.config.get("gemini_api_model", "gemini-2.0-flash"))
        self.or_key_edit.setText(self.main.config.get("openrouter_api_key", ""))
        self.or_model_edit.setText(self.main.config.get("openrouter_model", "google/gemini-2.0-flash-exp:free"))
        self.local_endpoint_edit.setText(self.main.config.get("local_endpoint", ""))
        self.local_model_edit.setText(self.main.config.get("local_model", "llama3.2"))

        # Phone mic settings
        self.phone_mic_check.setChecked(str(self.main.config.get("phone_mic_enabled", "false")) == "true")
        self.phone_mic_port_edit.setText(str(self.main.config.get("phone_mic_port", 8765)))
        if self.main.phone_mic and self.main.phone_mic.is_running:
            self.phone_mic_start_btn.setEnabled(False)
            self.phone_mic_stop_btn.setEnabled(True)
            self.phone_mic_status.setText("Status: Running")
            self.phone_mic_status.setStyleSheet("color: #4CAF50; font-size: 13px;")

    def _save_settings(self):
        AssistantConfig.assistant_name = self.name_edit.text()
        AssistantConfig.require_wake_word = self.wake_check.isChecked()
        AssistantConfig.personality_prompt = self.personality_edit.toPlainText()
        self.main.sound_manager.enabled = self.sound_check.isChecked()
        AssistantConfig.game_mode_opacity = self.opacity_slider.value() / 100.0

        always_on_mic = self.always_on_mic_check.isChecked()
        self.main.config["always_on_mic"] = "true" if always_on_mic else "false"
        self.main.toggle_listener(always_on_mic)

        provider_idx = self.provider_combo.currentIndex()
        provider_map = {0: "gemini-server", 1: "gemini-api", 2: "openrouter", 3: "local"}
        self.main.config["provider"] = provider_map.get(provider_idx, "gemini-server")
        self.main.config["gemini_server_endpoint"] = self.gs_endpoint_edit.text()
        self.main.config["gemini_server_model"] = self.gs_model_edit.text()
        self.main.config["gemini_api_key"] = self.gemini_key_edit.text()
        self.main.config["gemini_api_model"] = self.gemini_model_edit.text()
        self.main.config["openrouter_api_key"] = self.or_key_edit.text()
        self.main.config["openrouter_model"] = self.or_model_edit.text()
        self.main.config["local_endpoint"] = self.local_endpoint_edit.text()
        self.main.config["local_model"] = self.local_model_edit.text()

        self.main.config["require_wake_word"] = AssistantConfig.require_wake_word
        self.main.config["assistant_name"] = AssistantConfig.assistant_name
        self.main.config["personality_prompt"] = AssistantConfig.personality_prompt

        # Phone mic settings
        self.main.config["phone_mic_enabled"] = self.phone_mic_check.isChecked()
        self.main.config["phone_mic_port"] = int(self.phone_mic_port_edit.text() or "8765")

        # Re-init LLM with new config
        if self.main.llm_client:
            self.main.llm_client.config = self.main.config
            self.main.llm_client.active_provider = self.main.config.get("provider", "gemini-server")

        # Save to DB
        try:
            for k, v in self.main.config.items():
                save_config(k, str(v))
        except Exception:
            pass

        self.main.signals.bubble.emit("Settings saved!")

    def _reset_settings(self):
        """Reset all settings to defaults and clear DB."""
        from silica_assistant.database import clear_all_config  # function to clear config
        from silica_assistant.core.config.assistant_config import AssistantConfig

        # Reset in-memory config
        AssistantConfig.assistant_name = "Silica"
        AssistantConfig.require_wake_word = True
        AssistantConfig.personality_prompt = AssistantConfig.personality_prompt  # keep default
        AssistantConfig.game_mode_opacity = 0.55

        self.main.sound_manager.enabled = True
        self.main.config["provider"] = "gemini-server"
        self.main.config["gemini_server_endpoint"] = "http://localhost:8000/v1/chat/completions"
        self.main.config["gemini_server_model"] = "gemini-2.0-flash"
        self.main.config["gemini_api_key"] = ""
        self.main.config["gemini_api_model"] = "gemini-2.0-flash"
        self.main.config["openrouter_api_key"] = ""
        self.main.config["openrouter_model"] = "google/gemini-2.0-flash-exp:free"
        self.main.config["local_endpoint"] = ""
        self.main.config["local_model"] = "llama3.2"
        self.main.config["require_wake_word"] = "true"
        self.main.config["assistant_name"] = "Silica"
        self.main.config["always_on_mic"] = "true"

        # Clear DB
        try:
            clear_all_config()
        except Exception:
            pass

        # Reload UI
        self._load_settings()
        self.main.signals.bubble.emit("Settings reset to defaults")

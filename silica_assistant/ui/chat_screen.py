from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QLineEdit, QScrollArea, QFrame,
)
import threading

from silica_assistant.database import save_chat_message, get_chat_history, clear_chat_history


class ChatScreen(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self._build_ui()
        self._load_history()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        header = QLabel("Chat with Yami")
        header.setStyleSheet("font-size: 22px; font-weight: bold; color: #FFD700; padding-bottom: 10px;")
        layout.addWidget(header)

        # Chat area
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setStyleSheet("""
            background-color: #1a0a2e; border: 1px solid #DAA520;
            border-radius: 10px; padding: 16px; font-size: 14px;
            color: #f0e6d0;
        """)
        layout.addWidget(self.chat_display, 1)

        # Personality indicator
        personality_frame = QFrame()
        personality_frame.setStyleSheet("background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 8px; padding: 8px; margin: 4px 0;")
        p_layout = QHBoxLayout(personality_frame)
        p_layout.setContentsMargins(8, 4, 8, 4)
        p_label = QLabel("Personality:")
        p_label.setStyleSheet("color: #b8860b; font-size: 12px;")
        p_layout.addWidget(p_label)
        self.personality_label = QLabel("Golden Darkness - Alien assassin")
        self.personality_label.setStyleSheet("color: #f0e6d0; font-size: 12px;")
        p_layout.addWidget(self.personality_label)
        p_layout.addStretch()
        layout.addWidget(personality_frame)

        # Input area
        input_layout = QHBoxLayout()
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Chat dengan Yami... (ketik 'chat' untuk mode bebas)")
        self.chat_input.returnPressed.connect(self._send_message)
        self.chat_input.setStyleSheet("font-size: 14px; padding: 10px;")
        input_layout.addWidget(self.chat_input, 1)

        btn_send = QPushButton("Send")
        btn_send.setStyleSheet("""
            QPushButton { background-color: #DAA520; border-radius: 8px; padding: 10px 20px;
                          font-size: 14px; font-weight: bold; color: #0d0015; }
            QPushButton:hover { background-color: #FFD700; color: #0d0015; }
        """)
        btn_send.clicked.connect(self._send_message)
        input_layout.addWidget(btn_send)

        btn_clear = QPushButton("Clear")
        btn_clear.setStyleSheet("""
            QPushButton { background-color: #2d1b4e; border: 1px solid #DAA520; border-radius: 8px; padding: 10px 16px; font-size: 13px; }
            QPushButton:hover { background-color: #DAA520; color: #0d0015; }
        """)
        btn_clear.clicked.connect(self._clear_chat)
        input_layout.addWidget(btn_clear)

        layout.addLayout(input_layout)

    def _load_history(self):
        try:
            msgs = get_chat_history(50)
            for msg in msgs:
                role = msg["role"]
                text = msg["message"]
                color = "#FFD700" if role == "assistant" else "#f0e6d0"
                prefix = "Yami> " if role == "assistant" else "You> "
                self.chat_display.append(f'<span style="color: {color};">{prefix}{text}</span>')
        except Exception:
            pass

    def _send_message(self):
        text = self.chat_input.text().strip()
        if not text:
            return
        self.chat_input.clear()

        self.chat_display.append(f'<span style="color: #f0e6d0;">You> {text}</span>')
        save_chat_message("user", text)

        if self.main.mood_manager:
            self.main.mood_manager.check_daily()
            self.main.mood_manager.add_affinity(1)
            self.main.mood_manager.update_mood(0.02)

        # Emotion triggers from chat + expression
        if hasattr(self.main, 'emotion_engine'):
            self.main.emotion_engine.trigger("chat")
            lower = text.lower()
            if any(w in lower for w in ["terima kasih", "makasih", "thank", "keren", "good", "bagus"]):
                self.main.emotion_engine.trigger("praise")
                self.main._set_expression("happy")
            elif any(w in lower for w in ["bodoh", "jelek", "benci", "hate", "stupid"]):
                self.main.emotion_engine.trigger("insult")
                self.main._set_expression("angry")
            elif any(w in lower for w in ["maaf", "sorry"]):
                self.main.emotion_engine.trigger("apologize")
                self.main._set_expression("blush")
            elif any(w in lower for w in ["tolong", "bantu", "help"]):
                self.main.emotion_engine.trigger("help")
                self.main._set_expression("smile")
            elif any(w in lower for w in ["gift", "hadiah", "kado", "hadir"]):
                self.main.emotion_engine.trigger("gift")
                self.main._trigger_gift_expression()
            elif any(w in lower for w in ["pergi", "tinggal", "cabut", "keluar"]):
                self.main.emotion_engine.trigger("ignore")
                self.main._set_expression("sad")

        # Drive triggers from chat
        if hasattr(self.main, 'drive_system'):
            self.main.drive_system.trigger("chat")
            lower = text.lower()
            if any(w in lower for w in ["terima kasih", "makasih", "thank", "keren", "bagus"]):
                self.main.drive_system.trigger("praise")
            elif any(w in lower for w in ["bodoh", "jelek", "benci", "hate", "stupid"]):
                self.main.drive_system.trigger("insult")
            elif any(w in lower for w in ["maaf", "sorry"]):
                self.main.drive_system.trigger("apologize")
            elif any(w in lower for w in ["tolong", "bantu", "help"]):
                self.main.drive_system.trigger("help")

        # Relationship triggers from chat
        if hasattr(self.main, 'relationship'):
            self.main.relationship.trigger("chat")
            lower = text.lower()
            if any(w in lower for w in ["terima kasih", "makasih", "thank", "keren", "bagus"]):
                self.main.relationship.trigger("praise")
            elif any(w in lower for w in ["bodoh", "jelek", "benci", "hate", "stupid"]):
                self.main.relationship.trigger("insult")
            elif any(w in lower for w in ["maaf", "sorry"]):
                self.main.relationship.trigger("apologize")
            elif any(w in lower for w in ["tolong", "bantu", "help"]):
                self.main.relationship.trigger("help")

        # Personality triggers from chat
        if hasattr(self.main, 'personality'):
            self.main.personality.trigger("chat")
            lower = text.lower()
            if any(w in lower for w in ["terima kasih", "makasih", "thank", "keren", "bagus"]):
                self.main.personality.trigger("praise")
            elif any(w in lower for w in ["bodoh", "jelek", "benci", "hate", "stupid"]):
                self.main.personality.trigger("insult")
            elif any(w in lower for w in ["maaf", "sorry"]):
                self.main.personality.trigger("apologize")
            elif any(w in lower for w in ["tolong", "bantu", "help"]):
                self.main.personality.trigger("help")

        # Extract facts from user message in background
        if self.main.memory_manager and self.main.llm_client:
            threading.Thread(target=self.main.memory_manager.extract_facts, args=(text,), daemon=True).start()

        if self.main.llm_client:
            self.chat_display.append(f'<span style="color: #b8860b;">Yami> ...mengetik...</span>')
            try:
                from silica_assistant.database import get_chat_history
                history = get_chat_history(10)

                reply = self.main.llm_client.generate_chat_response(text, chat_history=history)
                if reply:
                    self._replace_last_line(f'<span style="color: #FFD700;">Yami> {reply}</span>')
                    save_chat_message("assistant", reply)
                    self.main.signals.bubble.emit(reply)
                else:
                    self._replace_last_line(f'<span style="color: #FFD700;">Yami> ... (tidak bisa merespon)</span>')
            except Exception as e:
                self._replace_last_line(f'<span style="color: #FFD700;">Yami> Error: {e}</span>')
        else:
            reply = "Aku dengar. (^-^)"
            self.chat_display.append(f'<span style="color: #FFD700;">Yami> {reply}</span>')
            save_chat_message("assistant", reply)

        scrollbar = self.chat_display.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _replace_last_line(self, html: str):
        cursor = self.chat_display.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.movePosition(cursor.MoveOperation.StartOfBlock, cursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertBlock()
        cursor.insertHtml(html)

    def _clear_chat(self):
        clear_chat_history()
        self.chat_display.clear()

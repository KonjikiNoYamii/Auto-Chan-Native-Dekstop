from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QScrollArea, QFrame,
)


class GuideScreen(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        header = QLabel("Command Guide")
        header.setStyleSheet("font-size: 22px; font-weight: bold; color: #FFD700; padding-bottom: 10px;")
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none;")
        scroll_widget = QWidget()
        s_layout = QVBoxLayout(scroll_widget)
        s_layout.setSpacing(8)

        sections = [
            ("Media", [
                ("play music / play lagu", "Play/pause music"),
                ("next song / lagu berikutnya", "Next track"),
                ("previous song / lagu sebelumnya", "Previous track"),
            ]),
            ("Volume", [
                ("volume up / naikkan volume", "Increase volume"),
                ("volume down / turunkan volume", "Decrease volume"),
                ("mute / matikan suara", "Toggle mute"),
                ("max volume / full volume", "Maximum volume"),
            ]),
            ("☀ Brightness", [
                ("brightness up / cerahkan layar", "Increase brightness"),
                ("brightness down / gelapkan layar", "Decrease brightness"),
            ]),
            ("Apps", [
                ("spotify", "Open Spotify"),
                ("youtube", "Open YouTube"),
                ("browser / chrome", "Open browser"),
                ("buka <app>", "Open any installed app"),
            ]),
            ("Search", [
                ("cari <query> / search <query>", "Google search"),
                ("google <query>", "Google search"),
            ]),
            ("AI Chat", [
                ("chat / tanya ai", "Open chat with Yami"),
                ("buat <task>", "AI task execution"),
            ]),
            ("Game Mode", [
                ("mode game / game mode", "Enable game mode"),
                ("stop game mode", "Disable game mode"),
            ]),
            ("Quests", [
                ("tambah quest <task>", "Add a new quest"),
                ("tambah quest <task> (hard)", "Add hard quest"),
                ("selesai quest <task>", "Complete a quest"),
                ("quests", "Show active quests"),
            ]),
            ("Affinity & Gifts", [
                ("terima kasih / makasih", "+5 affinity"),
                ("kasih hadiah <item>", "Give a gift"),
                ("status", "Show assistant status"),
            ]),
            ("Overlay", [
                ("start overlay", "Show floating waifu"),
                ("stop overlay", "Hide floating waifu"),
            ]),
        ]

        for section_title, commands in sections:
            frame = QFrame()
            frame.setStyleSheet("background-color: #1a0a2e; border: 1px solid #DAA520; border-radius: 8px; padding: 12px;")
            f_layout = QVBoxLayout(frame)

            title = QLabel(section_title)
            title.setStyleSheet("font-size: 15px; font-weight: bold; color: #FFD700; padding-bottom: 4px;")
            f_layout.addWidget(title)

            for cmd, desc in commands:
                cmd_label = QLabel(f"  {cmd}  —  {desc}")
                cmd_label.setStyleSheet("color: #e0e0e0; font-size: 12px; padding: 2px 8px;")
                f_layout.addWidget(cmd_label)

            s_layout.addWidget(frame)

        s_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll, 1)

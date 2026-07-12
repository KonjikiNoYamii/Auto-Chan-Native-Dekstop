from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QProgressBar, QScrollArea, QGridLayout,
)


class ProfileScreen(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main = main_window
        self._build_ui()
        self._update_timer = self.startTimer(2000)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        header = QLabel("Profile & Status")
        header.setStyleSheet("font-size: 22px; font-weight: bold; color: #e94560; padding-bottom: 10px;")
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none;")
        scroll_widget = QWidget()
        self.profile_layout = QVBoxLayout(scroll_widget)
        self.profile_layout.setSpacing(12)

        # Level card
        self.level_card = QFrame()
        self.level_card.setStyleSheet("background-color: #16213e; border-radius: 10px; padding: 16px;")
        lc = QVBoxLayout(self.level_card)
        self.level_title = QLabel("Level 1 - Silica")
        self.level_title.setStyleSheet("font-size: 20px; font-weight: bold; color: #e94560;")
        lc.addWidget(self.level_title)
        self.xp_bar = QProgressBar()
        self.xp_bar.setRange(0, 100)
        self.xp_bar.setValue(0)
        self.xp_bar.setTextVisible(True)
        self.xp_bar.setStyleSheet("""
            QProgressBar { background: #0f3460; border: none; border-radius: 6px; height: 20px; text-align: center; }
            QProgressBar::chunk { background: #e94560; border-radius: 6px; }
        """)
        lc.addWidget(self.xp_bar)
        self.profile_layout.addWidget(self.level_card)

        # Stats grid
        stats_frame = QFrame()
        stats_frame.setStyleSheet("background-color: #16213e; border-radius: 10px; padding: 16px;")
        stats_grid = QGridLayout(stats_frame)
        stats_grid.setSpacing(12)

        self.affinity_bar = self._stat_widget("Affinity", 50, "#ff6b81")
        self.stamina_bar = self._stat_widget("Stamina", 100, "#00d2ff")
        self.mood_bar = self._stat_widget("Mood", 50, "#ffd700")
        self.streak_label = QLabel("Daily Streak: 0 hari")
        self.streak_label.setStyleSheet("font-size: 16px; color: #ffd700; padding: 8px;")

        stats_grid.addWidget(self.affinity_bar, 0, 0)
        stats_grid.addWidget(self.stamina_bar, 0, 1)
        stats_grid.addWidget(self.mood_bar, 1, 0)
        stats_grid.addWidget(self.streak_label, 1, 1)
        self.profile_layout.addWidget(stats_frame)

        # Achievements
        self.achievements_label = QLabel("Achievements")
        self.achievements_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #e0e0e0; padding: 8px 0;")
        self.profile_layout.addWidget(self.achievements_label)

        self.achievements_container = QVBoxLayout()
        self.profile_layout.addLayout(self.achievements_container)

        # Active quests
        self.quests_label = QLabel("Active Quests")
        self.quests_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #e0e0e0; padding: 8px 0;")
        self.profile_layout.addWidget(self.quests_label)

        self.quests_container = QVBoxLayout()
        self.profile_layout.addLayout(self.quests_container)

        self.profile_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll, 1)

    def _stat_widget(self, name: str, value: int, color: str) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet("background-color: #0f3460; border-radius: 8px; padding: 12px;")
        fl = QVBoxLayout(frame)
        fl.setContentsMargins(12, 8, 12, 8)

        label = QLabel(name)
        label.setStyleSheet(f"color: {color}; font-size: 14px; font-weight: bold;")
        fl.addWidget(label)

        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(value)
        bar.setTextVisible(True)
        bar.setStyleSheet(f"""
            QProgressBar {{ background: #16213e; border: none; border-radius: 4px; height: 16px; text-align: center; }}
            QProgressBar::chunk {{ background: {color}; border-radius: 4px; }}
        """)
        fl.addWidget(bar)
        return frame

    def timerEvent(self, event):
        self._update_stats()

    def _update_stats(self):
        m = self.main.mood_manager
        self.level_title.setText(f"Level {m.level} — {m.xp}/{m.xp_to_next_level} XP")
        self.xp_bar.setMaximum(m.xp_to_next_level)
        self.xp_bar.setValue(m.xp)
        self.xp_bar.setFormat(f"{m.xp}/{m.xp_to_next_level} XP")

        # Update stat bars
        for widget in [self.affinity_bar, self.stamina_bar, self.mood_bar]:
            bars = widget.findChildren(QProgressBar)
            if bars:
                bar = bars[0]
                label = widget.findChildren(QLabel)[0]
                if "Affinity" in label.text():
                    bar.setValue(m.affinity)
                    bar.setFormat(f"{m.affinity}/100")
                elif "Stamina" in label.text():
                    bar.setValue(int(m.stamina * 100))
                    bar.setFormat(f"{int(m.stamina * 100)}%")
                elif "Mood" in label.text():
                    bar.setValue(int(m.mood * 100))
                    bar.setFormat(f"{int(m.mood * 100)}%")

        self.streak_label.setText(f"Daily Streak: {m.daily_streak} hari")

    def showEvent(self, event):
        super().showEvent(event)
        self._update_stats()
        self._update_achievements()
        self._update_quests()

    def _update_achievements(self):
        # Clear old
        for i in reversed(range(self.achievements_container.count())):
            w = self.achievements_container.itemAt(i).widget()
            if w:
                w.deleteLater()

        achievements = getattr(self.main.mood_manager, 'achievements', {})
        if not achievements:
            label = QLabel("Belum ada achievement. Terus gunakan Silica! (^-^)")
            label.setStyleSheet("color: #888; font-size: 13px; padding: 8px;")
            self.achievements_container.addWidget(label)
            return

        for cat, tier in sorted(achievements.items()):
            stars = "⭐" * tier
            label = QLabel(f"{stars} {cat} — Tier {tier}/10")
            label.setStyleSheet("color: #ffd700; font-size: 13px; padding: 4px 8px;")
            self.achievements_container.addWidget(label)

    def _update_quests(self):
        for i in reversed(range(self.quests_container.count())):
            w = self.quests_container.itemAt(i).widget()
            if w:
                w.deleteLater()

        quests = self.main.mood_manager.get_active_quests()
        if not quests:
            label = QLabel("Tidak ada quest aktif. Coba 'tambah quest <tugas>'")
            label.setStyleSheet("color: #888; font-size: 13px; padding: 8px;")
            self.quests_container.addWidget(label)
            return

        for q in quests:
            colors = {"EASY": "#00ff00", "MEDIUM": "#ffd700", "HARD": "#ff4444"}
            c = colors.get(q["difficulty"], "#e0e0e0")
            label = QLabel(f'[{q["difficulty"]}] {q["task"]} (+{q["xp_reward"]} XP)')
            label.setStyleSheet(f"color: {c}; font-size: 13px; padding: 4px 8px;")
            self.quests_container.addWidget(label)

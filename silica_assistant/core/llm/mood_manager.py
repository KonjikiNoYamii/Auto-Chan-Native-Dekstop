"""
MoodManager - Manages XP, affinity, stamina, quests, and gamification.
Ported from Kotlin com.silica.assistant.core.llm.MoodManager
"""

import math
import random
import logging
from datetime import datetime, date, timedelta

logger = logging.getLogger(__name__)


class MoodManager:
    """Gamification engine: XP, levels, affinity, stamina, daily streaks, quests."""

    def __init__(self):
        # XP & Leveling
        self.xp: int = 0
        self.level: int = 1
        self.xp_to_next_level: int = 100

        # Affinity (relationship score)
        self.affinity: int = 50  # 0-100

        # Stamina (0.0 - 1.0)
        self.stamina: float = 1.0

        # Daily streak
        self.last_active_date: date | None = None
        self.daily_streak: int = 0

        # Quests
        self.active_quests: list[dict] = []
        self.completed_quests: list[dict] = []

        # Achievements (tracked separately)
        self.achievements: dict[str, int] = {}  # category -> tier

        # Mood value (0.0 - 1.0)
        self.mood: float = 0.5

        # Gift daily limits
        self._gifts_given_today: int = 0
        self._last_gift_date: date | None = None
        self._max_gifts_per_day: int = 5

    # ── XP & Leveling ──
    def add_xp(self, amount: int):
        """Add XP and handle level-ups."""
        self.xp += amount
        while self.xp >= self.xp_to_next_level:
            self.xp -= self.xp_to_next_level
            self.level += 1
            self.xp_to_next_level = int(self.xp_to_next_level * 1.5)
            self._on_level_up()

    def _on_level_up(self):
        """Triggered when level increases."""
        logger.info(f"Level up! Now level {self.level}")
        # Would trigger sound: SoundManager.play_level_up()

    # ── Affinity ──
    def add_affinity(self, amount: int):
        """Add or subtract affinity, clamped to 0-100."""
        self.affinity = max(0, min(100, self.affinity + amount))
        self._check_affinity_milestones()

    def _check_affinity_milestones(self):
        """Check if affinity milestones are reached."""
        milestones = {20: "Aku mulai terbiasa dengan kehadiranmu...", 
                      50: "Hmph, jangan salah sangka. Aku hanya peduli karena tugas.",
                      80: "Kamu... tidak seburuk yang aku kira.", 
                      100: "Aku... aku tidak akan mengakuinya, tapi kamu berarti bagiku."}
        for threshold, message in milestones.items():
            if self.affinity >= threshold and self.affinity - abs(1) < threshold:
                logger.info(f"Affinity milestone: {message}")

    # ── Mood ──
    def update_mood(self, delta: float):
        """Update mood value, clamped to 0.0-1.0."""
        self.mood = max(0.0, min(1.0, self.mood + delta))

    # ── Stamina ──
    def consume_stamina(self, amount: float):
        """Consume stamina, clamped to 0.0 minimum."""
        self.stamina = max(0.0, self.stamina - amount)

    def restore_stamina(self, amount: float):
        """Restore stamina, clamped to 1.0 maximum."""
        self.stamina = min(1.0, self.stamina + amount)

    # ── Daily Streak ──
    def check_daily(self):
        """Called once per day to maintain streak."""
        today = date.today()
        if self.last_active_date is None:
            self.daily_streak = 1
        elif self.last_active_date == today:
            pass  # Already logged today
        elif self.last_active_date == today - timedelta(days=1):
            self.daily_streak += 1
        else:
            self.daily_streak = 1  # Streak broken
        self.last_active_date = today

    # ── Quests ──
    def add_quest(self, task: str, difficulty: str = "MEDIUM"):
        """Add a new quest."""
        xp_reward = {"EASY": 30, "MEDIUM": 60, "HARD": 100}.get(difficulty, 60)
        quest = {
            "id": len(self.active_quests) + len(self.completed_quests) + 1,
            "task": task,
            "difficulty": difficulty,
            "xp_reward": xp_reward,
            "created_at": datetime.now().isoformat(),
            "completed": False,
        }
        self.active_quests.append(quest)
        self.add_xp(10)  # Bonus for creating quest
        return quest

    def complete_quest(self, task: str) -> str:
        """Mark a quest as completed by task name (fuzzy match)."""
        task_lower = task.lower()
        for i, quest in enumerate(self.active_quests):
            if task_lower in quest["task"].lower() or quest["task"].lower() in task_lower:
                completed = self.active_quests.pop(i)
                completed["completed"] = True
                completed["completed_at"] = datetime.now().isoformat()
                self.completed_quests.append(completed)
                xp = completed["xp_reward"]
                self.add_xp(xp)
                self.add_affinity(3)
                self.restore_stamina(0.1)
                return f"Quest selesai! +{xp} XP. (^-^)"
        return f"Quest '{task}' tidak ditemukan. Coba periksa daftar quest aktif."

    def get_active_quests(self) -> list[dict]:
        return self.active_quests

    def get_quest_history(self) -> list[dict]:
        return self.completed_quests

    # ── Gifting ──
    def give_gift(self, item: str) -> tuple[bool, str]:
        """Give a gift to the assistant. Returns (success, response)."""
        today = date.today()
        if self._last_gift_date != today:
            self._gifts_given_today = 0
            self._last_gift_date = today

        if self._gifts_given_today >= self._max_gifts_per_day:
            return False, "Hadiah sudah maksimal untuk hari ini. Coba lagi besok."

        self._gifts_given_today += 1

        # Gift value mapping (simple keyword-based)
        gift_values = {
            "buku": 15, "book": 15,
            "coklat": 20, "chocolate": 20, "cokelat": 20,
            "bunga": 25, "flower": 25,
            "kopi": 10, "coffee": 10,
            "teh": 10, "tea": 10,
            "boneka": 30, "doll": 30, "teddy": 30,
            "perhiasan": 50, "jewelry": 50, "cincin": 50, "ring": 50,
        }

        item_lower = item.lower()
        value = 1  # Default minimal value
        for keyword, val in gift_values.items():
            if keyword in item_lower:
                value = val
                break

        self.add_affinity(value // 5)
        self.add_xp(value)
        self.update_mood(0.05 * (value / 10))

        responses = [
            f"Kamu memberiku {item}? Hmph, jangan harap aku senang.",
            f"({random.choice(['^_^', '-_-,', '>_<', 'U_U'])} ) ...makasi.",
            f"Aku terima {item} ini. Tapi ini tidak berarti apa-apa, OK?",
            f"Hmph. Lumayan. Aku simpan {item} ini.",
        ]
        return True, random.choice(responses)

    # ── Achievements ──
    def get_achievement_progress(self, category: str) -> int:
        """Get current tier for an achievement category (0-10)."""
        return self.achievements.get(category, 0)

    def unlock_achievement_tier(self, category: str, tier: int) -> bool:
        """Unlock a specific achievement tier. Returns True if new."""
        current = self.achievements.get(category, 0)
        if tier > current:
            self.achievements[category] = tier
            xp_reward = tier * 25
            self.add_xp(xp_reward)
            logger.info(f"Achievement unlocked: {category} tier {tier}! +{xp_reward} XP")
            return True
        return False

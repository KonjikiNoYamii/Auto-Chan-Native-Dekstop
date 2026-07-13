"""
IdleActivities - Autonomous behavior when Yami is idle.
Activities are chosen based on energy budget and cooldowns.
"""

import time
import logging
import random
from pathlib import Path
from typing import Optional, Callable

logger = logging.getLogger(__name__)

HOME = Path.home()


class IdleActivities:
    """What Yami does when bored and no one is talking to her."""

    ENERGY_BUDGET = 100
    ENERGY_REGEN = 5

    ACTIVITIES = {
        "explore_desktop": {
            "cost": 15, "cooldown": 300,
            "description": "Look at desktop files",
        },
        "read_memory": {
            "cost": 10, "cooldown": 120,
            "description": "Read past memories",
        },
        "think_aloud": {
            "cost": 20, "cooldown": 600,
            "description": "Share a random thought",
        },
        "suggest_tip": {
            "cost": 5, "cooldown": 180,
            "description": "Suggest a helpful tip",
        },
        "comment_time": {
            "cost": 3, "cooldown": 900,
            "description": "Comment on the time",
        },
        "count_files": {
            "cost": 8, "cooldown": 600,
            "description": "Count files in a folder",
        },
    }

    def __init__(self, bubble_callback: Optional[Callable[[str, str], None]] = None):
        self._bubble = bubble_callback or (lambda text, style="default": None)
        self._energy = self.ENERGY_BUDGET
        self._last_run: dict[str, float] = {}
        self._total_runs = 0

    def on_idle_tick(self, idle_seconds: int) -> Optional[str]:
        """Called periodically when idle. Returns activity message or None."""
        if idle_seconds < 120:
            return None
        self._energy = min(self.ENERGY_BUDGET, self._energy + self.ENERGY_REGEN)
        activity = self._pick_activity()
        if not activity:
            return None
        msg = self._do_activity(activity)
        if msg:
            self._bubble(msg, "awareness")
            self._total_runs += 1
            return msg
        return None

    def _pick_activity(self) -> Optional[str]:
        now = time.time()
        candidates = []
        for name, info in self.ACTIVITIES.items():
            if self._energy < info["cost"]:
                continue
            last = self._last_run.get(name, 0)
            if now - last < info["cooldown"]:
                continue
            candidates.append(name)
        if not candidates:
            return None
        return random.choice(candidates)

    def _do_activity(self, activity: str) -> Optional[str]:
        now = time.time()
        self._last_run[activity] = now
        self._energy -= self.ACTIVITIES[activity]["cost"]

        try:
            if activity == "explore_desktop":
                return self._explore_desktop()
            elif activity == "read_memory":
                return self._read_memory()
            elif activity == "think_aloud":
                return self._think_aloud()
            elif activity == "suggest_tip":
                return self._suggest_tip()
            elif activity == "comment_time":
                return self._comment_time()
            elif activity == "count_files":
                return self._count_files()
        except Exception as e:
            logger.warning(f"Idle activity error ({activity}): {e}")
        return None

    def _explore_desktop(self) -> Optional[str]:
        desktop = HOME / "Desktop"
        if not desktop.exists():
            return None
        files = list(desktop.iterdir())
        if not files:
            return "Desktop-nya kosong ya..."
        names = [f.name for f in files[:5]]
        return f"Desktop ada {len(files)} file. Yang keliatan: {', '.join(names[:3])}"

    def _read_memory(self) -> Optional[str]:
        try:
            from silica_assistant.database import get_chat_history
            history = get_chat_history(5)
            if not history:
                return "Belum ada chat history nih..."
            last = history[-1]
            return f"Ingat chat terakhir: \"{last['message'][:60]}...\""
        except Exception:
            return None

    def _think_aloud(self) -> Optional[str]:
        thoughts = [
            "Hmm, lagi mikirin sesuatu nih...",
            "Tau nggak, kadang aku suka penasaran sama apa yang kamu kerjain.",
            "Eh, tiba-tiba kepikiran sesuatu deh.",
            "Kalau kamu butuh bantuan, bilang aja ya.",
            "Lagi nganggurnya enak sih, tapi agak boring juga.",
            "Aku ini cuma overlay, tapi kadang rasanya pengen ngobrol.",
            "Kadang aku suka mikir, apa ya yang kamu suka?",
        ]
        return random.choice(thoughts)

    def _suggest_tip(self) -> Optional[str]:
        tips = [
            "Tips: bilang 'open spotify' buat langsung buka Spotify~",
            "Tau nggak? Bisa bilang 'volume naik' buat atur volume.",
            "Kalau mau lihat debug, bilang 'debug' aja.",
            "Kamu bisa kasih quest ke aku, lho! 'tambah quest [task]'",
            "Bilang 'game mode' kalau mau masuk mode gaming.",
        ]
        return random.choice(tips)

    def _comment_time(self) -> Optional[str]:
        hour = time.localtime().tm_hour
        if hour < 6:
            return "Subuh masih tidur, ya?"
        elif hour < 12:
            return "Pagi-pagi semangat ya!"
        elif hour < 15:
            return "Siang nih, jangan lupa makan."
        elif hour < 18:
            return "Sore-sore enaknya ngopi ya."
        elif hour < 22:
            return "Malem-malem masih kerja? Hati-hati ya."
        else:
            return "Udah malem banget nih..."

    def _count_files(self) -> Optional[str]:
        downloads = HOME / "Downloads"
        if not downloads.exists():
            return None
        count = sum(1 for _ in downloads.iterdir())
        return f"Downloads ada {count} file. Mau aku bersihin?"

    def get_energy(self) -> int:
        return self._energy

    def get_stats(self) -> dict:
        return {
            "energy": self._energy,
            "total_runs": self._total_runs,
            "last_run": dict(self._last_run),
        }

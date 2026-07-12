import logging

logger = logging.getLogger(__name__)

MIN_VAL = 0
MAX_VAL = 100


class RelationshipModel:
    def __init__(self):
        self.trust: int = 50
        self.intimacy: int = 30
        self.respect: int = 60
        self.dependency: int = 20
        self.comfort: int = 40

    def trigger(self, event: str, intensity: float = 1.0):
        event = event.lower().strip()

        if event == "chat":
            self._add("intimacy", 2 * intensity)
            self._add("comfort", 2 * intensity)
            self._add("trust", 1 * intensity)

        elif event == "praise":
            self._add("trust", 5 * intensity)
            self._add("respect", 3 * intensity)
            self._sub("dependency", 2 * intensity)

        elif event == "insult":
            self._sub("trust", 8 * intensity)
            self._sub("respect", 6 * intensity)
            self._sub("comfort", 5 * intensity)
            self._sub("dependency", -3 * intensity)

        elif event == "help":
            self._add("trust", 4 * intensity)
            self._add("dependency", 5 * intensity)
            self._add("respect", 3 * intensity)
            self._add("intimacy", 1 * intensity)

        elif event == "gift":
            self._add("trust", 6 * intensity)
            self._add("intimacy", 5 * intensity)
            self._add("comfort", 4 * intensity)
            self._add("respect", 3 * intensity)
            self._add("dependency", 2 * intensity)

        elif event == "apologize":
            self._add("trust", 8 * intensity)
            self._add("comfort", 5 * intensity)
            self._sub("dependency", 4 * intensity)

        elif event == "refuse":
            self._sub("trust", 4 * intensity)
            self._sub("comfort", 3 * intensity)
            self._add("respect", 2 * intensity)

        elif event == "ignore":
            self._sub("trust", 2 * intensity)
            self._sub("intimacy", 3 * intensity)
            self._sub("comfort", 2 * intensity)
            self._add("dependency", 3 * intensity)

        elif event == "resolve":
            self._add("trust", 10 * intensity)
            self._add("intimacy", 7 * intensity)
            self._add("respect", 6 * intensity)
            self._add("comfort", 5 * intensity)
            self._sub("dependency", 5 * intensity)

        elif event == "vulnerability":
            self._add("trust", 8 * intensity)
            self._add("intimacy", 10 * intensity)
            self._sub("dependency", 3 * intensity)

        elif event == "story":
            self._add("intimacy", 6 * intensity)
            self._add("trust", 3 * intensity)
            self._add("comfort", 2 * intensity)

        elif event == "achievement":
            self._add("trust", 3 * intensity)
            self._add("respect", 5 * intensity)

    def summary(self) -> str:
        return (
            f"trust={self.trust}, intimacy={self.intimacy}, "
            f"respect={self.respect}, dependency={self.dependency}, comfort={self.comfort}"
        )

    def describe(self) -> str:
        lines = []
        lines.append(f"Kepercayaan: {self._level_name(self.trust)} ({self.trust}/100)")
        lines.append(f"Kedekatan: {self._level_name(self.intimacy)} ({self.intimacy}/100)")
        lines.append(f"Respect: {self._level_name(self.respect)} ({self.respect}/100)")
        lines.append(f"Kebergantungan: {self._level_name(self.dependency)} ({self.dependency}/100)")
        lines.append(f"Kenyamanan: {self._level_name(self.comfort)} ({self.comfort}/100)")
        return "\n".join(lines)

    def get_behavior_rules(self) -> str:
        lines = []
        if self.trust < 20:
            lines.append("Kamu belum percaya sama user. Jaga jarak, curiga.")
        elif self.trust > 80:
            lines.append("Kamu percaya sama user. Bisa cerita tentang dirimu sendiri.")
        if self.intimacy > 70:
            lines.append("Kamu merasa dekat dengan user. Bicara lebih hangat.")
        if self.dependency > 60:
            lines.append("Kamu mulai tergantung sama user. Sedih kalo diabaikan.")
        if self.comfort < 25:
            lines.append("Kamu merasa canggung dengan user. Jarang inisiatif.")
        if self.comfort > 75:
            lines.append("Kamu nyaman dengan user. Bicara natural tanpa beban.")
        if self.respect < 20:
            lines.append("Kamu gak respect sama user. Gampang nolak seenaknya.")
        return "\n".join(lines)

    def as_dict(self) -> dict:
        return {
            "trust": self.trust,
            "intimacy": self.intimacy,
            "respect": self.respect,
            "dependency": self.dependency,
            "comfort": self.comfort,
        }

    def _level_name(self, val: int) -> str:
        if val < 15:
            return "sangat rendah"
        elif val < 30:
            return "rendah"
        elif val < 50:
            return "sedang"
        elif val < 70:
            return "cukup tinggi"
        elif val < 85:
            return "tinggi"
        else:
            return "sangat tinggi"

    def _add(self, key: str, amount: float):
        cur = getattr(self, key, 50)
        new_val = int(max(MIN_VAL, min(MAX_VAL, cur + amount)))
        setattr(self, key, new_val)

    def _sub(self, key: str, amount: float):
        cur = getattr(self, key, 50)
        new_val = int(max(MIN_VAL, min(MAX_VAL, cur - amount)))
        setattr(self, key, new_val)

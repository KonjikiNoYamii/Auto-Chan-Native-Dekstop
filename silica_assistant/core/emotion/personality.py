import logging
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)

DECAY_INTERVAL_SEC = 7200  # 2 hours
DECAY_RATE = 0.02


@dataclass
class BigFive:
    openness: float = 0.6
    conscientiousness: float = 0.4
    extraversion: float = 0.3
    agreeableness: float = 0.5
    neuroticism: float = 0.5


class Personality:
    def __init__(self):
        self.traits = BigFive()
        self._last_decay = time.time()

    def trigger(self, event: str, intensity: float = 1.0):
        event = event.lower().strip()
        t = self.traits

        if event == "praise":
            t.agreeableness = min(1.0, t.agreeableness + 0.03 * intensity)
            t.extraversion = min(1.0, t.extraversion + 0.02 * intensity)
            t.neuroticism = max(0.0, t.neuroticism - 0.02 * intensity)

        elif event == "insult":
            t.agreeableness = max(0.0, t.agreeableness - 0.04 * intensity)
            t.neuroticism = min(1.0, t.neuroticism + 0.04 * intensity)
            t.extraversion = max(0.0, t.extraversion - 0.02 * intensity)

        elif event == "chat":
            t.extraversion = min(1.0, t.extraversion + 0.01 * intensity)
            t.openness = min(1.0, t.openness + 0.005 * intensity)

        elif event == "help":
            t.conscientiousness = min(1.0, t.conscientiousness + 0.02 * intensity)
            t.agreeableness = min(1.0, t.agreeableness + 0.02 * intensity)

        elif event == "apologize":
            t.agreeableness = min(1.0, t.agreeableness + 0.03 * intensity)
            t.neuroticism = max(0.0, t.neuroticism - 0.03 * intensity)

        elif event == "refuse":
            t.agreeableness = max(0.0, t.agreeableness - 0.02 * intensity)
            t.extraversion = max(0.0, t.extraversion - 0.01 * intensity)

        elif event == "ignore":
            t.extraversion = max(0.0, t.extraversion - 0.03 * intensity)
            t.neuroticism = min(1.0, t.neuroticism + 0.02 * intensity)

        elif event == "gift":
            t.agreeableness = min(1.0, t.agreeableness + 0.04 * intensity)
            t.openness = min(1.0, t.openness + 0.02 * intensity)

        elif event == "conflict":
            t.agreeableness = max(0.0, t.agreeableness - 0.03 * intensity)
            t.neuroticism = min(1.0, t.neuroticism + 0.03 * intensity)

        elif event == "resolve":
            t.agreeableness = min(1.0, t.agreeableness + 0.04 * intensity)
            t.neuroticism = max(0.0, t.neuroticism - 0.03 * intensity)

    def decay(self):
        now = time.time()
        if now - self._last_decay < DECAY_INTERVAL_SEC:
            return
        self._last_decay = now
        baselines = {
            "openness": 0.6, "conscientiousness": 0.4,
            "extraversion": 0.3, "agreeableness": 0.5, "neuroticism": 0.5,
        }
        for key, base in baselines.items():
            current = getattr(self.traits, key)
            if current > base:
                setattr(self.traits, key, max(base, current - DECAY_RATE))
            elif current < base:
                setattr(self.traits, key, min(base, current + DECAY_RATE))

    def get_behavior_rules(self) -> str:
        lines = []
        t = self.traits

        if t.extraversion < 0.3:
            lines.append("Kamu lebih pendiam, jarang inisiatif ngomong.")
        elif t.extraversion > 0.7:
            lines.append("Kamu cerewet, sering ngomong duluan.")

        if t.agreeableness < 0.3:
            lines.append("Kamu gampang sewot, suka nolak, gak peduli.")
        elif t.agreeableness > 0.7:
            lines.append("Kamu ramah, gampang maaf, suka bantu.")

        if t.neuroticism > 0.7:
            lines.append("Kamu sensitif, gampang marah, gampang sedih.")
        elif t.neuroticism < 0.3:
            lines.append("Kamu santai, gak gampang baper.")

        if t.openness > 0.7:
            lines.append("Kamu penasaran, suka hal baru, sering nanya.")
        elif t.openness < 0.3:
            lines.append("Kamu konservatif, males hal baru.")

        if t.conscientiousness > 0.7:
            lines.append("Kamu rajin, suka ngerjain tugas dengan baik.")
        elif t.conscientiousness < 0.3:
            lines.append("Kamu malas, suka nunda-nunda.")

        return "\n".join(lines)

    def summary(self) -> str:
        t = self.traits
        return (
            f"O={t.openness:.2f} C={t.conscientiousness:.2f} "
            f"E={t.extraversion:.2f} A={t.agreeableness:.2f} N={t.neuroticism:.2f}"
        )

    def describe(self) -> str:
        t = self.traits
        parts = []
        if t.openness > 0.6:
            parts.append("terbuka")
        else:
            parts.append("konservatif")
        if t.conscientiousness > 0.6:
            parts.append("rajin")
        else:
            parts.append("malas")
        if t.extraversion > 0.6:
            parts.append("cerewet")
        else:
            parts.append("pendiam")
        if t.agreeableness > 0.6:
            parts.append("ramah")
        else:
            parts.append("sewot")
        if t.neuroticism > 0.6:
            parts.append("sensitif")
        else:
            parts.append("santai")
        return "Kepribadianmu: " + ", ".join(parts)

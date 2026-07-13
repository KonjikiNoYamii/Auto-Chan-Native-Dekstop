import logging
import time
import math

logger = logging.getLogger(__name__)

DECAY_INTERVAL_SEC = 600  # 10 min
DECAY_RATE = 5
MAX_DRIVE = 100.0
MIN_DRIVE = 0.0

DRIVE_LABELS = {
    "curiosity": "pengen tahu lebih tentang user",
    "affiliation": "pengen interaksi/dekat",
    "competence": "pengen bantu user",
    "autonomy": "pengen punya pilihan sendiri",
}


class DriveSystem:
    def __init__(self):
        self.drives: dict[str, float] = {
            "curiosity": 30.0,
            "affiliation": 50.0,
            "competence": 40.0,
            "autonomy": 30.0,
        }
        self._last_decay = time.time()

    def trigger(self, event: str, intensity: float = 1.0):
        event = event.lower().strip()

        if event == "chat":
            self._add("affiliation", 15 * intensity)
            self._add("curiosity", 10 * intensity)
            self._add("autonomy", -5 * intensity)

        elif event == "praise":
            self._add("affiliation", 20 * intensity)
            self._add("competence", 15 * intensity)

        elif event == "insult":
            self._add("affiliation", -20 * intensity)
            self._add("competence", -10 * intensity)
            self._add("autonomy", 20 * intensity)

        elif event == "help":
            self._add("competence", 25 * intensity)
            self._sub("curiosity", 10 * intensity)

        elif event == "ignore":
            self._add("affiliation", 10 * intensity)  # makin lama diem makin pengen ngomong
            self._add("curiosity", 5 * intensity)

        elif event == "command":
            self._add("autonomy", -10 * intensity)
            self._add("competence", 10 * intensity)

        elif event == "refuse":
            self._add("autonomy", 25 * intensity)
            self._sub("affiliation", 10 * intensity)

        elif event == "gift":
            self._add("affiliation", 30 * intensity)
            self._sub("curiosity", 15 * intensity)

        elif event == "apologize":
            self._add("affiliation", 20 * intensity)

        elif event == "resolve":
            self._add("affiliation", 15 * intensity)

        elif event == "interesting_object":
            self._add("curiosity", 12 * intensity)
            self._add("affiliation", 5 * intensity)

        elif event == "scene_change":
            self._add("curiosity", 8 * intensity)

        elif event == "memory_recall":
            self._add("affiliation", 10 * intensity)
            self._add("curiosity", 5 * intensity)

    def decay(self):
        now = time.time()
        if now - self._last_decay < DECAY_INTERVAL_SEC:
            return
        self._last_decay = now
        for key in self.drives:
            current = self.drives[key]
            if current > MIN_DRIVE:
                self.drives[key] = max(MIN_DRIVE, current - DECAY_RATE)
        logger.debug("[DRIVES] decay → curiosity=%.0f affiliation=%.0f competence=%.0f autonomy=%.0f",
                     self.drives["curiosity"], self.drives["affiliation"],
                     self.drives["competence"], self.drives["autonomy"])

    def dominant(self) -> tuple[str, float]:
        return max(self.drives.items(), key=lambda x: x[1])

    def dominant_label(self) -> str:
        key, val = self.dominant()
        return DRIVE_LABELS.get(key, key)

    def get_proactive_score(self) -> float:
        return (
            self.drives["affiliation"] * 1.0 +
            self.drives["curiosity"] * 0.7 +
            self.drives["autonomy"] * 0.3 +
            max(0, 100 - self.drives["competence"]) * 0.2
        ) / 5.0

    def should_initiate(self) -> tuple[bool, str]:
        score = self.get_proactive_score()
        key, val = self.dominant()
        label = DRIVE_LABELS.get(key, key)
        threshold = 50.0
        if score >= threshold:
            return True, f"{label} (dorongan={score:.0f})"
        return False, ""

    def summary(self) -> str:
        return "\n".join(f"- {DRIVE_LABELS.get(k, k)}: {v:.0f}/100" for k, v in sorted(self.drives.items(), key=lambda x: -x[1]))

    def _add(self, key: str, amount: float):
        self.drives[key] = min(MAX_DRIVE, self.drives.get(key, 0) + amount)

    def _sub(self, key: str, amount: float):
        self.drives[key] = max(MIN_DRIVE, self.drives.get(key, 0) - amount)

    def dominat(self) -> tuple[str, float]:
        return self.dominant()

    def dominante(self) -> tuple[str, float]:
        return self.dominant()

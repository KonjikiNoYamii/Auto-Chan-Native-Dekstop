import logging
import math
import time
from dataclasses import dataclass, field
from typing import Callable

from silica_assistant.database import save_episode

logger = logging.getLogger(__name__)

DECAY_INTERVAL_SEC = 1800  # 30 min
DECAY_RATE = 0.05
BASELINE = 0.15


@dataclass
class Emotions:
    joy: float = 0.3
    trust: float = 0.5
    fear: float = 0.1
    sadness: float = 0.1
    anger: float = 0.0
    anticipation: float = 0.3
    disgust: float = 0.0
    surprise: float = 0.0

    def as_dict(self) -> dict[str, float]:
        return {k: round(v, 2) for k, v in self.__dict__.items()}

    def dominant(self) -> str:
        return max(self.as_dict(), key=self.as_dict().get)

    def summary(self) -> str:
        d = self.as_dict()
        strong = {k: v for k, v in sorted(d.items(), key=lambda x: -x[1]) if v > 0.3}
        if not strong:
            return "biasa aja"
        return ", ".join(f"{k}={v:.2f}" for k, v in strong.items())


class EmotionEngine:
    def __init__(self, mood_manager=None):
        self.emotions = Emotions()
        self.mood = mood_manager
        self._last_decay = time.time()
        self._last_episode_time = 0.0
        self._episode_cooldown = 300  # 5 min between episodes

    def trigger(self, event: str, intensity: float = 1.0):
        """Apply emotional trigger from an event."""
        event = event.lower().strip()
        e = self.emotions

        if event in ("praise", "dipuji", "terima kasih", "makasih", "thank", "good", "keren"):
            e.joy = min(1.0, e.joy + 0.15 * intensity)
            e.trust = min(1.0, e.trust + 0.10 * intensity)
            e.anger = max(0.0, e.anger - 0.05 * intensity)
            e.sadness = max(0.0, e.sadness - 0.05 * intensity)
            self._maybe_record_episode("praise", "User memuji", f"Senang dipuji (+{intensity:.1f})", 0.3 * intensity)

        elif event in ("insult", "dihina", "bodoh", "jelek", "benci", "hate", "stupid"):
            e.anger = min(1.0, e.anger + 0.20 * intensity)
            e.trust = max(0.0, e.trust - 0.15 * intensity)
            e.sadness = min(1.0, e.sadness + 0.10 * intensity)
            e.joy = max(0.0, e.joy - 0.10 * intensity)
            self._maybe_record_episode("conflict", "User menghina", f"Marah (+{intensity:.1f})", -0.4 * intensity)

        elif event in ("gift", "hadiah", "kado", "give"):
            e.joy = min(1.0, e.joy + 0.25 * intensity)
            e.trust = min(1.0, e.trust + 0.20 * intensity)
            e.surprise = min(1.0, e.surprise + 0.30 * intensity)
            self._maybe_record_episode("gift", "User memberi hadiah", f"Terharu dapat hadiah", 0.5 * intensity)

        elif event in ("ignore", "diabaikan", "diem"):
            e.sadness = min(1.0, e.sadness + 0.10 * intensity)
            e.trust = max(0.0, e.trust - 0.05 * intensity)

        elif event in ("apologize", "maaf", "sorry", "minta maaf"):
            e.trust = min(1.0, e.trust + 0.20 * intensity)
            e.anger = max(0.0, e.anger - 0.15 * intensity)
            e.sadness = max(0.0, e.sadness - 0.10 * intensity)
            self._maybe_record_episode("reconciliation", "User minta maaf", "Berbaikan", 0.3 * intensity)

        elif event in ("chat", "ngobrol"):
            e.joy = min(1.0, e.joy + 0.05 * intensity)
            e.trust = min(1.0, e.trust + 0.03 * intensity)

        elif event in ("help", "bantuan", "tolong"):
            e.trust = min(1.0, e.trust + 0.08 * intensity)
            e.anticipation = min(1.0, e.anticipation + 0.10 * intensity)

        elif event in ("achievement", "level_up", "naik level"):
            e.joy = min(1.0, e.joy + 0.20 * intensity)
            e.surprise = min(1.0, e.surprise + 0.15 * intensity)

        elif event in ("sad", "sedih", "user sedih", "user cerita"):
            e.sadness = e.sadness + 0.15 * intensity  # empathy
            e.trust = min(1.0, e.trust + 0.10 * intensity)

        elif event in ("conflict", "debat", "argue"):
            e.anger = min(1.0, e.anger + 0.15 * intensity)
            e.trust = max(0.0, e.trust - 0.10 * intensity)

        logger.debug("[EMOSI] trigger=%s (int=%.1f) → %s", event, intensity, e.summary())

    def decay(self):
        """Decay all emotions toward baseline over time."""
        now = time.time()
        if now - self._last_decay < DECAY_INTERVAL_SEC:
            return
        self._last_decay = now
        e = self.emotions
        for key in e.__dataclass_fields__:
            val = getattr(e, key)
            if val > BASELINE:
                setattr(e, key, max(BASELINE, val - DECAY_RATE))
            elif val < BASELINE:
                setattr(e, key, min(BASELINE, val + DECAY_RATE * 0.5))
        logger.debug("[EMOSI] decay → %s", e.summary())

    def get_emotion_tag(self) -> str:
        """Return a text tag for the system prompt based on current emotions."""
        e = self.emotions
        dom = e.dominant()
        val = getattr(e, dom)

        if val < 0.2:
            return "flat"
        if dom in ("joy", "trust"):
            if val > 0.7:
                return "senang"
            return "cukup baik"
        if dom == "sadness":
            if val > 0.6:
                return "sedih"
            return "sedikit murung"
        if dom == "anger":
            if val > 0.5:
                return "kesal"
            return "sedikit jengkel"
        if dom == "fear":
            return "cemas"
        if dom == "surprise":
            return "terkejut"
        if dom == "disgust":
            return "jijik"
        return "biasa aja"

    def get_mood_override(self) -> str:
        """Return a behavior override string for LlmClient prompt."""
        e = self.emotions
        lines = []
        if e.anger > 0.5:
            lines.append("Kamu lagi kesal. Bicaranya pedas, sinis, dan gampang meledak.")
        if e.sadness > 0.6:
            lines.append("Kamu lagi sedih. Males ngomong, respon pendek-pendek aja.")
        if e.joy > 0.7:
            lines.append("Kamu lagi seneng banget. Bicara lebih hangat, banyak kaomoji ceria.")
        if e.trust < 0.3:
            lines.append("Kamu lagi gak percaya sama user. Jaga jarak, curiga.")
        if e.surprise > 0.6:
            lines.append("Kamu lagi kaget. Masih mikirin sesuatu yang baru terjadi.")
        return "\n".join(lines)

    def _maybe_record_episode(self, ep_type: str, title: str, summary: str, impact: float):
        now = time.time()
        if now - self._last_episode_time < self._episode_cooldown:
            return
        self._last_episode_time = now
        try:
            save_episode(ep_type, title, summary, impact)
        except Exception as e:
            logger.debug("[EMOSI] episode save: %s", e)

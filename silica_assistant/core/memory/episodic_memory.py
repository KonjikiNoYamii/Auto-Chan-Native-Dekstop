import logging
import time

from silica_assistant.database import (
    save_episode, get_relevant_episodes, get_recent_episodes,
    recall_episode, decay_episodes,
)

logger = logging.getLogger(__name__)

RECALL_DECAY_SEC = 3600  # 1 hour between recall decay cycles


class EpisodicMemory:
    def __init__(self):
        self._last_decay = time.time()

    def save(self, ep_type: str, title: str, summary: str,
             emotional_impact: float = 0.0, relevance: int = 50):
        try:
            save_episode(ep_type, title, summary, emotional_impact, relevance)
            logger.info("[EPISODE] simpan: %s — %s", title, summary[:60])
        except Exception as e:
            logger.debug("[EPISODE] save error: %s", e)

    def get_context(self, limit: int = 5, min_relevance: int = 30) -> str:
        self._maybe_decay()
        try:
            episodes = get_relevant_episodes(min_relevance, limit)
        except Exception:
            return ""
        if not episodes:
            return ""
        lines = []
        for ep in episodes:
            recall_episode(ep["id"])
            lines.append(f"- [{ep['type']}] {ep['title']}: {ep['summary']}")
        return "\n".join(lines)

    def get_recent(self, limit: int = 5) -> list[dict]:
        try:
            return get_recent_episodes(limit)
        except Exception:
            return []

    def _maybe_decay(self):
        now = time.time()
        if now - self._last_decay < RECALL_DECAY_SEC:
            return
        self._last_decay = now
        try:
            decay_episodes()
        except Exception as e:
            logger.debug("[EPISODE] decay error: %s", e)

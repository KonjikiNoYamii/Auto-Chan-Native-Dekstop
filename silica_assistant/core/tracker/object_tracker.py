import json
import hashlib
import logging
from datetime import datetime, timedelta

from silica_assistant.database import (
    save_screen_object, get_screen_object_by_fingerprint,
    update_object_interest, get_recent_objects_by_game,
    save_screen_observation, get_object_observations,
    save_or_get_scene, update_scene_stability,
)

logger = logging.getLogger(__name__)


def _make_fingerprint(name: str, obj_type: str, description: str) -> str:
    raw = f"{name.lower().strip()}|{obj_type.lower().strip()}|{description.lower().strip()[:100]}"
    return hashlib.md5(raw.encode()).hexdigest()[:16]


def _compute_novelty(observation_count: int, first_seen: str) -> float:
    if observation_count <= 1:
        return 1.0
    try:
        first = datetime.fromisoformat(first_seen)
        days_known = (datetime.now() - first).days
    except (ValueError, TypeError):
        days_known = 1
    if days_known == 0:
        days_known = 1
    frequency = observation_count / days_known
    if frequency > 5:
        return 0.2
    if frequency > 2:
        return 0.4
    if frequency > 1:
        return 0.6
    return 0.8


class ObjectTracker:
    def __init__(self):
        self._scene_id: int | None = None
        self._last_scene_fingerprint: str = ""
        self._observed_this_session: dict[str, int] = {}

    def set_scene(self, scene_id: int):
        self._scene_id = scene_id

    def track_objects(self, objects: list[dict], game_context: str = "",
                      personality_openness: float = 0.5,
                      curiosity_drive: float = 0.5) -> list[dict]:
        results = []
        for obj in objects:
            tracked = self._track_single(obj, game_context, personality_openness, curiosity_drive)
            if tracked:
                results.append(tracked)
        return results

    def _track_single(self, obj: dict, game_context: str,
                      personality_openness: float, curiosity_drive: float) -> dict | None:
        name = obj.get("name", "").strip()
        obj_type = obj.get("type", "unknown")
        description = obj.get("description", "")
        if not name:
            return None
        fp = _make_fingerprint(name, obj_type, description)
        existing = get_screen_object_by_fingerprint(fp)
        if existing:
            object_id = existing["id"]
            obs_count = existing["observation_count"] + 1
            update_object_interest(object_id, existing["interest_score"])
        else:
            object_id = save_screen_object(
                fingerprint=fp,
                object_type=obj_type,
                name=name,
                description=description,
                game_context=game_context,
                properties=json.dumps({"first_interest": obj.get("interest_score", 0.5)}),
            )
            obs_count = 1
        interest_score = self._compute_interest(
            existing, obj, obs_count, personality_openness, curiosity_drive
        )
        if existing:
            update_object_interest(object_id, interest_score)
        observation_id = save_screen_observation(
            object_id=object_id,
            scene_id=self._scene_id,
            x=obj.get("x", 0.5),
            y=obj.get("y", 0.5),
            width=obj.get("w", 0.1),
            height=obj.get("h", 0.1),
        )
        past_observations = get_object_observations(object_id, limit=5) if existing else []
        past_comments = [o["ai_comment"] for o in past_observations if o.get("ai_comment")]
        return {
            "object_id": object_id,
            "observation_id": observation_id,
            "name": name,
            "type": obj_type,
            "description": description,
            "x": obj.get("x", 0.5),
            "y": obj.get("y", 0.5),
            "w": obj.get("w", 0.1),
            "h": obj.get("h", 0.1),
            "cx": obj.get("cx", 0.5),
            "cy": obj.get("cy", 0.5),
            "interest_score": interest_score,
            "interest_reason": obj.get("interest_reason", ""),
            "observation_count": obs_count,
            "is_known": existing is not None,
            "past_comments": past_comments,
            "first_seen": existing["first_seen"] if existing else datetime.now().isoformat(),
            "last_seen": existing["last_seen"] if existing else datetime.now().isoformat(),
        }

    def _compute_interest(self, existing: dict | None, obj: dict,
                          obs_count: int, personality_openness: float,
                          curiosity_drive: float) -> float:
        gemini_interest = obj.get("interest_score", 0.5)
        if existing:
            novelty = _compute_novelty(obs_count, existing["first_seen"])
            memory_bonus = min(0.2, len(obj.get("past_comments", [])) * 0.05)
            base = (
                gemini_interest * 0.4
                + novelty * 0.3
                + personality_openness * 0.15
                + curiosity_drive * 0.15
            )
            return min(1.0, base + memory_bonus)
        else:
            return gemini_interest

    def build_memory_context(self, tracked_objects: list[dict]) -> str:
        if not tracked_objects:
            return ""
        lines = ["[OBJEK DI LAYAR]"]
        for obj in tracked_objects:
            name = obj["name"]
            count = obj["observation_count"]
            first = obj["first_seen"][:10]
            if obj["is_known"]:
                past = obj.get("past_comments", [])
                lines.append(f"- {name} (x{count} dilihat, pertama: {first})")
                if past:
                    lines.append(f"  komentar terakhir: {past[0][:80]}")
            else:
                lines.append(f"- {name} [BARU] - {obj['description'][:60]}")
        return "\n".join(lines)

    def get_known_objects_for_game(self, game_name: str) -> list[dict]:
        return get_recent_objects_by_game(game_name, limit=15)

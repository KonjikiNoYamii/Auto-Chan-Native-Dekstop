import re
import hashlib
import logging

from silica_assistant.core.screen.screen_capture_service import get_active_window_info, known_game

logger = logging.getLogger(__name__)

HSR_SCENE_KEYWORDS = {
    "battle": ["battle", "combat", "fight", "turn", "skill", "ultimate", "weakness", "break"],
    "character": ["character", "detail", "stats", "trace", "light cone", "relic", "level up"],
    "gacha": ["warp", "summon", "gacha", "banner", "pity", "5 star", "pull"],
    "team": ["team", "party", "formation", "lineup", "comp"],
    "inventory": ["inventory", "bag", "item", "material", "consumable"],
    "map": ["map", "teleport", "fast travel", "world map", "nav"],
    "dialogue": ["dialogue", "story", "cutscene", "voice", "skip"],
    "exploration": ["explore", "chest", "puzzle", "treasure", "domain"],
    "menu": ["menu", "setting", "option", "profile", "mail", "notice"],
}

GENERIC_SCENE_KEYWORDS = {
    "browser": ["chrome", "firefox", "edge", "brave", "opera", "vivaldi"],
    "code": ["code", "vim", "neovim", "sublime", "atom", "intellij", "pycharm", "cursor"],
    "terminal": ["terminal", "konsole", "alacritty", "kitty", "wezterm", "foot"],
    "media": ["vlc", "mpv", "spotify", "youtube", "netflix", "discord"],
    "file_manager": ["nautilus", "dolphin", "thunar", "pcmanfm", "nemo"],
    "desktop": ["desktop", "desktopFolder", "kicker"],
}


class SceneDetector:
    def __init__(self):
        self._current_scene_id: int | None = None
        self._current_fingerprint: str = ""
        self._current_game: str = ""
        self._current_scene_type: str = "unknown"
        self._fingerprint_history: list[str] = []
        self._max_history = 10

    def detect_current_scene(self) -> dict:
        info = get_active_window_info()
        title = info.get("title", "")
        app_class = info.get("app_class", "")
        game = known_game(app_class, title)
        if game:
            scene_type = self._detect_hsr_scene(title, app_class, game)
        else:
            scene_type = self._detect_generic_scene(title, app_class)
        fp = self._make_fingerprint(title, app_class, game or "")
        is_stable = self._check_stability(fp)
        return {
            "game_name": game or "",
            "scene_type": scene_type,
            "fingerprint": fp,
            "window_title": title,
            "app_class": app_class,
            "is_stable": is_stable,
            "is_game": game is not None,
        }

    def _detect_hsr_scene(self, title: str, app_class: str, game: str) -> str:
        combined = f"{title} {app_class}".lower()
        for scene_type, keywords in HSR_SCENE_KEYWORDS.items():
            for kw in keywords:
                if kw in combined:
                    return scene_type
        return "unknown"

    def _detect_generic_scene(self, title: str, app_class: str) -> str:
        combined = f"{title} {app_class}".lower()
        for scene_type, keywords in GENERIC_SCENE_KEYWORDS.items():
            for kw in keywords:
                if kw in combined:
                    return scene_type
        return "desktop"

    def _make_fingerprint(self, title: str, app_class: str, game: str) -> str:
        raw = f"{game}|{app_class}|{self._normalize_title(title)}"
        return hashlib.md5(raw.encode()).hexdigest()[:12]

    def _normalize_title(self, title: str) -> str:
        title = re.sub(r'\d+', 'N', title)
        title = re.sub(r'\s+', ' ', title).strip()
        words = title.split()[:5]
        return " ".join(words)

    def _check_stability(self, new_fingerprint: str) -> bool:
        if not self._fingerprint_history:
            self._fingerprint_history.append(new_fingerprint)
            return False
        recent = self._fingerprint_history[-5:]
        same_count = sum(1 for fp in recent if fp == new_fingerprint)
        stability = same_count / len(recent) if recent else 0
        self._fingerprint_history.append(new_fingerprint)
        if len(self._fingerprint_history) > self._max_history:
            self._fingerprint_history = self._fingerprint_history[-self._max_history:]
        return stability >= 0.6

    @property
    def current_game(self) -> str:
        return self._current_game

    @property
    def current_scene_type(self) -> str:
        return self._current_scene_type

    @property
    def current_scene_id(self) -> int | None:
        return self._current_scene_id

    @current_scene_id.setter
    def current_scene_id(self, value: int | None):
        self._current_scene_id = value

    def get_detection_prompt_hint(self, scene_type: str) -> str:
        hints = {
            "battle": "Fokus pada karakter yang attack, skill effect, damage number, weakness enemy. Sebutkan nama karakter jika bisa.",
            "character": "Fokus pada character stats, light cone, relic, trace level, level karakter. Sebutkan nama dan build quality.",
            "gacha": "Fokus pada banner, character yang didapat, rarity, pity status. Sebutkan nama karakter baru jika ada.",
            "team": "Fokus pada karakter yang dipilih, team comp, element synergy. Sebutkan nama karakter.",
            "exploration": "Fokus pada chest, puzzle, NPC, interactive object. Sebutkan lokasi relatif.",
            "dialogue": "Fokus pada karakter yang berbicara, dialogue option, story context.",
            "inventory": "Fokus pada item menarik, material langka, equipment.",
            "map": "Fokus pada teleport point, quest marker, area menarik.",
            "menu": "Fokus pada setting menarik, profile info, mail/notif.",
        }
        return hints.get(scene_type, "Komentari objek menarik yang terlihat di layar.")

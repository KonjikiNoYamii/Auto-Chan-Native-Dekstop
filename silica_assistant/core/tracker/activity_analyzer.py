import logging
import threading
import time
from datetime import datetime, timedelta

from silica_assistant.database import (
    get_window_summary, add_user_fact, get_user_facts,
    get_relevant_episodes, recall_episode,
)

logger = logging.getLogger(__name__)

ANALYZE_INTERVAL_SEC = 600  # every 10 minutes

PRODUCTIVITY_APPS = {
    "code", "code-oss", "terminal", "gnome-terminal", "kitty", "alacritty",
    "sublime_text", "atom", "idea", "pycharm", "webstorm", "clion",
    "android-studio", "vim", "nvim", "emacs", "slack", "discord",
    "teams", "zoom", "libreoffice", "word", "excel", "notion",
    "obsidian", "marktext",
}

BROWSER_APPS = {
    "chrome", "chromium", "firefox", "brave", "edge", "opera", "vivaldi",
    "google-chrome", "mozilla-firefox",
}

GAME_APPS = {
    "steam", "steam-webhelper", "heroic", "lutris", "wine", "wine64",
    "dota2", "csgo", "cs2", "genshin", "genshin impact", "hoyoplay",
    "valorant", "league", "lol", "rockstar", "epicgames",
    "minecraft", "osu", "blizzard", "battle.net",
}

ENTERTAINMENT_APPS = {
    "vlc", "mpv", "spotify", "youtube", "netflix", "kodi",
    "stremio", "telegram", "whatsapp", "thunderbird",
}


def _categorize_app(app: str) -> str:
    app_lower = app.lower().strip()
    if app_lower in PRODUCTIVITY_APPS:
        return "productivity"
    if app_lower in BROWSER_APPS:
        return "browser"
    if app_lower in GAME_APPS:
        return "game"
    if app_lower in ENTERTAINMENT_APPS:
        return "entertainment"
    if any(kw in app_lower for kw in ("terminal", "console", "bash", "zsh", "sh")):
        return "productivity"
    return "other"


class ActivityAnalyzer:
    def __init__(self):
        self._running = False
        self._thread: threading.Thread | None = None
        self._last_analysis: dict = {}

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="activity-analyzer")
        self._thread.start()
        logger.info("[ANALYZER] Activity analyzer started")

    def stop(self):
        self._running = False

    def _run(self):
        while self._running:
            try:
                self._analyze()
            except Exception as e:
                logger.debug("[ANALYZER] analyze error: %s", e)
            time.sleep(ANALYZE_INTERVAL_SEC)

    def _analyze(self):
        summary = get_window_summary(24)
        if not summary:
            return

        total_sec = sum(r["total_sec"] for r in summary)
        if total_sec < 60:
            return

        # Top apps
        top_apps = [r["app"] for r in summary[:5]]
        top_app = summary[0]["app"]
        top_pct = summary[0]["total_sec"] / total_sec * 100 if total_sec else 0
        self._save_if_changed("aplikasi_tersering", ", ".join(top_apps[:3]), "habit")

        # Categorize activity
        cat_totals: dict[str, float] = {}
        for row in summary:
            cat = _categorize_app(row["app"])
            cat_totals[cat] = cat_totals.get(cat, 0) + row["total_sec"]

        dominant_cat = max(cat_totals, key=cat_totals.get) if cat_totals else "other"
        if dominant_cat == "productivity":
            self._save_if_changed("aktivitas_utama", "kerja/coding", "habit")
        elif dominant_cat == "game":
            self._save_if_changed("aktivitas_utama", "main game", "habit")
        elif dominant_cat == "browser":
            self._save_if_changed("aktivitas_utama", "browsing", "habit")
        elif dominant_cat == "entertainment":
            self._save_if_changed("aktivitas_utama", "nonton/dengerin", "habit")

        # Current project from title
        current_title = self._get_best_title(top_app)
        if current_title:
            self._save_if_changed("aktivitas_saat_ini", current_title, "activity")

        # Game detection
        game_sec = cat_totals.get("game", 0)
        if game_sec > 1800:  # > 30 min gaming
            games = [r["app"] for r in summary if _categorize_app(r["app"]) == "game"]
            if games:
                self._save_if_changed("game_kesukaan", games[0], "interest")

        # Late night detection (work hours)
        self._detect_active_hours(summary)

        # Entertainment preferences
        ent_sec = cat_totals.get("entertainment", 0)
        if ent_sec > 600:
            apps = [r["app"] for r in summary if _categorize_app(r["app"]) == "entertainment"]
            if apps:
                self._save_if_changed("hiburan_kesukaan", apps[0], "interest")

    def _save_if_changed(self, key: str, value: str, category: str = "general"):
        prev = self._last_analysis.get(key)
        if prev != value:
            self._last_analysis[key] = value
            add_user_fact(key, value, category)
            logger.info("[ANALYZER] fakta baru: %s = %s", key, value)

    def _get_best_title(self, app: str) -> str | None:
        from silica_assistant.database import get_window_summary
        rows = get_window_summary(2)
        for row in rows:
            if row["app"] == app:
                return row.get("title", "") or None
        return None

    def _detect_active_hours(self, summary: list[dict]):
        from silica_assistant.database import get_window_activity_since
        rows = get_window_activity_since(168)  # 1 week
        if not rows:
            return
        hours = set()
        for r in rows:
            try:
                ts = r.get("start_time", "")
                if ts:
                    h = int(ts.split(" ")[1].split(":")[0]) if " " in ts else 0
                    hours.add(h)
            except (ValueError, IndexError):
                pass
        if hours:
            min_h = min(hours)
            max_h = max(hours)
            self._save_if_changed("jam_biasa_aktif", f"{min_h}:00 - {max_h}:00", "habit")

            current_hour = datetime.now().hour
            if max_h >= 23 and current_hour >= 23:
                self._save_if_changed("kondisi_sekarang", "sedang begadang", "state")
            elif current_hour < 6:
                self._save_if_changed("kondisi_sekarang", "masih subuh", "state")
            else:
                self._save_if_changed("kondisi_sekarang", "aktif", "state")

    def get_activity_context(self) -> str:
        summary = get_window_summary(2)
        if not summary:
            return ""
        parts = []
        for row in summary[:3]:
            app = row["app"]
            sec = row["total_sec"]
            sessions = row["sessions"]
            minutes = int(sec // 60)
            cat = _categorize_app(app)
            icon = {"productivity": " coding", "game": " main", "browser": " browsing",
                    "entertainment": " nonton", "other": ""}.get(cat, "")
            parts.append(f"- {app}{icon}: {minutes} menit ({sessions}x buka)")
        return "\n".join(parts)

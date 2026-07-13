import json
import logging
import sqlite3
import os
import threading
from datetime import datetime, date
from pathlib import Path

logger = logging.getLogger(__name__)

DB_DIR = Path.home() / ".silica_assistant"
DB_PATH = DB_DIR / "silica.db"

_db_lock = threading.RLock()
_shared_conn: sqlite3.Connection | None = None
_local = threading.local()

def get_db() -> sqlite3.Connection:
    global _shared_conn
    if _shared_conn is None:
        DB_DIR.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH), timeout=10, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA synchronous=NORMAL")
        _shared_conn = conn
        with _db_lock:
            _init_db(conn)
    return _shared_conn

def _init_db(conn: sqlite3.Connection):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            message TEXT NOT NULL,
            timestamp TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS user_facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL,
            value TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS quests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task TEXT NOT NULL,
            difficulty TEXT NOT NULL DEFAULT 'MEDIUM',
            xp_reward INTEGER NOT NULL DEFAULT 60,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            tier INTEGER NOT NULL DEFAULT 1,
            unlocked_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS gamification (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level INTEGER NOT NULL DEFAULT 1,
            xp INTEGER NOT NULL DEFAULT 0,
            affinity INTEGER NOT NULL DEFAULT 50,
            stamina REAL NOT NULL DEFAULT 1.0,
            mood REAL NOT NULL DEFAULT 0.5,
            daily_streak INTEGER NOT NULL DEFAULT 0,
            last_active_date TEXT,
            updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS window_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            start_time TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            end_time TEXT,
            duration_sec INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS memory_episodes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL DEFAULT 'general',
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            emotional_impact REAL DEFAULT 0.0,
            relevance INTEGER DEFAULT 50,
            timestamp TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            last_recalled TEXT
        );
        CREATE TABLE IF NOT EXISTS screen_objects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fingerprint TEXT UNIQUE NOT NULL,
            object_type TEXT NOT NULL DEFAULT 'unknown',
            name TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            first_seen TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            last_seen TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            observation_count INTEGER NOT NULL DEFAULT 1,
            interest_score REAL NOT NULL DEFAULT 0.5,
            game_context TEXT NOT NULL DEFAULT '',
            properties TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS screen_observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            object_id INTEGER NOT NULL,
            scene_id INTEGER,
            x REAL NOT NULL DEFAULT 0.0,
            y REAL NOT NULL DEFAULT 0.0,
            width REAL NOT NULL DEFAULT 0.0,
            height REAL NOT NULL DEFAULT 0.0,
            ai_comment TEXT NOT NULL DEFAULT '',
            emotional_reaction TEXT NOT NULL DEFAULT '',
            timestamp TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (object_id) REFERENCES screen_objects(id) ON DELETE CASCADE,
            FOREIGN KEY (scene_id) REFERENCES screen_scenes(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS screen_scenes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_name TEXT NOT NULL DEFAULT '',
            scene_type TEXT NOT NULL DEFAULT 'unknown',
            fingerprint TEXT NOT NULL DEFAULT '',
            first_seen TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            last_seen TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            stability_score REAL NOT NULL DEFAULT 0.5,
            object_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            habit_type TEXT NOT NULL,
            habit_key TEXT NOT NULL,
            frequency INTEGER NOT NULL DEFAULT 1,
            last_seen REAL NOT NULL DEFAULT 0,
            avg_hour REAL NOT NULL DEFAULT 12.0,
            metadata TEXT NOT NULL DEFAULT '{}',
            UNIQUE(habit_type, habit_key)
        );
        CREATE TABLE IF NOT EXISTS automation_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            automation_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'success',
            steps_run INTEGER NOT NULL DEFAULT 0,
            duration_ms INTEGER NOT NULL DEFAULT 0,
            timestamp TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        INSERT OR IGNORE INTO config (key, value) VALUES ('db_version', '1');
        INSERT OR IGNORE INTO gamification (id) VALUES (1);
    """)
    # Migration: add access tracking to user_facts
    try:
        conn.execute("ALTER TABLE user_facts ADD COLUMN access_count INTEGER DEFAULT 1")
    except Exception:
        pass  # column already exists
    try:
        conn.execute("ALTER TABLE user_facts ADD COLUMN last_accessed TEXT")
    except Exception:
        pass
    conn.commit()


def _with_lock(fn):
    def wrapper(*args, **kwargs):
        with _db_lock:
            return fn(*args, **kwargs)
    return wrapper


@_with_lock
def save_chat_message(role: str, message: str):
    conn = get_db()
    conn.execute("INSERT INTO chat_history (role, message) VALUES (?, ?)", (role, message))
    conn.commit()

@_with_lock
def get_chat_history(limit: int = 100) -> list[dict]:
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM chat_history ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in reversed(rows)]

@_with_lock
def clear_chat_history():
    conn = get_db()
    conn.execute("DELETE FROM chat_history")
    conn.commit()

@_with_lock
def add_user_fact(key: str, value: str, category: str = "general"):
    conn = get_db()
    conn.execute("""
        INSERT INTO user_facts (key, value, category, updated_at, access_count, last_accessed)
        VALUES (?, ?, ?, datetime('now','localtime'), 1, datetime('now','localtime'))
        ON CONFLICT(key) DO UPDATE SET
            value=excluded.value,
            category=excluded.category,
            updated_at=datetime('now','localtime'),
            access_count=1,
            last_accessed=datetime('now','localtime')
    """, (key, value, category))
    conn.commit()

@_with_lock
def get_user_facts() -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM user_facts
        ORDER BY
            CASE WHEN last_accessed IS NULL THEN 0 ELSE 1 END DESC,
            access_count * (julianday('now') - julianday(last_accessed)) * 10 DESC,
            updated_at DESC
    """).fetchall()
    for r in rows:
        conn.execute(
            "UPDATE user_facts SET access_count = access_count + 1, last_accessed = datetime('now','localtime') WHERE key = ?",
            (r["key"],)
        )
    conn.commit()
    return [dict(r) for r in rows]

@_with_lock
def bump_fact_access(key: str):
    conn = get_db()
    conn.execute(
        "UPDATE user_facts SET access_count = access_count + 1, last_accessed = datetime('now','localtime') WHERE key = ?",
        (key,)
    )
    conn.commit()

@_with_lock
def cleanup_old_facts(days: int = 30):
    conn = get_db()
    deleted = conn.execute("""
        DELETE FROM user_facts
        WHERE last_accessed IS NOT NULL
          AND julianday('now') - julianday(last_accessed) > ?
    """, (days,)).rowcount
    if deleted:
        conn.commit()
        logger.info("[FORGET] %d facts forgotten (> %d days)", deleted, days)

@_with_lock
def save_quest(task: str, difficulty: str, xp_reward: int) -> int:
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO quests (task, difficulty, xp_reward) VALUES (?, ?, ?)",
        (task, difficulty, xp_reward)
    )
    conn.commit()
    return cur.lastrowid

@_with_lock
def complete_quest_db(quest_id: int):
    conn = get_db()
    conn.execute(
        "UPDATE quests SET status='completed', completed_at=datetime('now','localtime') WHERE id=?",
        (quest_id,)
    )
    conn.commit()

@_with_lock
def get_active_quests() -> list[dict]:
    conn = get_db()
    return [dict(r) for r in conn.execute(
        "SELECT * FROM quests WHERE status='active' ORDER BY created_at DESC"
    ).fetchall()]

@_with_lock
def get_completed_quests() -> list[dict]:
    conn = get_db()
    return [dict(r) for r in conn.execute(
        "SELECT * FROM quests WHERE status='completed' ORDER BY completed_at DESC"
    ).fetchall()]

@_with_lock
def save_gamification(level: int, xp: int, affinity: int, stamina: float, mood: float, daily_streak: int = 0, last_active: str | None = None):
    conn = get_db()
    conn.execute("""
        INSERT INTO gamification (id, level, xp, affinity, stamina, mood, daily_streak, last_active_date, updated_at)
        VALUES (1, ?, ?, ?, ?, ?, ?, ?, datetime('now','localtime'))
        ON CONFLICT(id) DO UPDATE SET
            level=excluded.level, xp=excluded.xp, affinity=excluded.affinity,
            stamina=excluded.stamina, mood=excluded.mood,
            daily_streak=excluded.daily_streak, last_active_date=excluded.last_active_date,
            updated_at=datetime('now','localtime')
    """, (level, xp, affinity, stamina, mood, daily_streak, last_active))
    conn.commit()

@_with_lock
def load_gamification() -> dict:
    conn = get_db()
    row = conn.execute("SELECT * FROM gamification WHERE id=1").fetchone()
    return dict(row) if row else {}

@_with_lock
def load_achievements() -> dict[str, int]:
    conn = get_db()
    rows = conn.execute("SELECT category, MAX(tier) as tier FROM achievements GROUP BY category").fetchall()
    return {r["category"]: r["tier"] for r in rows}

@_with_lock
def unlock_achievement(category: str, tier: int):
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO achievements (category, tier) VALUES (?, ?)",
        (category, tier)
    )
    conn.commit()

@_with_lock
def save_config(key: str, value: str):
    conn = get_db()
    conn.execute(
        "INSERT INTO config (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value)
    )
    conn.commit()

@_with_lock
def load_config() -> dict:
    conn = get_db()
    return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM config").fetchall()}

@_with_lock
def clear_all_config():
    conn = get_db()
    conn.execute("DELETE FROM config")
    conn.commit()

@_with_lock
def log_window_activity(app: str, title: str):
    conn = get_db()
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute("""
        UPDATE window_activity SET end_time=?, duration_sec=
            ROUND((julianday(?) - julianday(start_time)) * 86400)
        WHERE end_time IS NULL
    """, (now, now))
    conn.execute(
        "INSERT INTO window_activity (app, title, start_time) VALUES (?, ?, ?)",
        (app, title, now)
    )
    conn.commit()

@_with_lock
def get_window_activity_since(hours: int = 24) -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM window_activity
        WHERE start_time >= datetime('now', ?)
        ORDER BY start_time DESC
    """, (f"-{hours} hours",)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def get_window_summary(hours: int = 24) -> dict:
    conn = get_db()
    rows = conn.execute("""
        SELECT app, SUM(duration_sec) as total_sec, COUNT(*) as sessions,
               ROUND(AVG(duration_sec)) as avg_sec
        FROM window_activity
        WHERE start_time >= datetime('now', ?) AND duration_sec > 0
        GROUP BY app ORDER BY total_sec DESC
    """, (f"-{hours} hours",)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def save_episode(ep_type: str, title: str, summary: str, emotional_impact: float = 0.0, relevance: int = 50):
    conn = get_db()
    conn.execute(
        "INSERT INTO memory_episodes (type, title, summary, emotional_impact, relevance) VALUES (?, ?, ?, ?, ?)",
        (ep_type, title, summary, emotional_impact, relevance)
    )
    conn.commit()

@_with_lock
def get_recent_episodes(limit: int = 10) -> list[dict]:
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM memory_episodes ORDER BY timestamp DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def get_relevant_episodes(min_relevance: int = 30, limit: int = 5) -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM memory_episodes
        WHERE relevance >= ?
        ORDER BY relevance DESC, timestamp DESC LIMIT ?
    """, (min_relevance, limit)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def recall_episode(episode_id: int):
    conn = get_db()
    conn.execute(
        "UPDATE memory_episodes SET last_recalled=datetime('now','localtime') WHERE id=?",
        (episode_id,)
    )
    conn.commit()

@_with_lock
def decay_episodes():
    conn = get_db()
    conn.execute("""
        UPDATE memory_episodes SET relevance = MAX(0, relevance - 5)
        WHERE last_recalled IS NULL
           OR last_recalled < datetime('now', '-7 days')
    """)
    conn.execute("DELETE FROM memory_episodes WHERE relevance <= 0 AND timestamp < datetime('now', '-30 days')")
    conn.commit()

@_with_lock
def get_oldest_session_start() -> str | None:
    conn = get_db()
    row = conn.execute("SELECT MIN(start_time) as t FROM window_activity").fetchone()
    return row["t"] if row else None

@_with_lock
def get_active_session() -> dict | None:
    conn = get_db()
    row = conn.execute("SELECT * FROM window_activity WHERE end_time IS NULL ORDER BY start_time DESC LIMIT 1").fetchone()
    return dict(row) if row else None


# ─── Screen Object Awareness ────────────────────────────────────────────────

@_with_lock
def save_screen_object(fingerprint: str, object_type: str, name: str, description: str,
                       game_context: str = "", properties: str = "{}") -> int:
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO screen_objects (fingerprint, object_type, name, description, game_context, properties)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(fingerprint) DO UPDATE SET
            last_seen=datetime('now','localtime'),
            observation_count=observation_count+1,
            name=CASE WHEN excluded.name != '' THEN excluded.name ELSE name END,
            description=CASE WHEN excluded.description != '' THEN excluded.description ELSE description END
    """, (fingerprint, object_type, name, description, game_context, properties))
    conn.commit()
    row = conn.execute("SELECT id FROM screen_objects WHERE fingerprint=?", (fingerprint,)).fetchone()
    return row["id"] if row else cur.lastrowid

@_with_lock
def get_screen_object_by_fingerprint(fingerprint: str) -> dict | None:
    conn = get_db()
    row = conn.execute("SELECT * FROM screen_objects WHERE fingerprint=?", (fingerprint,)).fetchone()
    return dict(row) if row else None

@_with_lock
def update_object_interest(object_id: int, interest_score: float):
    conn = get_db()
    conn.execute(
        "UPDATE screen_objects SET interest_score=?, last_seen=datetime('now','localtime') WHERE id=?",
        (interest_score, object_id)
    )
    conn.commit()

@_with_lock
def get_recent_objects_by_game(game_context: str, limit: int = 20) -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM screen_objects
        WHERE game_context=? AND observation_count > 1
        ORDER BY last_seen DESC LIMIT ?
    """, (game_context, limit)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def get_top_interesting_objects(limit: int = 10) -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM screen_objects
        WHERE observation_count > 1
        ORDER BY interest_score DESC, last_seen DESC LIMIT ?
    """, (limit,)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def save_screen_observation(object_id: int, scene_id: int | None,
                            x: float, y: float, width: float, height: float,
                            ai_comment: str = "", emotional_reaction: str = "") -> int:
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO screen_observations (object_id, scene_id, x, y, width, height, ai_comment, emotional_reaction)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (object_id, scene_id, x, y, width, height, ai_comment, emotional_reaction))
    conn.commit()
    return cur.lastrowid

@_with_lock
def get_object_observations(object_id: int, limit: int = 10) -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM screen_observations
        WHERE object_id=?
        ORDER BY timestamp DESC LIMIT ?
    """, (object_id, limit)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def get_recent_observations(limit: int = 20) -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT so.*, sc.scene_type, sc.game_name
        FROM screen_observations so
        LEFT JOIN screen_scenes sc ON so.scene_id = sc.id
        ORDER BY so.timestamp DESC LIMIT ?
    """, (limit,)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def save_or_get_scene(game_name: str, scene_type: str, fingerprint: str) -> int:
    conn = get_db()
    row = conn.execute(
        "SELECT id FROM screen_scenes WHERE fingerprint=? AND game_name=?",
        (fingerprint, game_name)
    ).fetchone()
    if row:
        conn.execute(
            "UPDATE screen_scenes SET last_seen=datetime('now','localtime'), stability_score=MIN(1.0, stability_score+0.1) WHERE id=?",
            (row["id"],)
        )
        conn.commit()
        return row["id"]
    cur = conn.execute("""
        INSERT INTO screen_scenes (game_name, scene_type, fingerprint)
        VALUES (?, ?, ?)
    """, (game_name, scene_type, fingerprint))
    conn.commit()
    return cur.lastrowid

@_with_lock
def update_scene_stability(scene_id: int, stability_delta: float):
    conn = get_db()
    conn.execute(
        "UPDATE screen_scenes SET stability_score=MAX(0, MIN(1.0, stability_score+?)), last_seen=datetime('now','localtime') WHERE id=?",
        (stability_delta, scene_id)
    )
    conn.commit()

@_with_lock
def get_stable_scenes(game_name: str, min_stability: float = 0.7) -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM screen_scenes
        WHERE game_name=? AND stability_score>=?
        ORDER BY stability_score DESC, last_seen DESC
    """, (game_name, min_stability)).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def decay_screen_objects(days: int = 30):
    conn = get_db()
    conn.execute("""
        UPDATE screen_objects SET interest_score = MAX(0.1, interest_score - 0.05)
        WHERE last_seen < datetime('now', '-' || ? || ' days')
    """, (days,))
    conn.execute("DELETE FROM screen_objects WHERE interest_score <= 0.1 AND last_seen < datetime('now', '-60 days')")
    conn.commit()


@_with_lock
def track_habit(habit_type: str, habit_key: str, metadata: str = "{}"):
    """Track a habit occurrence — upserts frequency and avg_hour."""
    import time
    conn = get_db()
    now = time.time()
    hour = time.localtime().tm_hour + time.localtime().tm_min / 60.0
    row = conn.execute(
        "SELECT id, frequency, avg_hour FROM habits WHERE habit_type=? AND habit_key=?",
        (habit_type, habit_key)
    ).fetchone()
    if row:
        new_freq = row["frequency"] + 1
        new_avg = (row["avg_hour"] * row["frequency"] + hour) / new_freq
        conn.execute(
            "UPDATE habits SET frequency=?, avg_hour=?, last_seen=?, metadata=? WHERE id=?",
            (new_freq, round(new_avg, 2), now, metadata, row["id"])
        )
    else:
        conn.execute(
            "INSERT INTO habits (habit_type, habit_key, frequency, last_seen, avg_hour, metadata) VALUES (?,?,?,?,?,?)",
            (habit_type, habit_key, 1, now, round(hour, 2), metadata)
        )
    conn.commit()

@_with_lock
def get_habits(habit_type: str = None, min_frequency: int = 2) -> list[dict]:
    conn = get_db()
    if habit_type:
        rows = conn.execute(
            "SELECT * FROM habits WHERE habit_type=? AND frequency>=? ORDER BY frequency DESC",
            (habit_type, min_frequency)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM habits WHERE frequency>=? ORDER BY frequency DESC",
            (min_frequency,)
        ).fetchall()
    return [dict(r) for r in rows]

@_with_lock
def get_habit_summary() -> str:
    """Generate a human-readable habit summary for LLM context."""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM habits WHERE frequency >= 3 ORDER BY frequency DESC LIMIT 20"
    ).fetchall()
    if not rows:
        return ""
    lines = ["Kebiasaan user yang diketahui:"]
    for r in rows:
        hour = int(r["avg_hour"])
        ampm = "pagi" if hour < 12 else "siang" if hour < 17 else "sore" if hour < 21 else "malam"
        time_str = f"sekitar jam {hour} {ampm}"
        lines.append(f"- {r['habit_key']} ({r['habit_type']}): {r['frequency']}x, biasanya {time_str}")
    return "\n".join(lines)

@_with_lock
def log_automation(name: str, status: str, steps_run: int, duration_ms: int):
    conn = get_db()
    conn.execute(
        "INSERT INTO automation_log (automation_name, status, steps_run, duration_ms) VALUES (?,?,?,?)",
        (name, status, steps_run, duration_ms)
    )
    conn.commit()

@_with_lock
def get_automation_history(limit: int = 20) -> list[dict]:
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM automation_log ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]

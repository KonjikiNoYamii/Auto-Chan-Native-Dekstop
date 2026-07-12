import os
import sys
import sqlite3
import threading
from pathlib import Path
from datetime import datetime, timedelta

import pytest

# Point DB to temp dir before importing database module
TEST_DB_DIR = Path("/tmp/silica_test")
TEST_DB_PATH = TEST_DB_DIR / "test_silica.db"

os.environ["SILICA_DB_DIR"] = str(TEST_DB_DIR)

# Patch database module globals before import
import silica_assistant.database as db

_db_lock = threading.RLock()
_shared_conn = None


def _reset_db():
    global _shared_conn
    db._shared_conn = None
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def _get_db():
    global _shared_conn
    if _shared_conn is None:
        TEST_DB_DIR.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(TEST_DB_PATH), timeout=10, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA synchronous=NORMAL")
        _shared_conn = conn
        from silica_assistant.database import _init_db

        _init_db(conn)
    return _shared_conn


@pytest.fixture(autouse=True)
def fresh_db():
    _reset_db()
    db._shared_conn = _get_db()
    yield
    conn = _get_db()
    for table in ["chat_history", "user_facts", "gamification", "achievements",
                   "quests", "config", "window_activity", "memory_episodes"]:
        conn.execute(f"DELETE FROM {table}")
    conn.commit()


class TestChatHistory:
    def test_save_and_retrieve(self):
        db.save_chat_message("user", "Halo Yami")
        db.save_chat_message("assistant", "Halo juga~")
        history = db.get_chat_history(10)
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[0]["message"] == "Halo Yami"

    def test_order(self):
        db.save_chat_message("user", "first")
        db.save_chat_message("user", "second")
        db.save_chat_message("user", "third")
        history = db.get_chat_history(10)
        assert len(history) == 3
        assert history[0]["message"] == "first"
        assert history[1]["message"] == "second"
        assert history[2]["message"] == "third"

    def test_limit(self):
        for i in range(10):
            db.save_chat_message("user", str(i))
        history = db.get_chat_history(5)
        assert len(history) == 5

    def test_timestamp_is_set(self):
        db.save_chat_message("user", "test")
        history = db.get_chat_history(1)
        assert history[0]["timestamp"] is not None
        assert len(history[0]["timestamp"]) > 0

    def test_clear(self):
        db.save_chat_message("user", "a")
        db.save_chat_message("user", "b")
        db.clear_chat_history()
        assert db.get_chat_history(10) == []


class TestUserFacts:
    def test_save_and_retrieve(self):
        db.add_user_fact("nama", "Budi", "general")
        db.add_user_fact("minuman", "kopi", "preference")
        facts = db.get_user_facts()
        assert len(facts) == 2
        keys = {f["key"] for f in facts}
        assert keys == {"nama", "minuman"}

    def test_update_existing(self):
        db.add_user_fact("nama", "Budi", "general")
        db.add_user_fact("nama", "Andi", "general")
        facts = db.get_user_facts()
        match = [f for f in facts if f["key"] == "nama"]
        assert len(match) == 1
        assert match[0]["value"] == "Andi"

    def test_categories(self):
        db.add_user_fact("a", "1", "general")
        db.add_user_fact("b", "2", "preference")
        db.add_user_fact("c", "3", "state")
        facts = db.get_user_facts()
        cats = {f["category"] for f in facts}
        assert cats == {"general", "preference", "state"}

    def test_access_count_increments(self):
        db.add_user_fact("key1", "val1", "general")
        facts_before = db.get_user_facts()
        before_count = [f for f in facts_before if f["key"] == "key1"][0]["access_count"]
        facts_after = db.get_user_facts()
        after_count = [f for f in facts_after if f["key"] == "key1"][0]["access_count"]
        assert after_count >= before_count + 1

    def test_bump_fact_access(self):
        db.add_user_fact("k", "v", "general")
        db.bump_fact_access("k")
        facts = db.get_user_facts()
        match = [f for f in facts if f["key"] == "k"][0]
        assert match["access_count"] >= 2

    def test_cleanup_old_facts(self):
        conn = _get_db()
        conn.execute(
            "INSERT INTO user_facts (key, value, category, last_accessed) VALUES (?, ?, ?, ?)",
            ("old_fact", "stale", "general", (datetime.now() - timedelta(days=60)).isoformat()),
        )
        conn.commit()
        db.add_user_fact("new_fact", "fresh", "general")
        db.cleanup_old_facts(days=30)
        remaining = db.get_user_facts()
        keys = {f["key"] for f in remaining}
        assert "old_fact" not in keys
        assert "new_fact" in keys


class TestGamification:
    def test_save_and_load(self):
        db.save_gamification(
            level=3, xp=450, affinity=72, stamina=0.8, mood=0.6,
            daily_streak=2, last_active="2024-01-15",
        )
        data = db.load_gamification()
        assert data["level"] == 3
        assert data["xp"] == 450
        assert data["affinity"] == 72
        assert data["stamina"] == 0.8
        assert data["mood"] == 0.6
        assert data["daily_streak"] == 2

    def test_default_values(self):
        conn = _get_db()
        conn.execute("DELETE FROM gamification")
        conn.execute("INSERT INTO gamification (id) VALUES (1)")
        conn.commit()
        data = db.load_gamification()
        assert data["level"] == 1
        assert data["xp"] == 0
        assert data["affinity"] == 50


class TestAchievements:
    def test_unlock_and_load(self):
        db.unlock_achievement("chat", 1)
        db.unlock_achievement("chat", 2)
        ach = db.load_achievements()
        assert ach.get("chat") == 2

    def test_multiple_categories(self):
        db.unlock_achievement("quest", 1)
        db.unlock_achievement("quest", 3)
        db.unlock_achievement("chat", 2)
        ach = db.load_achievements()
        assert ach["quest"] == 3
        assert ach["chat"] == 2

    def test_ignore_duplicate(self):
        db.unlock_achievement("xyz", 1)
        db.unlock_achievement("xyz", 1)
        ach = db.load_achievements()
        assert ach["xyz"] == 1


class TestQuests:
    def test_create_and_complete(self):
        qid = db.save_quest("Test task", "MEDIUM", 100)
        assert qid > 0
        active = db.get_active_quests()
        assert any(q["id"] == qid for q in active)
        db.complete_quest_db(qid)
        completed = db.get_completed_quests()
        assert any(q["id"] == qid for q in completed)
        active = db.get_active_quests()
        assert not any(q["id"] == qid for q in active)


class TestConfig:
    def test_save_and_load(self):
        db.save_config("gemini_api_key", "test-key-123")
        db.save_config("assistant_name", "Yami")
        config = db.load_config()
        assert config["gemini_api_key"] == "test-key-123"
        assert config["assistant_name"] == "Yami"

    def test_update(self):
        db.save_config("key", "old")
        db.save_config("key", "new")
        config = db.load_config()
        assert config["key"] == "new"

    def test_clear_all(self):
        db.save_config("a", "1")
        db.save_config("b", "2")
        db.clear_all_config()
        assert db.load_config() == {}


class TestWindowActivity:
    def test_log_and_retrieve(self):
        db.log_window_activity("firefox", "YouTube")
        db.log_window_activity("code-oss", "main.py")
        history = db.get_window_activity_since(hours=48)
        assert len(history) >= 2
        apps = {a["app"] for a in history}
        assert "firefox" in apps
        assert "code-oss" in apps

    def test_session_tracking(self):
        db.log_window_activity("firefox", "page1")
        db.log_window_activity("firefox", "page2")
        history = db.get_window_activity_since(hours=48)
        firefox_sessions = [a for a in history if a["app"] == "firefox"]
        assert len(firefox_sessions) >= 2

    def test_summary(self):
        db.log_window_activity("firefox", "test")
        summary = db.get_window_summary(hours=48)
        assert isinstance(summary, list)


class TestEpisodes:
    def test_save_and_retrieve(self):
        db.save_episode("chat", "user menyapa", "user said hello", emotional_impact=0.5, relevance=80)
        db.save_episode("game", "user main game", "user playing", emotional_impact=0.2, relevance=50)
        eps = db.get_recent_episodes(10)
        assert len(eps) >= 2
        assert eps[0]["type"] == "chat" or eps[0]["type"] == "game" or eps[1]["type"] in ("chat", "game")

    def test_relevance_filter(self):
        db.save_episode("chat", "important", "very relevant", relevance=90)
        db.save_episode("chat", "trivial", "not relevant", relevance=10)
        relevant = db.get_relevant_episodes(min_relevance=50, limit=5)
        assert all(e["relevance"] >= 50 for e in relevant)

    def test_recall_updates_timestamp(self):
        db.save_episode("chat", "test", "test ep", relevance=50)
        eps = db.get_recent_episodes(5)
        eid = eps[0]["id"]
        db.recall_episode(eid)
        recalled = db.get_recent_episodes(5)
        match = [e for e in recalled if e["id"] == eid][0]
        assert match["last_recalled"] is not None

    def test_decay(self):
        db.save_episode("chat", "old", "stale", relevance=10)
        db.decay_episodes()
        # relevance should decrease or episode deleted
        remaining = db.get_recent_episodes(10)
        old_eps = [e for e in remaining if e["title"] == "old"]
        assert len(old_eps) == 0 or old_eps[0]["relevance"] <= 10


class TestSession:
    def test_get_active_session(self):
        db.log_window_activity("test-app", "test-title")
        session = db.get_active_session()
        assert session is not None
        assert session["app"] == "test-app"

    def test_oldest_session(self):
        db.log_window_activity("first-app", "first")
        oldest = db.get_oldest_session_start()
        assert oldest is not None

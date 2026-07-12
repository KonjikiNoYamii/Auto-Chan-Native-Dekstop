import logging
import json
import re
from datetime import datetime
from typing import Callable

from silica_assistant.database import add_user_fact, get_user_facts

logger = logging.getLogger(__name__)

EXTRACTION_SYSTEM_PROMPT = """Kamu adalah sistem ekstraksi fakta. Dari percakapan berikut, ekstrak fakta-fakta tentang user.

Format output: JSON array of objects dengan key dan value.
Contoh: [{"key": "nama", "value": "Andi", "category": "identity"}, {"key": "hobi", "value": "main game", "category": "interest"}]

KATEGORI YANG VALID:
- identity: nama, umur, gender, lokasi
- interest: hobi, game favorit, makanan kesukaan, anime/music favorit
- habit: kebiasaan (begadang, olahraga, dll)
- work: pekerjaan, kuliah, project
- preference: suka/tidak suka sesuatu
- personality: sifat user
- relationship: tentang hubungan dengan user
- fact: fakta umum

HANYA output JSON array. Jika tidak ada fakta baru, output []."""

FACT_EXTRACTION_ASK = """Dari percakapan berikut, apakah ada fakta baru tentang user yang perlu diingat?
Percakapan:
User: {user_msg}
{ai_msg}

Output JSON array. Jika tidak ada, output []. Jika ada, gunakan format: [{{"key": "...", "value": "...", "category": "..."}}]"""


class MemoryManager:
    def __init__(self, llm_call_fn: Callable | None = None):
        self._llm_call = llm_call_fn
        self._session_facts: set[str] = set()

    def set_llm_call_fn(self, fn: Callable):
        self._llm_call = fn

    def extract_facts(self, user_message: str, ai_response: str = ""):
        if not self._llm_call:
            return
        ai_part = f"AI: {ai_response}" if ai_response else ""
        prompt = FACT_EXTRACTION_ASK.format(user_msg=user_message, ai_msg=ai_part)
        messages = [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
        try:
            result = self._llm_call(messages, images=None)
            if not result:
                return
            result = result.strip()
            if result.startswith("```"):
                result = re.sub(r"^```(?:json)?\s*", "", result)
                result = re.sub(r"\s*```$", "", result)
            facts = json.loads(result)
            if isinstance(facts, list):
                for fact in facts:
                    key = fact.get("key", "").strip().lower()
                    value = fact.get("value", "").strip()
                    category = fact.get("category", "general")
                    if key and value:
                        add_user_fact(key, value, category)
                        self._session_facts.add(key)
                        logger.info("[MEMORI] %s: %s (%s)", key, value, category)
        except (json.JSONDecodeError, Exception) as e:
            logger.debug("[MEMORI] extraction skip: %s", e)

    def get_facts_context(self) -> str:
        facts = get_user_facts()
        if not facts:
            return ""
        lines = []
        for f in facts:
            key = f["key"]
            value = f["value"]
            lines.append(f"- {key}: {value}")
        return "\n".join(lines)

    def get_session_facts_count(self) -> int:
        return len(self._session_facts)

    def build_memory_block(self, mood_manager=None) -> str:
        parts = []
        now = datetime.now()
        time_str = now.strftime("%H:%M")
        date_str = now.strftime("%A, %d %B %Y")

        parts.append(f"[STATUS]")
        parts.append(f"Waktu: {date_str} pukul {time_str}")

        if mood_manager:
            mood_desc = self._describe_mood(mood_manager.mood)
            affinity_desc = self._describe_affinity(mood_manager.affinity)
            parts.append(f"Suasana hatimu: {mood_desc} ({mood_manager.mood:.1f}/1.0)")
            parts.append(f"Hubungan dengan user: {affinity_desc} (affinity {mood_manager.affinity}/100)")
            parts.append(f"Level: {mood_manager.level} | Streak: {mood_manager.daily_streak} hari")

        facts_context = self.get_facts_context()
        if facts_context:
            parts.append("")
            parts.append("[YANG KAMU INGAT TENTANG USER]")
            parts.append(facts_context)

        return "\n".join(parts)

    def _describe_mood(self, mood: float) -> str:
        if mood < 0.2:
            return "sedang sangat buruk"
        elif mood < 0.4:
            return "sedang buruk"
        elif mood < 0.6:
            return "biasa aja"
        elif mood < 0.8:
            return "cukup baik"
        else:
            return "sangat baik"

    def _describe_affinity(self, affinity: int) -> str:
        if affinity < 20:
            return "dingin, hampir tidak kenal"
        elif affinity < 40:
            return "mulai terbiasa"
        elif affinity < 60:
            return "cukup dekat"
        elif affinity < 80:
            return "dekat"
        elif affinity < 95:
            return "sangat dekat, ada rasa percaya"
        else:
            return "spesial, benar-benar percaya"

import json
import re
import logging
import requests

logger = logging.getLogger(__name__)

DETECTION_PROMPT_TEMPLATE = """Kamu adalah {personality_name}, {personality_desc}

Kamu sedang melihat layar komputer user. Tugas kamu: deteksi objek-objek MENARIK di layar ini.

Konteks scene: {scene_type} di game {game_name}
{scene_hint}

WAJIB kembalikan response dalam format JSON murni (tanpa markdown, tanpa ```):
{{
  "objects": [
    {{
      "name": "nama objek (contoh: Firefly, Silver Wolf, HP Bar, Boss)",
      "type": "character/item/enemy/effect/ui/info",
      "description": "deskripsi singkat yang bisa diingat nanti",
      "x": 0.5,
      "y": 0.3,
      "w": 0.15,
      "h": 0.2,
      "interest_reason": "kenapa objek ini menarik",
      "interest_score": 0.8
    }}
  ],
  "scene_summary": "ringkasan singkat apa yang terjadi di layar"
}}

KOORDINAT (x, y, w, h) dalam format relatif 0.0 - 1.0:
- x, y = posisi pojok kiri atas objek
- w, h = lebar dan tinggi objek
- Contoh: x=0.5, y=0.5, w=0.2, h=0.3 artinya objek di tengah layar

MAXIMAL 5 objek paling menarik. Urutkan dari yang paling menarik.
interest_score: 0.0 (tidak menarik) sampai 1.0 (sangat menarik)
Hanya sertakan objek dengan interest_score >= 0.4.

JANGAN komentar. HANYA kembalikan JSON."""


class ObjectDetector:
    def __init__(self, config: dict):
        self.config = config
        self._api_calls_today = 0
        self._last_api_date = ""
        self._min_interval_sec = 300
        self._last_api_call = 0.0

    def detect_objects(self, image_base64: str, scene_type: str = "unknown",
                       game_name: str = "", scene_hint: str = "",
                       personality_name: str = "Yami",
                       personality_desc: str = "alien assassin tsundere") -> list[dict] | None:
        api_key = self.config.get("gemini_api_key", "")
        if not api_key:
            logger.warning("[ObjectDetector] No Gemini API key set")
            return None
        import time
        now = time.time()
        if now - self._last_api_call < self._min_interval_sec:
            logger.debug("[ObjectDetector] Cooldown active, skipping")
            return None
        prompt = DETECTION_PROMPT_TEMPLATE.format(
            personality_name=personality_name,
            personality_desc=personality_desc,
            scene_type=scene_type,
            game_name=game_name or "tidak diketahui",
            scene_hint=scene_hint,
        )
        result = self._call_gemini_vision(api_key, prompt, image_base64)
        if result is None:
            return None
        self._last_api_call = now
        self._api_calls_today += 1
        return self._parse_objects(result)

    def _call_gemini_vision(self, api_key: str, prompt: str, image_base64: str) -> str | None:
        model = self.config.get("gemini_api_model", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        parts = [
            {"text": prompt},
            {"inline_data": {"mime_type": "image/jpeg", "data": image_base64}},
        ]
        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": 1024,
            },
        }
        try:
            resp = requests.post(url, json=payload, timeout=60)
            if resp.status_code == 429:
                logger.warning("[ObjectDetector] Rate limited (429)")
                return None
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "").strip()
            return None
        except requests.exceptions.HTTPError as e:
            logger.error("[ObjectDetector] HTTP error %s: %s", resp.status_code, e)
            return None
        except Exception as e:
            logger.error("[ObjectDetector] Request failed: %s", e)
            return None

    def _parse_objects(self, text: str) -> list[dict]:
        text = text.strip()
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text)
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r'\{[\s\S]*\}', text)
            if match:
                try:
                    data = json.loads(match.group())
                except json.JSONDecodeError:
                    logger.warning("[ObjectDetector] Failed to parse JSON: %s", text[:200])
                    return []
            else:
                logger.warning("[ObjectDetector] No JSON found in response: %s", text[:200])
                return []
        objects = data.get("objects", [])
        valid = []
        for obj in objects:
            if not isinstance(obj, dict):
                continue
            x = float(obj.get("x", 0.5))
            y = float(obj.get("y", 0.5))
            w = float(obj.get("w", 0.1))
            h = float(obj.get("h", 0.1))
            x = max(0.0, min(1.0, x))
            y = max(0.0, min(1.0, y))
            w = max(0.01, min(1.0, w))
            h = max(0.01, min(1.0, h))
            interest = float(obj.get("interest_score", 0.5))
            if interest < 0.4:
                continue
            valid.append({
                "name": str(obj.get("name", "unknown")),
                "type": str(obj.get("type", "unknown")),
                "description": str(obj.get("description", "")),
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "cx": x + w / 2,
                "cy": y + h / 2,
                "interest_reason": str(obj.get("interest_reason", "")),
                "interest_score": interest,
            })
        valid.sort(key=lambda o: o["interest_score"], reverse=True)
        return valid[:5]

    @property
    def api_calls_today(self) -> int:
        return self._api_calls_today

    @property
    def can_call_api(self) -> bool:
        import time
        return time.time() - self._last_api_call >= self._min_interval_sec

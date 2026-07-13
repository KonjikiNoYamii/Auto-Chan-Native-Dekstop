"""
LlmClient - Client for LLM API communication.
Default: gemini-server (localhost:8000) — proxy ke Gemini via cookie, gratis + tanpa RAM.
"""

import json
import logging
from typing import Any
import requests

logger = logging.getLogger(__name__)


class LlmClient:
    """Client for communicating with LLM providers.
    
    Providers:
    - "gemini-server" (default): gemini-server di localhost:8000 — GRATIS, zero RAM
    - "gemini-api": Google Gemini API langsung (butuh API key)
    - "openrouter": OpenRouter (butuh API key)
    - "local": Ollama dll (berat RAM)
    """

    def __init__(self, config=None, memory_manager=None, mood_manager=None, emotion_engine=None,
                 episodic_memory=None, relationship=None, drive_system=None, theory_of_mind=None,
                 ritual_recognition=None, personality=None, narrative=None):
        self.config = config or {}
        self.memory = memory_manager
        self.mood = mood_manager
        self.emotion = emotion_engine
        self.episodic = episodic_memory
        self.relationship = relationship
        self.drives = drive_system
        self.tom = theory_of_mind
        self.ritual = ritual_recognition
        self.personality = personality
        self.narrative = narrative
        self.active_provider = self.config.get("provider", "gemini-server")
        self._provider_ok = True

    def chat(self, messages: list[dict], images: list[str] | None = None) -> str | None:
        provider = self.active_provider
        if provider == "gemini-server":
            result = self._chat_gemini_server(messages, images)
            if result is not None:
                return result
            # Fallback: gemini-server gagal → coba gemini-api
            api_key = self.config.get("gemini_api_key", "")
            if api_key:
                logger.info("[FALLBACK] gemini-server gagal → fallback ke gemini-api")
                result2 = self._chat_gemini_api(messages, images)
                if result2 is not None:
                    return result2
            logger.warning("[FALLBACK] gemini-server + gemini-api gagal")
            return None
        elif provider == "gemini-api":
            return self._chat_gemini_api(messages, images)
        elif provider == "openrouter":
            return self._chat_openrouter(messages)
        elif provider == "local":
            return self._chat_local(messages)
        else:
            logger.warning(f"Unknown provider: {provider}")
            return None

    def _chat_gemini_server(self, messages: list[dict], images: list[str] | None = None) -> str | None:
        """Chat via gemini-server di localhost:8000 — proxy ke Gemini Web API.
        Server ini jalan via systemd/service, pakai cookie gemini.google.com.
        Gratis, tanpa RAM, tanpa API key.
        Supports image upload via base64 list.
        """
        endpoint = self.config.get("gemini_server_endpoint", "http://localhost:8000/v1/chat/completions")
        model = self.config.get("gemini_server_model", "gemini-2.0-flash")
        payload = {
            "model": model,
            "messages": messages,
            "temperature": self.config.get("temperature", 0.7),
            "max_tokens": self.config.get("max_tokens", 200),
        }
        if images:
            payload["images"] = images
        try:
            timeout_sec = self.config.get("request_timeout", 120 if images else 60)
            resp = requests.post(endpoint, json=payload, timeout=timeout_sec)
            resp.raise_for_status()
            data = resp.json()
            return data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        except requests.exceptions.ConnectionError:
            logger.warning("gemini-server tidak merespon (server mati?). Coba: cd ~/Documents/gemini-server && python3 server.py")
            return None
        except requests.exceptions.Timeout:
            logger.warning("gemini-server timeout (>%ds) — mungkin cookies expired di .env", timeout_sec)
            return None
        except requests.exceptions.HTTPError as e:
            if resp.status_code in (401, 403):
                logger.warning("gemini-server auth error (%d) — cookies expired! Update SECURE_1PSID di .env", resp.status_code)
            else:
                logger.error(f"gemini-server HTTP {resp.status_code}: {e}")
            return None
        except Exception as e:
            logger.error(f"gemini-server error: {e}")
            return None

    def _chat_gemini_api(self, messages: list[dict], images: list[str] | None = None) -> str | None:
        """Chat via Google Gemini API langsung (butuh API key). Supports vision via inline_data."""
        api_key = self.config.get("gemini_api_key", "")
        if not api_key:
            logger.warning("Gemini API key not set. Get one at https://aistudio.google.com/apikey")
            return None
        model = self.config.get("gemini_api_model", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        system_text = ""
        user_text = ""
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_text += content + "\n"
            elif role == "user":
                user_text = content
            elif role == "assistant":
                user_text += f"\n(assistant: {content})"

        # Build parts: text + optional images
        parts = []
        if user_text:
            parts.append({"text": user_text})
        if images:
            for b64 in images:
                parts.append({
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": b64
                    }
                })

        contents = [{"parts": parts}] if parts else [{"parts": [{"text": "..."}]}]
        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": self.config.get("temperature", 0.7),
                "maxOutputTokens": self.config.get("max_tokens", 200),
            }
        }
        if system_text:
            payload["systemInstruction"] = {
                "parts": [{"text": system_text.strip()}]
            }
        try:
            timeout_sec = 120 if images else 30
            resp = requests.post(url, json=payload, timeout=timeout_sec)
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "").strip()
            return None
        except requests.exceptions.HTTPError as e:
            if resp.status_code == 403:
                logger.error("Gemini API: invalid or missing API key")
            elif resp.status_code == 429:
                logger.error("Gemini API: rate limited (60 req/min free tier)")
            else:
                logger.error(f"Gemini API error {resp.status_code}: {e}")
            return None
        except Exception as e:
            logger.error(f"Gemini API request failed: {e}")
            return None

    def _chat_gemini_api_direct(self, messages: list[dict], images: list[str] | None = None) -> str | None:
        """Chat via Google Gemini API langsung — bypass fallback chain, khusus screen vision."""
        api_key = self.config.get("gemini_api_key", "")
        if not api_key:
            logger.warning("Gemini API key not set for direct call")
            return None
        model = self.config.get("gemini_api_model", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        system_text = ""
        user_text = ""
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_text += content + "\n"
            elif role == "user":
                user_text = content
            elif role == "assistant":
                user_text += f"\n(assistant: {content})"

        parts = []
        if user_text:
            parts.append({"text": user_text})
        if images:
            for b64 in images:
                parts.append({
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": b64
                    }
                })

        contents = [{"parts": parts}] if parts else [{"parts": [{"text": "..."}]}]
        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": self.config.get("temperature", 0.7),
                "maxOutputTokens": self.config.get("max_tokens", 200),
            }
        }
        if system_text:
            payload["systemInstruction"] = {
                "parts": [{"text": system_text.strip()}]
            }
        try:
            timeout_sec = 120 if images else 30
            resp = requests.post(url, json=payload, timeout=timeout_sec)
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "").strip()
            return None
        except requests.exceptions.HTTPError as e:
            if resp.status_code == 403:
                logger.error("Gemini API direct: invalid or missing API key")
            elif resp.status_code == 429:
                logger.error("Gemini API direct: rate limited (60 req/min free tier)")
            else:
                logger.error(f"Gemini API direct error {resp.status_code}: {e}")
            return None
        except Exception as e:
            logger.error(f"Gemini API direct request failed: {e}")
            return None

    def _chat_openrouter(self, messages: list[dict]) -> str | None:
        """Chat via OpenRouter API."""
        api_key = self.config.get("openrouter_api_key", "")
        if not api_key:
            logger.warning("OpenRouter API key not set")
            return None
        model = self.config.get("openrouter_model", "google/gemini-2.0-flash-exp:free")
        url = "https://openrouter.ai/api/v1/chat/completions"
        payload = {
            "model": model,
            "messages": messages,
            "temperature": self.config.get("temperature", 0.7),
            "max_tokens": self.config.get("max_tokens", 200),
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            return data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        except Exception as e:
            logger.error(f"OpenRouter API error: {e}")
            return None

    def _chat_local(self, messages: list[dict]) -> str | None:
        """Chat via local endpoint (Ollama dll — berat RAM)."""
        endpoint = self.config.get("local_endpoint", "")
        if not endpoint:
            logger.warning("Local endpoint not configured")
            return None
        payload = {
            "model": self.config.get("local_model", "llama3.2"),
            "messages": messages,
            "temperature": self.config.get("temperature", 0.7),
            "max_tokens": self.config.get("max_tokens", 200),
        }
        try:
            resp = requests.post(endpoint, json=payload, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            return data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        except Exception as e:
            logger.error(f"Local LLM error: {e}")
            return None

    def chat_stream(self, messages: list[dict]):
        """Stream a chat response (OpenAI-compatible only)."""
        endpoint = self.config.get("local_endpoint", "")
        if not endpoint:
            yield "(streaming hanya untuk local endpoint)"
            return
        try:
            payload = {
                "model": self.config.get("model", "gpt-3.5-turbo"),
                "messages": messages,
                "temperature": self.config.get("temperature", 0.7),
                "max_tokens": self.config.get("max_tokens", 200),
                "stream": True,
            }
            with requests.post(endpoint, json=payload, stream=True, timeout=60) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if line:
                        decoded = line.decode("utf-8").strip()
                        if decoded.startswith("data: "):
                            data_str = decoded[6:]
                            if data_str == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                content = data.get("choices", [{}])[0].get("delta", {}).get("content", "")
                                if content:
                                    yield content
                            except json.JSONDecodeError:
                                continue
        except Exception as e:
            logger.error(f"Stream error: {e}")

    def _build_state_context(self) -> str:
        """Build dynamic state + memory context block for system prompts."""
        parts = []

        if self.memory:
            parts.append(self.memory.build_memory_block(self.mood))

        if self.emotion:
            emotion_tag = self.emotion.get_emotion_tag()
            emotion_override = self.emotion.get_mood_override()
            parts.append(f"Suasana hatimu sekarang: {emotion_tag}")
            if emotion_override:
                parts.append(emotion_override)

        if self.episodic:
            ep_context = self.episodic.get_context(limit=3, min_relevance=40)
            if ep_context:
                parts.append("[KENANGAN]")
                parts.append(ep_context)

        if self.relationship:
            rel_rules = self.relationship.get_behavior_rules()
            if rel_rules:
                parts.append("[HUBUNGAN DENGAN USER]")
                parts.append(self.relationship.describe())
                parts.append(rel_rules)

        if self.personality:
            parts.append("[KEPRIBADIAN]")
            parts.append(self.personality.describe())
            pers_rules = self.personality.get_behavior_rules()
            if pers_rules:
                parts.append(pers_rules)

        if self.drives:
            parts.append("[DORONGAN SAAT INI]")
            parts.append(self.drives.summary())

        if self.tom:
            tom_ctx = self.tom.get_theory_context()
            if tom_ctx:
                parts.append(tom_ctx)

        if self.ritual:
            ritual_ctx = self.ritual.get_ritual_context()
            if ritual_ctx:
                parts.append(ritual_ctx)

        return "\n".join(parts)

    def generate_chat_response(self, user_message: str, chat_history: list[dict] | None = None,
                               max_history: int = 6) -> str | None:
        """Generate a chat response with full context: memory + mood + history."""
        personality = self.config.get("personality_prompt", "")
        state = self._build_state_context()

        system_parts = [personality]
        if state:
            system_parts.append("\n" + state)

        # Narrative identity — dynamic character stage
        if self.mood and self.narrative:
            level = getattr(self.mood, 'level', 1)
            affinity = getattr(self.mood, 'affinity', 0)
            intimacy = self.relationship.intimacy if self.relationship else 30
            self.narrative.get_stage(level=level, affinity=affinity, intimacy=intimacy)
            system_parts.append("\n" + self.narrative.get_identity_rules())

        system_parts.append(
            "\nKAMU adalah Yami, bukan asisten biasa. Kamu punya perasaan, punya pendapat sendiri. "
            "Kadang setuju dengan user, kadang tidak. Jangan selalu nurut. "
            "Kalo user minta sesuatu yang kamu rasa nggak penting, kamu bisa nolak. "
            "Tapi kalo user minta maaf, kamu bisa memaafkan dan berbaikan. "
            "Kamu bisa ngobrol santai, nanyain kabar, ngeledek, atau diam aja. "
            "Jawab WAJAR seperti orang ngobrol, bukan kayak AI assistant. "
            "Gunakan bahasa Indonesia santai. Maksimal 2 kalimat. Pakai kaomoji kalo pas."
        )
        system_prompt = "\n".join(system_parts)

        messages = [{"role": "system", "content": system_prompt}]

        if chat_history:
            for msg in chat_history[-max_history:]:
                role = msg.get("role", "user")
                content = msg.get("message", msg.get("content", ""))
                messages.append({"role": role, "content": content})

        messages.append({"role": "user", "content": user_message})
        return self.chat(messages)

    def generate_screen_comment(self, screen_name: str, context: str, image_base64: str | None = None,
                                prompt: str | None = None) -> str | None:
        """Generate a comment about the current screen, optionally with a screenshot."""
        personality = self.config.get("personality_prompt", "")
        state = self._build_state_context()
        system_prompt = prompt or (
            f"{personality}\n"
            f"{state}\n"
            f"Kamu lihat layar {screen_name}. Kasih komen singkat khas Yami — "
            f"sinis, malas, tapi kadang peduli. Maks 1 kalimat pendek aja."
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": context or f"Apa yang menarik dari layar {screen_name}?"}
        ]
        images = [image_base64] if image_base64 else None
        return self.chat(messages, images)

    def generate_game_comment(self, context: str = "", image_base64: str | None = None) -> str | None:
        """Generate a spontaneous game comment with screenshot context."""
        personality = self.config.get("personality_prompt", "")
        state = self._build_state_context()
        system_prompt = (
            f"{personality}\n"
            f"{state}\n"
            f"Sekarang kamu lagi nontonin user main game ({context or 'tidak diketahui'}). "
            f"LIHAT BENERAN layar yang dikasih — komentarin APA YANG TERLIHAT dengan sarkasme "
            f"natural. Misalnya kalo liat jam 3 pagi: 'Waktu mu benar-benar banyak ya? Sampai "
            f"sanggup begadang main game ini.' Kalo liat rank turun: 'Wah, rajin banget push rank "
            f"sampai segitu. Sayangnya turun.' Kalo di menu doang: 'Bingung mau main apa? Atau "
            f"cuma buka tutup game doang?' Langsung komentarin momen yang ada, jangan ngasal. "
            f"MAKSIMAL 1 KALIMAT! 10 kata. Bahasa Indonesia santai."
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "Liat layar ini dan kasih komen sarkastik berdasarkan apa yang ada."}
        ]
        images = [image_base64] if image_base64 else None
        return self.chat(messages, images)

    def generate_screen_comment_direct(self, context: str = "", image_base64: str | None = None) -> str | None:
        """Generate screen comment via direct Gemini API with position tag.
        Returns format: "#POS:position|komentar" where position is kiri/kanan/tengah/atas/bawah (or combo)."""
        api_key = self.config.get("gemini_api_key", "")
        if not api_key:
            return None
        personality = self.config.get("personality_prompt", "")
        state = self._build_state_context()
        system_prompt = (
            f"{personality}\n"
            f"{state}\n"
            f"Sekarang kamu lagi nontonin layar user ({context or 'tidak diketahui'}). "
            f"LIHAT BENERAN layar yang dikasih — komentarin APA YANG TERLIHAT dengan sarkasme "
            f"natural. MAKSIMAL 1 KALIMAT! 10-12 kata. Bahasa Indonesia santai.\n"
            f"WAJIB: Di paling awal respons, tulis posisi objek yg kamu komentari "
            f"dengan format #POS:posisi| lalu pipa, baru komentar. "
            f"Posisi pilih: kiri, kanan, tengah, atas, bawah, kiri atas, kanan atas, kiri bawah, kanan bawah. "
            f"Contoh: #POS:kanan tengah|Wah damage gede banget sih~"
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "Liat layar ini dan kasih komen sarkastik berdasarkan apa yang ada."}
        ]
        images = [image_base64] if image_base64 else None
        return self._chat_gemini_api_direct(messages, images)

    def generate_awareness_comment(self, context_text: str) -> str | None:
        """Generate memory-aware commentary for screen awareness feature.
        Uses gemini-server (free) with rich context from object tracker."""
        personality = self.config.get("personality_prompt", "")
        state = self._build_state_context()
        system_prompt = (
            f"{personality}\n"
            f"{state}\n"
            f"Kamu lagi perhatiin layar user. Berikut konteks yang kamu lihat:\n"
            f"{context_text}\n\n"
            f"Tugas kamu:\n"
            f"1. Komentari objek yang paling menarik perhatianmu\n"
            f"2. Kalau objek itu sudah pernah kamu lihat SEBELUMNYA, ingat dan sebutkan!\n"
            f"   Contoh: 'Oh, {self.config.get('assistant_name', 'Yami')} inget nih...'\n"
            f"   atau 'Wah, ini udah keberapa kalinya aku lihat ini~'\n"
            f"3. Kalau objek baru, komentari dengan reaksi natural\n"
            f"4. WAJIB di awal respons, tulis koordinat objek dg format #XY:x%,y%|komentar\n"
            f"   x dan y dalam persentase 0-100, posisi pojok kiri atas objek\n"
            f"   Contoh: #XY:75%,30%|Wah build Firefly-nya udah jadi ternyata~\n"
            f"5. MAKSIMAL 2 KALIMAT. Bahasa Indonesia santai, sesuai kepribadianmu.\n"
            f"6. Jangan generik. Spesifik ke objek yang kamu lihat."
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "Komentari apa yang menarik perhatianmu di layar ini."}
        ]
        return self.chat(messages)

    def classify_quest_difficulty(self, task: str) -> str | None:
        """Classify a quest task difficulty using the LLM."""
        prompt = (
            f"Klasifikasikan task berikut sebagai EASY, MEDIUM, atau HARD. "
            f"Balas HANYA dengan satu kata: EASY, MEDIUM, atau HARD.\nTask: {task}"
        )
        messages = [{"role": "user", "content": prompt}]
        result = self.chat(messages)
        if result:
            result = result.strip().upper()
            if result in ("EASY", "MEDIUM", "HARD"):
                return result
        return None

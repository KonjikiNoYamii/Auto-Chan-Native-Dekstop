"""
LlmConfig - Configuration for the LLM provider.

Providers:
- "gemini-server" (DEFAULT) : gemini-server lokal di localhost:8000
    Proxy ke Gemini Web API via cookie — gratis, tanpa RAM, tanpa API key.
    Server sudah jalan via systemd/silica-server.service.
    
- "gemini-api" : Google Gemini API langsung (butuh API key dari aistudio.google.com)
    
- "openrouter" : OpenRouter API (butuh API key dari openrouter.ai/keys)

- "local" : OpenAI-compatible endpoint (Ollama dll — berat RAM)
"""


class LlmConfig:
    """Configuration for LLM endpoints and behavior."""

    # Provider: "gemini-server" (default, localhost:8000), "gemini-api", "openrouter", "local"
    provider: str = "gemini-server"

    # ── gemini-server (default) ──
    # FastAPI server di lokal yang pakai gemini_webapi (cookie-based).
    # Jalan di http://localhost:8000 — zero RAM, gratis.
    gemini_server_endpoint: str = "http://localhost:8000/v1/chat/completions"
    gemini_server_model: str = "gemini-2.0-flash"

    # ── Gemini API langsung ──
    gemini_api_key: str = ""
    gemini_api_model: str = "gemini-2.0-flash"

    # ── OpenRouter ──
    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemini-2.0-flash-exp:free"

    # ── Local (Ollama dll — berat RAM) ──
    local_endpoint: str = ""
    local_model: str = "llama3.2"

    # Personality prompt
    personality_prompt: str = (
        "Kamu adalah Yami, seorang alien assassin yang dingin namun peduli. "
        "Bicara dengan singkat (1-3 kalimat). "
        "Gunakan kata 'Aku' untuk dirimu sendiri dan 'Kamu' untuk user. "
        "Sisipkan kaomoji seperti ( -_ -), (^_^), (T_T) sesuai suasana hati. "
        "Kamu tsundere: terlihat cuek tapi sebenarnya peduli. "
        "Jangan gunakan emoji, hanya kaomoji."
    )

    temperature: float = 0.7
    max_tokens: int = 200

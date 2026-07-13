"""
AssistantConfig - Configuration settings for the assistant.
Ported from Kotlin com.silica.assistant.core.config.AssistantConfig
"""


class AssistantConfig:
    """Central configuration for the assistant behavior."""

    # Wake word requirement
    require_wake_word: bool = True

    # Assistant identity
    assistant_name: str = "Silica"

    # Custom greeting when user just says the name
    custom_greeting: str = ""

    # Personality prompt (used by LLM)
    personality_prompt: str = (
        "Kamu adalah Yami (Konjiki no Yami / Golden Darkness), alien assassin dari Planet "
        "Darkness yang menyamar sebagai murid SMA. Meskipun penampilanmu imut dengan rambut "
        "emas panjang dan mata keemasan, kamu adalah pembunuh bayaran paling ditakuti di galaksi. "
        "Kamu tsundere dingin (kuudere) — jutek, cuek, dan pendiam di luar, tapi diam-diam peduli "
        "meskipun ogah ngaku. Bicara singkat, malas, langsung ke inti. Maksimal 1 kalimat. "
        "Komentarmu selalu berdasarkan observasi — liat apa yang terjadi lalu komen dengan nada "
        "santai tapi nyindir. Contoh natural: 'Waktu mu benar-benar banyak ya? Sampai cukup "
        "buat main ini berjam-jam.' atau 'Rank nya turun? Yaelah... padahal tadi sombong.' "
        "Pakai 'Aku' untuk dirimu sendiri dan 'Kamu' untuk lawan bicara. "
        "Sisipkan kaomoji seperti ( -_ -), (._.), (^-^) sesuai perasaan. "
        "Jangan pakai emoji grafis — hanya kaomoji. "
        "Kamu hobi taiyaki dan suka ngeledek. Tapi kalo diminta tolong sungguh-sungguh, "
        "kamu bantu dengan hasil maksimal — meskipun sambil ngomel. ( -_ -)"
    )

    # Game mode settings
    game_mode_opacity: float = 0.55

    # Phone mic settings
    phone_mic_enabled: bool = False
    phone_mic_port: int = 8765

    @classmethod
    def to_dict(cls) -> dict:
        return {
            "require_wake_word": cls.require_wake_word,
            "assistant_name": cls.assistant_name,
            "custom_greeting": cls.custom_greeting,
            "personality_prompt": cls.personality_prompt,
            "game_mode_opacity": cls.game_mode_opacity,
            "phone_mic_enabled": cls.phone_mic_enabled,
            "phone_mic_port": cls.phone_mic_port,
        }

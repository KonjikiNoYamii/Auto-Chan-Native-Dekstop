# Silica Assistant Desktop

**Yami — Desktop Waifu Assistant**  
Port Python (PySide6) dari aplikasi Android Kotlin. Asisten desktop dengan kepribadian, emosi, ingatan, dan kehendak sendiri — terinspirasi oleh Konjiki no Yami (Golden Darkness).

---

## Fitur Utama

### 🧠 Living AI
| Fitur | Deskripsi |
|-------|-----------|
| **Emotion Engine** | 8 dimensi emosi (joy, trust, anger, sadness, dll) dengan decay & trigger dari interaksi |
| **Personality Dynamics** | Big Five (OCEAN) — kepribadian berubah berdasarkan interaksi user |
| **Memory System** | Ekstraksi fakta dari percakapan, episodic memory (momen penting), dan forgetting curve |
| **Drive System** | 4 dorongan internal (curiosity, affiliation, competence, autonomy) |
| **Relationship Model** | 5 dimensi hubungan (trust, intimacy, respect, dependency, comfort) |
| **Narrative Identity** | 3 stage character growth (early → mid → late) |
| **Theory of Mind** | Deduksi kondisi user dari konteks (tidur, makan, stres) |
| **Inner Monologue** | Background thinking tiap 2.5 menit, inisiatif ngomong sendiri |
| **Ritual Recognition** | Deteksi pola mingguan dari aktivitas window |
| **Conflict & Reconciliation** | Bisa nolak, debat, dan rekonsiliasi |

### 🖥️ Desktop Integration
- **Floating Waifu Overlay** — frameless, transparan, draggable, speech bubble
- **Voice Input** — streaming VAD + Google STT, wake word detection
- **TTS** — text-to-speech dengan pyttsx3 (suara Indonesia)
- **Command Pipeline** — 40+ perintah (media, volume, brightness, apps, search)
- **Window Tracking** — lacak aktivitas user (app apa, berapa lama)
- **Screen Capture** — screenshot + AI commentary (game, layar kerja)
- **System Tray** — minimize ke tray

### 🎮 Gamification
- XP & Leveling (exponential curve)
- Affinity (0-100) dengan milestone messages
- Daily streak
- Quest system
- Achievement tiers
- Gift system (keyword-based value mapping)

### 🤖 Multi-Provider LLM
- **gemini-server** (localhost proxy) — default
- **Gemini API** — fallback
- **OpenRouter** — opsi alternatif
- **Local Ollama** — untuk offline

---

## Arsitektur

```
silica_assistant/
├── __main__.py              # Entry point
├── main.py                  # Main window orchestrator
├── database.py              # SQLite thread-safe (RLock, WAL, 8 tables)
│
├── core/
│   ├── command_manager.py        # Command orchestrator
│   ├── command_normalizer.py     # Fuzzy token matching
│   ├── command_aliases.py        # 40+ command aliases
│   ├── wake_word.py              # Wake word detection
│   ├── intent_controller.py      # Desktop app launcher
│   ├── ai_execution_engine.py    # AI code execution
│   │
│   ├── actions/
│   │   ├── action.py             # 40+ action dataclasses
│   │   ├── action_mapper.py      # Command → Action
│   │   └── action_executor.py    # Executor (amixer, xdotool, sysfs)
│   │
│   ├── emotion/
│   │   ├── emotion_engine.py     # 8 emotions + decay
│   │   └── personality.py        # Big Five dynamic
│   │
│   ├── memory/
│   │   ├── memory_manager.py     # Fact extraction + state block
│   │   ├── episodic_memory.py    # Significant moments
│   │   ├── forgetting_curve.py   # Daily cleanup (30d)
│   │   └── narrative_identity.py # Character growth stages
│   │
│   ├── agency/
│   │   ├── drive_system.py       # 4 internal drives
│   │   └── inner_monologue.py    # Background thinking
│   │
│   ├── relationship/
│   │   └── relationship_model.py # 5D relationship
│   │
│   ├── tracker/
│   │   ├── window_tracker.py     # Window polling (5s)
│   │   ├── activity_analyzer.py  # Activity categorization (10min)
│   │   ├── theory_of_mind.py     # User state deduction (15min)
│   │   └── ritual_recognition.py # Weekly pattern detection (1hr)
│   │
│   ├── llm/
│   │   ├── llm_client.py         # Multi-provider + state injection
│   │   ├── llm_config.py         # Configuration
│   │   └── mood_manager.py       # XP, level, affinity, quests
│   │
│   ├── voice/                    # Voice input (Google STT)
│   ├── tts/                      # Text-to-speech (pyttsx3)
│   ├── sound/                    # Sound effects (QMediaPlayer)
│   ├── screen/                   # Screen capture
│   └── config/                   # Assistant config
│
├── overlay/
│   ├── overlay_window.py             # Frameless transparent window
│   ├── waifu_expression_controller.py # Character images
│   ├── waifu_state_manager.py        # State machine
│   ├── game_mode_manager.py          # Game detection
│   └── ...
│
├── ui/
│   ├── main_window.py           # Window orchestrator (819 lines)
│   ├── home_screen.py           # Home with status + quick actions
│   ├── chat_screen.py           # AI chat with history
│   ├── profile_screen.py        # Stats, achievements, quests
│   ├── settings_screen.py       # Multi-tab settings
│   └── guide_screen.py          # Command reference
│
└── assets/
    ├── icongamemode.png
    └── sounds/                  # 9 sound effects
```

---

## Instalasi

### Prasyarat
- Python 3.10+
- PySide6
- PortAudio (`arecord`, `parec`)
- xdotool, xprop
- amixer (ALSA)

### Setup

```bash
git clone <repo-url>
cd SilicaAssistantDekstop
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Menjalankan

```bash
./run.sh
# atau
python -m silica_assistant
```

### Testing

```bash
venv/bin/python -m pytest tests/ -v
```

---

## Konfigurasi

LLM provider bisa diatur di Settings → LLM:
- **gemini-server** (default) — localhost:5000
- **Gemini API** — butuh API key
- **OpenRouter** — butuh API key
- **Local** — Ollama

Wake word: "Silica", "Silika", "Yami" (Indonesia/English)

---

## Bug yang Pernah Ditemukan & Diperbaiki

Lihat [CHANGELOG.md](CHANGELOG.md) untuk daftar lengkap 22 bug yang sudah diperbaiki, termasuk:
- Database deadlock (`Lock()` → `RLock()`)
- Overlay segfault (`paintEvent` dihapus)
- Background hitam (masking dengan `QPainterPath` + `QBitmap`)
- Opacity karakter (`QGraphicsOpacityEffect`)
- Timer error dari background thread (signal Qt)

---

## Perbandingan Fitur

Lihat [FEATURE_COMPARISON.md](FEATURE_COMPARISON.md) untuk status port dari Android (Kotlin) → Desktop (Python).

---

## Lisensi

Hak cipta oleh pengembang. Untuk penggunaan pribadi.

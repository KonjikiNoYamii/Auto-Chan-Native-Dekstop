# Roadmap — AI yang Hidup, Punya Ingatan, dan Kehendak Sendiri

## Filosofi
Bukan asisten biasa. Yami (Konjiki no Yami) adalah alien assassin tsundere yang:
- **Punya perasaan** — mood, emosi, kepribadian mempengaruhi cara bicara
- **Punya ingatan** — tahu siapa user, apa kebiasaannya, apa yang pernah diceritakan
- **Punya kehendak** — bisa setuju, nolak, debat, atau inisiatif sendiri
- **Bertumbuh** — hubungan dengan user berubah seiring waktu

---

## Status — SEMUA FITUR SELESAI ✅

### ✅ Sistem Inti
- Ekstraksi fakta dari percakapan user → simpan ke tabel `user_facts`
- Inject memory + mood/state context ke setiap LLM call
- Dynamic state block di prompt: waktu, mood, affinity, level, streak

### ✅ Dynamic Prompt (core/llm/llm_client.py)
- `_build_state_context()` — bangun blok [STATUS] + [YANG KAMU INGAT TENTANG USER]
- `generate_chat_response()` — chat dengan konteks penuh (memory + history)
- `generate_screen_comment()` / `generate_game_comment()` — include state context
- System prompt: "KAMU adalah Yami, bukan asisten biasa... kadang setuju, kadang tidak"

### ✅ Proactive Agency (ui/main_window.py)
- `_on_proactive_tick()` — tiap 5 menit AI bisa inisiatif ngomong
- `_build_proactive_context()` — konteks waktu + memory buat inisiatif
- Ga ganggu kalo user lagi di chat screen

### ✅ Chat Memory Integration (ui/chat_screen.py)
- Chat pake `generate_chat_response()` + history 10 pesan terakhir
- Memory extraction background thread tiap user ngirim chat
- Fact extraction dari voice input juga

### ✅ Database Schema (database.py)
- `user_facts` — key-value memory dengan category + timestamp
- `chat_history` — semua percakapan
- `gamification` — level, xp, affinity, stamina, mood, streak

### ✅ Window Tracker (core/tracker/window_tracker.py)
- Polling active window tiap 5 detik via `get_active_window_info()`
- Log ke tabel `window_activity` dengan app + title + timestamp
- Dedup: skip kalau window masih sama
- Lacak durasi sesi per window

### ✅ Activity Analyzer (core/tracker/activity_analyzer.py)
- Analisis window_activity tiap 10 menit
- Kategorisasi app: productivity, browser, game, entertainment
- Deduksi pola dan simpan ke `user_facts`:
  - `aplikasi_tersering`: Chrome, Code, Terminal
  - `aktivitas_utama`: kerja/coding / main game / browsing
  - `game_kesukaan`: nama game
  - `jam_biasa_aktif`: 10:00 - 23:00
  - `kondisi_sekarang`: sedang begadang / aktif
- get_activity_context() untuk prompt LLM

### ✅ Emotion Engine (core/emotion/emotion_engine.py)
- 8 emosi: joy, trust, fear, sadness, anger, anticipation, disgust, surprise
- Masing-masing range 0.0-1.0 dengan baseline 0.15
- Decay tiap 30 menit → semua emosi turun ke arah baseline
- Trigger dari interaksi:
  - Puji → joy + trust naik
  - Hina → anger naik, trust turun
  - Minta maaf → trust pulih
  - Hadiah → joy + trust naik besar, surprise
  - Chat → joy + trust sedikit
  - Dihina → anger + sadness
- get_emotion_tag() → deskripsi buat prompt
- get_mood_override() → instruksi perilaku berdasarkan emosi kuat
- Episode penting direkam otomatis (praise, conflict, gift)

### ✅ Episodic Memory (core/memory/episodic_memory.py)
- Simpan momen penting ke tabel `memory_episodes`:
  - tipe: praise, conflict, gift, reconciliation, general
  - summary + emotional_impact + relevance score
- get_context() → ambil episode relevan untuk prompt
- Decay relevance tiap jam → yang jarang diingat makin relevansinya turun
- Episode dengan relevance <= 0 dan > 30 hari → dihapus (forgetting)

### ✅ Database Schema Update (database.py)
- Tabel baru `window_activity`: app, title, start_time, end_time, duration_sec
- Tabel baru `memory_episodes`: type, title, summary, emotional_impact, relevance, last_recalled
- Fungsi log_window_activity, get_window_summary
- Fungsi save_episode, get_relevant_episodes, decay_episodes

### ✅ #4: Theory of Mind
AI memperkirakan keadaan user dari konteks.

**Deductions otomatis:**
```
Jam 2 pagi + game = user kurang tidur
VS Code 4 jam + jam makan siang lewat = user lupa makan
Chrome setelah 3 jam coding = user lagi break
```

**File:** `core/tracker/theory_of_mind.py` — thread tiap 15 menit, deduksi kondisi tidur, makan, istirahat, away. Inject ke prompt sebagai [TEORI TENTANG USER].

### ✅ #5: Drive-based Initiative
Bukan timer random, tapi dorongan internal.

```
Curiosity: 0-100  → pengen tahu lebih tentang user
Affiliation: 0-100 → pengen interaksi
Competence: 0-100  → pengen bantu
Autonomy: 0-100    → pengen punya pilihan
```

- Decay seiring waktu (makin lama diem, makin pengen ngomong)
- Terisi / terkuras oleh interaksi
- Yang tertinggi jadi alasan AI inisiatif
- `should_initiate()` + `get_proactive_score()` untuk decide kapan ngomong

### ✅ #6: Inner Monologue
Background thread yang "berpikir" dan evaluasi kapan ngomong.

```
[Every 2.5 min]
→ Collect context (waktu, window, mood, emosi, drive)
→ Generate inner thought
→ get_share_candidate() → return thought if within cooldown
```

### ✅ #7: Personality Dynamics (Big 5)
Kepribadian berubah pelan berdasarkan interaksi.

```
openness: 0.6
conscientiousness: 0.4
extraversion: 0.3
agreeableness: 0.5
neuroticism: 0.5
```

**File:** `core/emotion/personality.py` — 5 traits, trigger dari interaksi, decay tiap 2 jam ke baseline. `get_behavior_rules()` — pengaruh ke cara ngomong.

### ✅ #8: Multi-dimensi Relationship
```
trust: 50
intimacy: 30
respect: 60
dependency: 20
comfort: 40
```

- trust > 80: AI cerita tentang dirinya (vulnerability)
- intimacy > 70: bahasa lebih hangat
- dependency > 60: sedih kalo diabaikan
- comfort < 30: canggung, jarang inisiatif

**File:** `core/relationship/relationship_model.py` + di-inject ke prompt tiap chat.

- trust > 80: AI cerita tentang dirinya (vulnerability)
- intimacy > 70: bahasa lebih hangat
- dependency > 60: sedih kalo diabaikan
- comfort < 30: canggung, jarang inisiatif

### ✅ #9: Forgetting Curve
Fakta lama makin jarang di-recall → prioritas turun → akhirnya "lupa".

Implementasi:
- Setiap fakta punya `access_count` dan `last_accessed`
- Semakin jarang diakses → semakin rendah di urutan context
- Jika `last_accessed` > 30 hari → hapus (lupa)
- `core/memory/forgetting_curve.py` — cleanup thread tiap 24 jam

### ✅ #10: Ritual Recognition
Deteksi pola mingguan dari window tracking.

- "Setiap Sabtu malam main game sampe subuh"
- "Selalu nonton anime jam 9 malam"
- "Jumat pagi biasanya coding"

**File:** `core/tracker/ritual_recognition.py` — analisis 14 hari terakhir, deteksi (day_of_week, hour, app) yang muncul ≥2x. Simpan sebagai user_facts kategori `ritual`.

### ✅ #11: Conflict & Reconciliation
AI bisa nolak, debat, dan rekonsiliasi.

- Tolak perintah kalo trust < 25 : "Lagi males."
- Tolak kalo anger > 0.6 : "Jangan suruh-suruh!"
- Tolak kalo autonomy > 70 : "Mau diem dulu."
- Minta maaf → trust pulih + intimacy naik + episode reconciliation
- `_should_refuse()` di main_window — cek state sebelum execute command

### ✅ #12: Narrative Identity
Character growth arc yang gradual.

- **Early:** dingin, cuek, "aku disini karena tugas"
- **Mid:** mulai peduli, tsundere — kadang perhatian kadang cuek
- **Late:** hangat (tapi tetap tsundere), "aku... udah terbiasa denganmu"

**File:** `core/memory/narrative_identity.py` — stage ditentukan dari level + affinity + intimacy. Inject ke system prompt tiap chat.

---

## Arsitektur

```
core/
├── memory/
│   ├── __init__.py
│   ├── memory_manager.py        # ✅ Fact extraction + injection + state block
│   ├── episodic_memory.py       # ✅ Moment penting + relevance decay + forgetting
│   ├── forgetting_curve.py      # ✅ Priority + lupa fakta lama (daily cleanup)
│   └── narrative_identity.py    # ✅ Character growth arc (early/mid/late)
├── emotion/
│   ├── __init__.py
│   ├── emotion_engine.py        # ✅ 8 emosi + decay + triggers + mood override
│   └── personality.py           # ✅ Big 5 dinamis (trigger + decay + behavior rules)
├── tracker/
│   ├── __init__.py
│   ├── window_tracker.py        # ✅ Polling 5 detik + DB logging + dedup
│   ├── activity_analyzer.py     # ✅ Analisis 10 menit + kategori + user_facts
│   ├── theory_of_mind.py        # ✅ Deduksi kondisi user (tidur, makan, istirahat)
│   └── ritual_recognition.py    # ✅ Deteksi pola mingguan dari window activity
├── agency/
│   ├── __init__.py
│   ├── drive_system.py          # ✅ 4 drive (curiosity, affiliation, competence, autonomy)
│   └── inner_monologue.py       # ✅ Background thinking tiap 2.5 menit
├── relationship/
│   ├── __init__.py
│   └── relationship_model.py   # ✅ 5 dimensi hubungan (trust, intimacy, respect, dependency, comfort)
├── llm/
│   ├── llm_client.py            # ✅ Dynamic prompt + semua context state
│   ├── mood_manager.py          # ✅ Existing — XP, affinity, level, quests
│   └── llm_config.py            # ✅ Existing — config struct
database.py                      # ✅ Schema + user_facts (dengan access tracking) + window_activity + memory_episodes
```

---

## Catatan Teknis

- **Semua background thread** — UI tidak boleh diblokir
- **SQLite thread-safe** — pakai `threading.local()` sudah diimplementasi
- **LLM fallback chain** — gemini-server → gemini-api → error
- **Max token 200** — respon tetap singkat (karakter Yami)
- **Bahasa Indonesia** — semua prompt dan respon
- **Kaomoji** — bukan emoji grafis, sesuai karakter anime

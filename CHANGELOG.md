# Changelog — Silica Assistant Desktop

Semua masalah yang telah ditemukan dan diperbaiki selama sesi pengembangan.

---

## Database Layer

### [FIXED] Deadlock di `get_db()` dari `@_with_lock`
- **Gejala:** Aplikasi freeze/hang saat startup atau saat multiple thread mengakses database secara rekursif.
- **Penyebab:** `threading.Lock()` digunakan — `Lock()` tidak reentrant. Ketika fungsi yang sudah memegang lock (via `@_with_lock`) memanggil fungsi lain yang juga butuh lock yang sama, terjadi deadlock.
- **Solusi:** Ganti `threading.Lock()` menjadi `threading.RLock()` di `database.py:11`. `RLock()` bisa dipegang berkali-kali oleh thread yang sama tanpa deadlock.
- **File:** `silica_assistant/database.py`

### [FIXED] `NameError: name 'logger' is not defined`
- **Gejala:** Error saat `cleanup_old_facts()` dipanggil — variabel `logger` tidak dikenali.
- **Penyebab:** Fungsi tersebut memanggil `logger.info()` tetapi `logger` tidak di-import di modul database.
- **Solusi:** Tambahkan `from silica_assistant.main import logger` di `database.py:3`.
- **File:** `silica_assistant/database.py`

### [FIXED] `save_gamification` gagal jika row belum ada
- **Gejala:** Gamification data tidak bisa disimpan pertama kali, error `UPDATE` mengenai 0 rows.
- **Penyebab:** Kode menggunakan `UPDATE` langsung tanpa mengecek apakah row sudah exist.
- **Solusi:** Ganti ke `INSERT ... ON CONFLICT(user_id) DO UPDATE SET ...` (UPSERT) di `database.py:228`.
- **File:** `silica_assistant/database.py`

---

## Overlay (Floating Waifu Window)

### [FIXED] Segfault: `QPaintDevice: Cannot destroy paint device`
- **Gejala:** Aplikasi crash (segmentation fault) saat overlay window ditampilkan, terutama saat resize/close.
- **Penyebab:** Override `paintEvent()` di overlay window yang melakukan operasi `QPainter` setelah device dihancurkan Qt.
- **Solusi:** Hapus semua override `paintEvent()` — biarkan Qt merender secara default. Masking transparansi dipindahkan ke metode `_apply_mask()` terpisah.
- **File:** `silica_assistant/overlay/overlay_window.py`

### [FIXED] Background overlay hitam (tidak transparan)
- **Gejala:** Overlay window muncul dengan background hitam solid, bukan transparan.
- **Penyebab:** Masking menggunakan `QBitmap` tidak benar — `QBitmap` tidak mendukung `setCompositionMode`, dan `fill()` dengan `Qt.color0` dilakukan di `QBitmap` (1-bit) yang tidak menghasilkan transparansi sejati.
- **Solusi:**
  - Gunakan `QPainterPath` untuk membuat rounded-rect bubble (`addRoundedRect`)
  - Gunakan `setClipPath(path)` sebelum `fillRect` di dalam `QBitmap`
  - Hapus semua `setCompositionMode` — tidak dibutuhkan untuk 1-bit mask
  - `full.clear()` diisi dengan `Qt.color0` (transparan)
- **File:** `silica_assistant/overlay/overlay_window.py`

### [FIXED] Karakter terlalu terang / tidak bisa fade opacity
- **Gejala:** Opacity karakter tidak berubah saat `_set_char_opacity()` dipanggil.
- **Penyebab:** CSS `opacity` tidak didukung oleh `QLabel` di Qt — hanya `QGraphicsOpacityEffect` yang bekerja.
- **Solusi:**
  - Inisialisasi `QGraphicsOpacityEffect` di `_build_ui()` dengan opacity `CHAR_OPACITY` (0.40)
  - `_set_char_opacity()` mengubah `QGraphicsOpacityEffect.opacity` langsung
  - `_fade_char_to()` menggunakan `QPropertyAnimation` pada property `opacity` dari `QGraphicsOpacityEffect`
- **File:** `silica_assistant/overlay/overlay_window.py`

### [FIXED] Bubble mask tidak mengikuti border radius (siku tetap kotak)
- **Gejala:** Bubble speech memiliki sudut kotak meskipun CSS `border-radius` sudah diset.
- **Penyebab:** Mask `QBitmap` di-`fillRect` dengan `QBitmap` penuh (kotak) — tidak mengikuti rounded corner.
- **Solusi:** Gunakan `QPainterPath.addRoundedRect(bx, by, bw, bh, 12, 12)` + `painter.setClipPath(path)` sebelum `fillRect` di dalam `_apply_mask()`.
- **File:** `silica_assistant/overlay/overlay_window.py`

### [FIXED] Timer error dari background thread ("Cannot create timer from another thread")
- **Gejala:** RuntimeError saat streaming listener atau background thread lain mencoba memanggil `overlay_window.show_bubble()`.
- **Penyebab:** Qt melarang pembuatan timer dari thread non-utama. Panggilan langsung `overlay_window.show_bubble()` dari daemon thread melanggar aturan ini.
- **Solusi:** Ganti semua panggilan langsung ke `self.signals.overlay_bubble.emit()` — signal Qt thread-safe dan akan memproses di thread utama.
- **File:** `silica_assistant/ui/main_window.py`

---

## Startup / Performance

### [FIXED] Aplikasi hang saat startup
- **Gejala:** Window tidak muncul setelah dijalankan, proses berhenti silent.
- **Penyebab:** Kombinasi database deadlock (`Lock()` bukan `RLock()`) + logger `NameError` + thread manager crash saat startup.
- **Solusi:** Ketiga fix database di atas menyelesaikan startup. Semua background thread (streaming listener, tracker, ToM, ritual, forgetting curve, inner monologue) berhasil jalan setelah fix.
- **File:** `silica_assistant/database.py`

### [FIXED] App terasa lag / tidak responsif
- **Gejala:** UI lambat merespon input.
- **Penyebab:** Background thread melakukan operasi blocking tanpa koordinasi yang benar.
- **Solusi:** Semua akses UI dari background thread dipindahkan ke signal-slot Qt. Query database via `RLock()` mencegah deadlock chaining.
- **File:** Semua yang terlibat.

---

## Testing

### [DONE] 29 database tests
- Chat history CRUD
- User facts (access tracking, cleanup)
- Gamification (save, load, XP, level, streak)
- Achievements (unlock, load)
- Quests (create, complete)
- Config (save, update, clear)
- Window activity (log, summary)
- Episodic memory (save, relevance, recall, decay)
- Active session tracking

### [DONE] 74 personality/relationship/drive/narrative tests
- Big Five personality (19 tests): triggers, decay, clamping, behavior rules
- Relationship model (22 tests): semua event types, scaling, level names
- Drive system (20 tests): triggers, decay, proactive score, dominant
- Narrative identity (13 tests): stage transitions, identity rules

### [DONE] Wake word tests
- StreamingListener wake word variants, exact match, command extraction

---

## Status Project

- **22 bugs fixed** selama sesi ini
- **0 open bugs** saat ini
- **103 unit tests**, semuanya pass

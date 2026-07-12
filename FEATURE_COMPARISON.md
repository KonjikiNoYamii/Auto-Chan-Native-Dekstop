# SilicaAssistant — Daftar Fitur Android (Kotlin) vs Status Port ke Desktop (Python)

## 1. Screen Capture & Vision AI

| Fitur | File Android | Desktop | Keterangan |
|-------|-------------|---------|------------|
| Screen capture (MediaProjection) | `ScreenCaptureManager.kt` | BELUM | Bisa pakai `mss`/`PIL` di desktop |
| AI vision commentary | `AutomationEngine.kt` | BELUM | Kirim screenshot ke Gemini vision |
| 3-tier auto-comment | `AutomationEngine.kt` | BELUM | Vision → text AI → app name |
| Game auto-comment periodik | `AutomationEngine.kt` | BELUM | Tiap 3-5 menit |
| "Lihat layar" voice command | `Action.ScreenInfo` | BELUM | Deskripsi layar via AI |

## 2. Automation & Accessibility

| Fitur | File Android | Desktop | Keterangan |
|-------|-------------|---------|------------|
| Tap/click otomatis | `SilicaAccessibilityService.kt` | BELUM | `xdotool`/`ynput` alternatif |
| Swipe/scroll | `SilicaAccessibilityService.kt` | BELUM | |
| Type text via AI | `SilicaAccessibilityService.kt` | BELUM | |
| Smart SSH Click | `ActionExecutor.kt` | BELUM | Screenshot remote → AI → xdotool |

## 3. Advanced Overlay

| Fitur | File Android | Desktop | Keterangan |
|-------|-------------|---------|------------|
| Auto-hide timer | `OverlayService.kt` | BELUM | |
| Konfirmasi dialog | `OverlayService.kt` | BELUM | |
| Charging/battery status | `OverlayService.kt` | BELUM | |
| WiFi status monitor | `OverlayService.kt` | BELUM | |
| Gesture handler | `OverlayService.kt` | BELUM | |
| Notification channel | `OverlayService.kt` | BELUM | |
| Broadcast receivers | `OverlayService.kt` | BELUM | |

## 4. Data & Persistence

| Fitur | File Android | Desktop | Keterangan |
|-------|-------------|---------|------------|
| Memory manager | `MemoryManager.kt` | BELUM | Ekstrak & simpan fakta user |
| Achievement manager | `AchievementManager.kt` | BELUM | 100 achievements |
| Room DAOs (8) | `ChatDao.kt`, dll | BELUM | SQL abstraction |
| Friend/social | `SocialRepository.kt` | BELUM | Firebase-based |

## 5. System

| Fitur | File Android | Desktop | Keterangan |
|-------|-------------|---------|------------|
| Brightness control | `BrightnessController.kt` | BELUM | |
| Media controller | `MediaController.kt` | BELUM | |
| App launcher | `AppLauncher.kt` | BELUM | |
| Update system | `UpdateChecker.kt` | BELUM | |
| Tutorial manager | `TutorialManager.kt` | BELUM | |
| Custom asset manager | `CustomAssetManager.kt` | BELUM | |

## 6. UI Screens (belum di-port)

| Screen | File Android | Status |
|--------|-------------|--------|
| Auth (Firebase login) | `AuthScreen.kt` | BELUM |
| Social (friend list) | `SocialScreen.kt` | BELUM |
| Social Chat | `SocialChatScreen.kt` | BELUM |
| Affinity visualization | `AffinityScreen.kt` | BELUM |
| Debug (AI comment output) | `DebugScreen.kt` | BELUM |
| Onboarding/tutorial | `OnboardingScreen.kt` | BELUM |

## 7. Sudah di-port ke Desktop

| Fitur | Status |
|-------|--------|
| Command pipeline (53 commands, aliases, wake word, action mapper/executor) | SUDAH |
| LLM client (gemini-server, Gemini API, OpenRouter, Ollama) | SUDAH |
| Mood manager (XP, level, affinity, stamina, mood) | SUDAH |
| Database SQLite (chat, config, quests, achievements, SSH, gamification) | SUDAH |
| SSH manager (Paramiko terminal, SFTP, quick commands) | SUDAH |
| Voice recognition (Google Speech API) | SUDAH |
| Sound manager (QMediaPlayer + Android OGG/MP3) | SUDAH |
| Overlay waifu (draggable, mask, bubble, snap, opacity effect) | SUDAH |
| 6 UI screens (Home, Chat, SSH, Profile, Settings, Guide) | SUDAH |
| System tray icon | SUDAH |

---

*Dibuat: Juli 2026*

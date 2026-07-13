"""
CommandManager - Main orchestrator for the command pipeline.
Routes: Voice/Text -> WakeWord -> CommandNormalizer -> ActionMapper -> ActionExecutor
Ported from Kotlin com.silica.assistant.core.CommandManager
"""

import re
import logging
import threading

from silica_assistant.core.command_aliases import CommandAliases
from silica_assistant.core.wake_word import WakeWord
from silica_assistant.core.command_normalizer import CommandNormalizer
from silica_assistant.core.actions.action_mapper import ActionMapper
from silica_assistant.core.actions.action_executor import ActionExecutor
from silica_assistant.core.parser.search_command_parser import SearchCommandParser
from silica_assistant.core.intent_controller import IntentController
from silica_assistant.core.overlay.overlay_event_bus import OverlayEventBus
from silica_assistant.model.command_result import CommandResult

logger = logging.getLogger(__name__)


class CommandManager:
    """
    Main command processing pipeline.
    Handles wake word detection, quest commands, gifting, affinity,
    and routes to the ActionMapper/ActionExecutor pipeline.
    """

    def __init__(self, event_bus: OverlayEventBus | None = None,
                 mood_manager=None,
                 llm_client=None,
                 config=None,
                 game_mode_manager=None,
                 app_launcher=None,
                 media_controller=None,
                 automation_engine=None):
        self.event_bus = event_bus or OverlayEventBus()
        self.mood_manager = mood_manager
        self.llm_client = llm_client
        self.config = config or {}
        self.game_mode_manager = game_mode_manager
        self.app_launcher = app_launcher
        self.media_controller = media_controller
        self.automation_engine = automation_engine

        # Create action executor with dependencies
        self.action_executor = ActionExecutor(
            event_bus=self.event_bus,
            mood_manager=mood_manager,
            game_mode_manager=game_mode_manager,
        )

        self.command_history = []

    def execute(self, raw_input: str, from_voice: bool = False):
        """Process a raw input string through the command pipeline."""
        lower_input = raw_input.lower().strip()

        # ── Automation Detection (before everything else) ──
        if self.automation_engine and self.automation_engine.config.match(lower_input):
            def run_auto():
                self.automation_engine.match_and_execute(lower_input)
            threading.Thread(target=run_auto, daemon=True).start()
            return

        # ── Affinity Logic (Dynamic XP) ──
        if self.mood_manager:
            if any(word in lower_input for word in ["terima kasih", "makasih", "thank"]):
                self.mood_manager.add_affinity(5)
                self.mood_manager.update_mood(0.05)
                # SoundManager.play_chime()
            elif any(word in lower_input for word in ["bodoh", "jelek", "benci"]):
                self.mood_manager.add_affinity(-10)
                self.mood_manager.update_mood(-0.1)
            else:
                self.mood_manager.add_affinity(1)

        # ── Gifting Logic ──
        if lower_input.startswith("kasih hadiah ") or lower_input.startswith("give gift "):
            item = lower_input.removeprefix("kasih hadiah ").removeprefix("give gift ").strip()
            if item and self.mood_manager:
                def gift_async():
                    success, response = self.mood_manager.give_gift(item)
                    self.event_bus.bubble(response)
                threading.Thread(target=gift_async, daemon=True).start()
            return

        # ── Quest System Commands ──
        if lower_input.startswith("tambah quest ") or lower_input.startswith("add quest "):
            task = lower_input.removeprefix("tambah quest ").removeprefix("add quest ").strip()
            if task:
                explicit_difficulty = None
                if "(hard)" in task or "[hard]" in task:
                    explicit_difficulty = "HARD"
                elif "(medium)" in task or "[medium]" in task:
                    explicit_difficulty = "MEDIUM"
                elif "(easy)" in task or "[easy]" in task:
                    explicit_difficulty = "EASY"
                clean_task = re.sub(r'[\[\(](hard|easy|medium)[\]\)]', '', task).strip()

                def add_quest_async():
                    final_diff = explicit_difficulty
                    if final_diff is None:
                        if self.llm_client and hasattr(self.llm_client, 'classify_quest_difficulty'):
                            final_diff = self.llm_client.classify_quest_difficulty(clean_task) or "MEDIUM"
                        else:
                            final_diff = "MEDIUM"
                    if self.mood_manager:
                        self.mood_manager.add_quest(clean_task, final_diff)
                    self.event_bus.bubble(
                        f"Oke, aku sudah catat tugas: '{clean_task}' [{final_diff}]. Semangat kerjanya ya"
                    )
                threading.Thread(target=add_quest_async, daemon=True).start()
            return

        if lower_input.startswith("selesai quest ") or lower_input.startswith("done quest "):
            task = lower_input.removeprefix("selesai quest ").removeprefix("done quest ").strip()
            if task:
                def complete_quest_async():
                    if self.mood_manager:
                        result = self.mood_manager.complete_quest(task)
                        # SoundManager.play_quest_complete()
                        self.event_bus.bubble(result)
                threading.Thread(target=complete_quest_async, daemon=True).start()
            return

        # ── Music/Genre Search Logic ──
        if any(phrase in lower_input for phrase in ["putar lagu", "play music", "putar genre"]):
            query = lower_input
            for phrase in ["putar lagu", "play music", "putar genre"]:
                query = query.replace(phrase, "")
            query = query.strip()
            if query and self.media_controller:
                self.media_controller.play_from_search(query)
            return

        # ── Wake Word Processing ──
        command_keys = set(CommandAliases.aliases.keys())
        require_wake_word = self.config.get("require_wake_word", True)

        if raw_input.strip().lower() in command_keys:
            effective_input = raw_input.lower().strip()
        elif not from_voice and require_wake_word:
            extracted = WakeWord.extract_command(raw_input)
            if extracted is None:
                return  # No wake word, ignore
            effective_input = extracted
        else:
            effective_input = raw_input.lower().strip()

        # Add to history
        self.command_history.insert(0, effective_input)

        # ── Search Query Detection ──
        search_query = SearchCommandParser.parse(effective_input)
        if search_query:
            if self.game_mode_manager and getattr(self.game_mode_manager, 'is_game_mode', False):
                self.event_bus.bubble("Pencarian dinonaktifkan saat mode game")
                return
            self.event_bus.bubble(f"Searching {search_query}")
            IntentController.search_google(search_query)
            return

        # ── Dynamic App Launcher: "buka <app>" ──
        normalized = effective_input.lower().strip()
        if ((normalized.startswith("buka ") or normalized.startswith("open ")) and
                not re.match(r'(buka|open) (aplikasi|app|spotify|youtube|browser|pengaturan|settings)', normalized)):
            prefix = "buka " if normalized.startswith("buka ") else "open "
            app_name = normalized.removeprefix(prefix).strip()
            if IntentController.open_app(app_name):
                self.event_bus.bubble(f"Membuka {app_name}")
            else:
                self.event_bus.bubble(f"Searching {app_name}")
                IntentController.search_google(app_name)
            return

        # ── Command Normalization ──
        result = CommandNormalizer.normalize(effective_input)

        if result is None:
            # Check if user is calling her name
            assistant_name = self.config.get("assistant_name", "silica").lower()
            if normalized == assistant_name or normalized.startswith(f"{assistant_name} "):
                self._handle_name_call(normalized, assistant_name)
                return

            # Try to open as app name
            if self.app_launcher and self.app_launcher.open(effective_input):
                return

            self.event_bus.bubble(
                f'Maaf, saya tidak mengerti "{effective_input}". '
                f'Coba buka Panduan untuk lihat command yang tersedia.'
            )
            return

        # ── Delegate to Action Pipeline ──
        action = ActionMapper.map(result)
        self.action_executor.execute(action)

    def _handle_name_call(self, normalized: str, assistant_name: str):
        """Handle when the user just calls the assistant's name."""
        # Check if LLM is ready
        if self.llm_client:
            active_provider = getattr(self.llm_client, 'active_provider', '')
            if active_provider == "Memeriksa...":
                msg = ("Bentar, aku siap-siap dulu." if "dingin" in str(self.config.get("personality_prompt", "")).lower()
                       else "Sebentar ya, aku siap-siap terlebih dahulu.")
                self.event_bus.bubble(msg)
                return

        query = "" if normalized == assistant_name else normalized.removeprefix(f"{assistant_name} ").strip()
        if not query:
            custom_greeting = self.config.get("custom_greeting", "").strip()
            if custom_greeting:
                self.event_bus.bubble(custom_greeting)
                return

            personality = self.config.get("personality_prompt", "").lower()
            if any(word in personality for word in ["dingin", "cool", "tsundere", "cuek"]):
                replies = ["Hmph, berisik.", "Ada apa?", "Cepat katakan.", "Kenapa panggil-panggil?", "Apa?", "Jangan ganggu."]
            elif any(word in personality for word in ["ceria", "semangat", "ramah", "lucu"]):
                replies = ["Iyaaa? Tuan panggil aku?", "Hadir! Ada yang bisa dibantu?", "Halo! Hehe, kangen ya?", "Tuan butuh sesuatu?", "Iya sayang? Eh.. maksudku iya?"]
            elif any(word in personality for word in ["sopan", "formal", "pelayan", "maid"]):
                replies = ["Saya mendengarkan, Tuan.", "Iya, ada yang bisa saya bantu?", "Menunggu perintah Anda.", "Saya di sini, Tuan."]
            else:
                replies = ["Iya? Ada apa?"]
            import random
            self.event_bus.bubble(random.choice(replies))
        else:
            if self.llm_client:
                def chat_reply():
                    prompt = f'User bilang: "{query}". Beri respon SANGAT PENDEK MAKSIMAL 1 KALIMAT. {self.config.get("personality_prompt", "")} Langsung respon.'
                    reply = self.llm_client.generate_screen_comment("Chat", prompt)
                    self.event_bus.bubble(reply or "...")
                threading.Thread(target=chat_reply, daemon=True).start()

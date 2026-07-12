"""
ActionMapper - Maps normalized command results to Action objects.
Ported from Kotlin com.silica.assistant.core.action.ActionMapper
"""

import re
from silica_assistant.core.actions.action import (
    Action, OpenSpotify, OpenYoutube, OpenBrowser, OpenSettings, OpenApp,
    StartOverlay, StopOverlay,
    VolumeUp, VolumeDown, MuteVolume, MaxVolume,
    BrightnessUp, BrightnessDown, BrightnessMax, BrightnessMin,
    MediaPlayPause, MediaNext, MediaPrevious,

    Chat, AiTaskTyping, AiTask,
    OpenDebug,
    GameMode, StopGameMode, SetGameModeApp, ClearGameModeApp,
    ScreenInfo, GameComment,
    ClickElement, ClickRegion, ScrollDown, ScrollUp, GoBack,
    SwipeDirection, TypeText, TypeInto, LongPress, WaitForText,
    Unknown,
)
from silica_assistant.core.command_aliases import CommandAliases
from silica_assistant.core.wake_word import WakeWord
from silica_assistant.model.command_result import CommandResult


class ActionMapper:
    """Maps a CommandResult to a specific Action object."""

    @staticmethod
    def _strip_wake_word(input_str: str) -> str:
        """Remove wake word prefix from input string."""
        lower = input_str.lower().strip()
        for alias in WakeWord.ALIASES:
            if lower.startswith(alias):
                return input_str.strip().removeprefix(alias).strip()
        return input_str.strip()

    @classmethod
    def map(cls, result: CommandResult | None) -> Action:
        """Map a CommandResult to an Action."""
        if result is None:
            return Unknown("null")
        return cls._map_command(result.command, cls._strip_wake_word(result.raw_input))

    @classmethod
    def _map_command(cls, command: str, raw_input: str) -> Action:
        """Map a command key + raw input to an Action."""
        # App launchers
        if command == "open_spotify":
            return OpenSpotify()
        elif command == "open_youtube":
            return OpenYoutube()
        elif command == "open_browser":
            return OpenBrowser()
        elif command == "open_settings":
            return OpenSettings()
        elif command == "open_app":
            return OpenApp()

        # Overlay
        elif command == "start_overlay":
            return StartOverlay()
        elif command == "stop_overlay":
            return StopOverlay()

        # Volume
        elif command == "volume_up":
            return VolumeUp()
        elif command == "volume_down":
            return VolumeDown()
        elif command == "mute_volume":
            return MuteVolume()
        elif command == "max_volume":
            return MaxVolume()

        # Brightness
        elif command == "brightness_up":
            return BrightnessUp()
        elif command == "brightness_down":
            return BrightnessDown()
        elif command == "brightness_max":
            return BrightnessMax()
        elif command == "brightness_min":
            return BrightnessMin()

        # Media
        elif command == "media_play_pause":
            return MediaPlayPause()
        elif command == "media_next":
            return MediaNext()
        elif command == "media_previous":
            return MediaPrevious()

        # AI
        elif command == "chat":
            return Chat()
        elif command == "ai_task":
            context = cls._extract_context(raw_input, "ai_task")
            return AiTask(context, raw_input)
        elif command == "ai_task_typing":
            return AiTaskTyping()

        # Debug
        elif command == "open_debug":
            return OpenDebug()

        # Game mode
        elif command == "game_mode":
            return GameMode()
        elif command == "stop_game_mode":
            return StopGameMode()
        elif command == "set_game_mode_app":
            return SetGameModeApp()
        elif command == "clear_game_mode_app":
            return ClearGameModeApp()

        # Screen
        elif command == "screen_info":
            return ScreenInfo()
        elif command == "game_comment":
            context = cls._extract_context(raw_input, "game_comment")
            return GameComment(context, raw_input)

        # Accessibility
        elif command == "click_element":
            keyword = raw_input
            for prefix in ["klik ", "tekan ", "tap "]:
                if keyword.lower().startswith(prefix):
                    keyword = keyword[len(prefix):]
                    break
            return ClickElement(keyword.strip(), raw_input)
        elif command == "click_region":
            region = raw_input
            for prefix in ["klik ", "tap "]:
                if region.lower().startswith(prefix):
                    region = region[len(prefix):]
                    break
            return ClickRegion(region.strip())
        elif command == "scroll_down":
            return ScrollDown()
        elif command == "scroll_up":
            return ScrollUp()
        elif command == "swipe_direction":
            direction = raw_input
            for prefix in ["geser ", "swipe ", "slide "]:
                if direction.lower().startswith(prefix):
                    direction = direction[len(prefix):]
                    break
            return SwipeDirection(direction.strip())
        elif command == "go_back":
            return GoBack()
        elif command == "type_text":
            text = raw_input
            for prefix in ["ketik ", "tulis ", "type "]:
                if text.lower().startswith(prefix):
                    text = text[len(prefix):]
                    break
            return TypeText(text.strip())
        elif command == "type_into":
            parts = raw_input
            for prefix in ["isi ", "ketik di "]:
                if parts.lower().startswith(prefix):
                    parts = parts[len(prefix):]
                    break
            dengan_idx = parts.find(" dengan ")
            colon_idx = parts.find(": ")
            separator = dengan_idx if dengan_idx >= 0 else colon_idx
            if separator >= 0:
                field = parts[:separator].strip()
                text = parts[separator + 1:]
                text = text.removeprefix("dengan ").removeprefix(": ").strip()
                return TypeInto(text, field)
            return TypeText(parts.strip())
        elif command == "long_press":
            return LongPress(0, 0, 600)
        elif command == "wait_for_text":
            text = raw_input
            for prefix in ["tunggu ", "tunggu teks ", "cari teks ", "wait for "]:
                if text.lower().startswith(prefix):
                    text = text[len(prefix):]
                    break
            return WaitForText(text.strip())

        else:
            return Unknown(raw_input)

    @classmethod
    def _extract_context(cls, input_str: str, command_key: str) -> str:
        """Extract the context/query portion after the alias prefix."""
        lower = input_str.lower().strip()
        aliases = CommandAliases.aliases.get(command_key, [])
        # Sort by length descending to match longest prefix first
        for alias in sorted(aliases, key=len, reverse=True):
            if lower.startswith(alias):
                return lower.removeprefix(alias).strip()
        return ""

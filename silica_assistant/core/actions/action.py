"""
Action - Sealed class representing all executable actions.
Ported from Kotlin com.silica.assistant.core.action.Action

Uses Python dataclasses with a Union type alias for exhaustiveness checking.
"""

from dataclasses import dataclass
from typing import Union


# ── App Launchers ──
@dataclass
class OpenSpotify:
    pass

@dataclass
class OpenYoutube:
    pass

@dataclass
class OpenBrowser:
    pass

@dataclass
class OpenSettings:
    pass

@dataclass
class OpenApp:
    pass


# ── Overlay ──
@dataclass
class StartOverlay:
    pass

@dataclass
class StopOverlay:
    pass


# ── Volume ──
@dataclass
class VolumeUp:
    pass

@dataclass
class VolumeDown:
    pass

@dataclass
class MuteVolume:
    pass

@dataclass
class MaxVolume:
    pass


# ── Brightness ──
@dataclass
class BrightnessUp:
    pass

@dataclass
class BrightnessDown:
    pass

@dataclass
class BrightnessMax:
    pass

@dataclass
class BrightnessMin:
    pass


# ── Media ──
@dataclass
class MediaPlayPause:
    pass

@dataclass
class MediaNext:
    pass

@dataclass
class MediaPrevious:
    pass


# ── AI ──
@dataclass
class Chat:
    pass

@dataclass
class AiTaskTyping:
    pass

@dataclass
class AiTask:
    context: str
    raw_input: str


# ── Debug ──
@dataclass
class OpenDebug:
    pass


# ── Game Mode ──
@dataclass
class GameMode:
    pass

@dataclass
class StopGameMode:
    pass

@dataclass
class SetGameModeApp:
    pass

@dataclass
class ClearGameModeApp:
    pass


# ── Screen ──
@dataclass
class ScreenInfo:
    pass

@dataclass
class GameComment:
    context: str
    raw_input: str


# ── Accessibility - Gesture ──
@dataclass
class ClickCoordinate:
    x: int
    y: int

@dataclass
class ClickRegion:
    region: str

@dataclass
class SwipeGesture:
    from_x: float
    from_y: float
    to_x: float
    to_y: float
    duration_ms: int = 400

@dataclass
class SwipeDirection:
    direction: str

@dataclass
class LongPress:
    x: int
    y: int
    duration_ms: int = 600


# ── Accessibility - Type ──
@dataclass
class TypeText:
    text: str

@dataclass
class TypeInto:
    text: str
    field_hint: str


# ── Accessibility - Wait ──
@dataclass
class WaitForText:
    text: str
    timeout_ms: int = 5000


# ── Macro ──
@dataclass
class Macro:
    steps: list  # list[Action]
    description: str = ""


# ── Existing ──
@dataclass
class ClickElement:
    keyword: str
    raw_input: str

@dataclass
class ScrollDown:
    pass

@dataclass
class ScrollUp:
    pass

@dataclass
class GoBack:
    pass


# ── Unknown ──
@dataclass
class Unknown:
    raw: str


# Union type for all actions (for type checking)
Action = Union[
    OpenSpotify, OpenYoutube, OpenBrowser, OpenSettings, OpenApp,
    StartOverlay, StopOverlay,
    VolumeUp, VolumeDown, MuteVolume, MaxVolume,
    BrightnessUp, BrightnessDown, BrightnessMax, BrightnessMin,
    MediaPlayPause, MediaNext, MediaPrevious,

    Chat, AiTaskTyping, AiTask,
    OpenDebug,
    GameMode, StopGameMode, SetGameModeApp, ClearGameModeApp,
    ScreenInfo, GameComment,
    ClickCoordinate, ClickRegion, SwipeGesture, SwipeDirection, LongPress,
    TypeText, TypeInto,
    WaitForText,
    Macro,
    ClickElement, ScrollDown, ScrollUp, GoBack,
    Unknown,
]

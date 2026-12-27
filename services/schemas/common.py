"""Tipos básicos que comparten los demás modelos: emociones, gestos, lugares y límites."""
from typing import Literal

MAX_MESSAGE_CHARS = 4000
Emotion = Literal[
    "neutral",
    "happy",
    "sad",
    "angry",
    "surprised",
    "curious",
    "afraid",
    "worried",
    "stressed",
    "frustrated",
]
MessageRole = Literal["system", "user", "assistant"]
Gesture = Literal["middle_finger", "thumbs_up"]
MemoryKind = Literal["fact", "preference", "person", "event", "plan", "moment"]
PhotoStatus = Literal["granted", "camera_off", "daily_limit", "cooldown", "failed"]
# Una foto de 640x480 en JPEG ocupa bastante menos; esto solo frena envíos anómalos.
MAX_PHOTO_DATA_URL_CHARS = 2_000_000
# Lo que la extensión cuenta de una página: el texto visible y sus elementos, ya recortados.
MAX_BROWSER_TEXT_CHARS = 40_000
UsagePurpose = Literal[
    "conversation", "memory", "search", "report", "voice", "browser", "writing", "glance"
]
MovePlace = Literal[
    "away",
    "left",
    "right",
    "up",
    "down",
    "top_left",
    "top_right",
    "bottom_left",
    "bottom_right",
    "center",
    "stay",
    "roam",
    "hide",
    "spin",
    "show_back",
    "dance",
]
TypingStatus = Literal["written", "stopped", "app_changed", "secure_field"]
WriteStatus = (
    TypingStatus
    | Literal["blocked_app", "needs_accessibility", "needs_screen", "no_window", "no_field", "failed"]
)
GlanceKind = Literal["conversation", "voice", "sound", "routine"]
BrowserActionName = Literal[
    "list_tabs",
    "read_page",
    "screenshot",
    "navigate",
    "open_tab",
    "switch_tab",
    "go_back",
    "click",
    "type_text",
    "scroll",
    "leave_note",
    "group_tabs",
]
BrowseStatus = Literal["done", "incomplete", "failed"]

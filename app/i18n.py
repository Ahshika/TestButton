"""The program's two languages. Arabic is the default; English is chosen in the window or with --lang en."""
from __future__ import annotations

LANGUAGES = ("ar", "en")
_current = ["ar"]


def use(language: str) -> None:
    _current[0] = language if language in LANGUAGES else LANGUAGES[0]


def language() -> str:
    return _current[0]


class L(str):
    """A fixed text: it is the Arabic string, and carries the English one for when it is shown."""

    en: str

    def __new__(cls, arabic: str, english: str) -> L:
        made = super().__new__(cls, arabic)
        made.en = english
        return made


def say(text: str | None) -> str:
    """The text in the current language. Text with no second language is returned as it is."""
    if text is None:
        return ""
    return text.en if isinstance(text, L) and language() == "en" else str(text)


def tr(arabic: str, english: str) -> str:
    """For a text made while the test runs."""
    return english if language() == "en" else arabic

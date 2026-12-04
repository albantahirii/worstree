"""Input validation and normalisation for every external boundary (SYS-7)."""
from __future__ import annotations

import re
import unicodedata
from typing import Optional, Union

MAX_WORD_LENGTH = 64
MAX_TEXT_LENGTH = 256

# [^\W\d_] = any Unicode letter. Words may join letter runs with a single - or '.
_WORD = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*")
_PREFIX = re.compile(r"(?:[^\W\d_]|['-])*")
_PATTERN = re.compile(r"(?:[^\W\d_]|['?*-])+")
_TEXT = re.compile(r"[^\W\d_]+")


class ValidationError(ValueError):
    """Raised when external input violates the input contract."""


def normalize(raw: str) -> str:
    """NFC composition, trimming and lower-casing.

    NFC makes 'ë' typed as e + combining diaeresis equal to the single code
    point U+00EB, so both reach the same Trie path.
    """
    if not isinstance(raw, str):
        raise ValidationError("expected text")
    return unicodedata.normalize("NFC", raw).strip().lower()


def validate_word(raw: str) -> str:
    return _checked(raw, _WORD, MAX_WORD_LENGTH, "word", "letters, optionally joined by - or '")


def validate_prefix(raw: str) -> str:
    """Prefixes may be empty (the whole dictionary) or end in - or '."""
    return _checked(raw, _PREFIX, MAX_WORD_LENGTH, "prefix", "letters, - or '", allow_empty=True)


def validate_pattern(raw: str) -> str:
    return _checked(raw, _PATTERN, MAX_WORD_LENGTH, "pattern", "letters and the wildcards ? and *")


def validate_text(raw: str) -> str:
    return _checked(raw, _TEXT, MAX_TEXT_LENGTH, "text", "letters only, no spaces")


def validate_int(raw: Union[str, int, None], name: str, minimum: int, maximum: int,
                 default: Optional[int] = None) -> Optional[int]:
    """Parse an integer parameter within [minimum, maximum]; `None`/empty yields `default`."""
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} must be an integer") from None
    if not minimum <= value <= maximum:
        raise ValidationError(f"{name} must be between {minimum} and {maximum}")
    return value


def _checked(raw: str, pattern: "re.Pattern[str]", max_length: int, name: str,
             allowed: str, allow_empty: bool = False) -> str:
    value = normalize(raw)
    if not value and not allow_empty:
        raise ValidationError(f"{name} must not be empty")
    if len(value) > max_length:
        raise ValidationError(f"{name} must be at most {max_length} characters")
    if not pattern.fullmatch(value):
        raise ValidationError(f"{name} may contain only {allowed}")
    return value

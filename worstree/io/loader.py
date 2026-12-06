"""S05 — dictionary file loading with validation and a load report."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from ..core import Trie
from ..validation import ValidationError, validate_word

MAX_REPORTED_ERRORS = 5


class DictionaryError(Exception):
    """The dictionary file cannot be read."""


@dataclass
class LoadReport:
    name: str
    lines: int = 0          # non-blank, non-comment lines
    accepted: int = 0
    duplicates: int = 0
    invalid: int = 0
    elapsed_ms: float = 0.0
    errors: List[Tuple[int, str]] = field(default_factory=list)  # first few (line number, reason)


def load_dictionary(path: Path, trie: Trie) -> LoadReport:
    """Read and validate `path`, then insert its words into `trie`.

    O(N log N) comparisons for the sort and O(N·L) for the walks, plus one O(S_a) build
    per I3 list.

    Line format: `word` or `word<TAB>frequency` (S05-R1). Invalid lines and
    duplicates are counted, never silently accepted (S05-R2). Entries are inserted
    in sorted order, so I3 lists only grow at their end and children arrive in order (no I1 re-sort).
    """
    report = LoadReport(name=path.name)
    started = time.perf_counter()
    entries: List[Tuple[str, int]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_number, raw in enumerate(handle, start=1):
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                report.lines += 1
                try:
                    entries.append(_parse_line(line))
                except ValidationError as exc:
                    report.invalid += 1
                    if len(report.errors) < MAX_REPORTED_ERRORS:
                        report.errors.append((line_number, str(exc)))
    except (OSError, UnicodeDecodeError) as exc:
        raise DictionaryError(f"cannot read {path.name}: {exc}") from exc
    # Stable sort by word: among duplicates the first line still wins.
    entries.sort(key=lambda entry: entry[0])
    for word, frequency in entries:
        if trie.insert(word, frequency):
            report.accepted += 1
        else:
            report.duplicates += 1
    report.elapsed_ms = (time.perf_counter() - started) * 1000
    return report


def _parse_line(line: str) -> Tuple[str, int]:
    word_part, has_frequency, frequency_part = line.partition("\t")
    word = validate_word(word_part)
    if not has_frequency:
        return word, 0
    if not frequency_part.strip().isdigit():
        raise ValidationError("frequency must be a non-negative integer")
    return word, int(frequency_part)

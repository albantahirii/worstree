"""Runtime settings, overridable through environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_RESULTS_DIR = PROJECT_ROOT / "benchmarks" / "results"


@dataclass(frozen=True)
class Settings:
    dictionaries_dir: Path = PROJECT_ROOT / "data" / "dictionaries"
    dictionary: str = "english_50k.txt"  # english_web2.txt (234k words) is the scalability dataset
    database_path: Path = PROJECT_ROOT / "var" / "worstree.sqlite3"

    @classmethod
    def from_env(cls) -> "Settings":
        defaults = cls()
        return cls(
            dictionaries_dir=Path(os.environ.get("WORSTREE_DICTIONARIES", defaults.dictionaries_dir)),
            dictionary=os.environ.get("WORSTREE_DICTIONARY", defaults.dictionary),
            database_path=Path(os.environ.get("WORSTREE_DB", defaults.database_path)),
        )

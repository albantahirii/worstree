from pathlib import Path

import pytest

from worstree.config import Settings
from worstree.engine import WorstreeEngine

WORDS = ["car", "card", "care", "cart", "cat", "dog", "shkollë", "shkencë"]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    (tmp_path / "mini.txt").write_text("\n".join(WORDS) + "\n", encoding="utf-8")
    return Settings(dictionaries_dir=tmp_path, dictionary="mini.txt", database_path=tmp_path / "db.sqlite3")


@pytest.fixture
def engine(settings):
    e = WorstreeEngine(settings)
    yield e
    e.close()

"""Autocomplete CLI (S06 entry point) — thin layer over the engine."""
import io

from worstree.cli.main import Repl, main
from worstree.engine import WorstreeEngine


def test_repl_lists_all_completions_and_runs_commands(engine):
    out = io.StringIO()
    repl = Repl(engine, out)
    for line in ["car", ":insert cargo", ":search cargo", ":limit 2", "car", ":insert bad1", ":nope"]:
        assert repl.handle(line)
    assert not repl.handle(":quit")
    text = out.getvalue()
    assert "car   card  care  cart" in text and "-- 4 completions" in text
    assert "cargo: inserted, 2 new node(s)" in text and "cargo: found" in text
    assert "-- 2 of 5 completions" in text
    assert "error: word may contain only" in text and "unknown command :nope" in text


def test_one_shot_complete_command(settings, monkeypatch, capsys):
    monkeypatch.setenv("WORSTREE_DICTIONARIES", str(settings.dictionaries_dir))
    monkeypatch.setenv("WORSTREE_DB", str(settings.database_path))
    WorstreeEngine.reset_instance()
    try:
        assert main(["--dictionary", "mini.txt", "complete", "shk"]) == 0
    finally:
        WorstreeEngine.reset_instance()
    assert "shkencë  shkollë" in capsys.readouterr().out


def test_one_shot_input_errors_exit_2_without_traceback(settings, monkeypatch, capsys):
    monkeypatch.setenv("WORSTREE_DICTIONARIES", str(settings.dictionaries_dir))
    monkeypatch.setenv("WORSTREE_DB", str(settings.database_path))
    WorstreeEngine.reset_instance()
    try:
        assert main(["--dictionary", "mini.txt", "complete", "123"]) == 2
        assert "error: prefix may contain only" in capsys.readouterr().err
        for limit in ("0", "-1", "100001"):  # same bounds as the interactive `:limit`
            assert main(["--dictionary", "mini.txt", "complete", "car", "--limit", limit]) == 2
            assert "error: limit must be between 1 and 100000" in capsys.readouterr().err
        assert main(["--dictionary", "mini.txt", "complete", "car", "--limit", "2"]) == 0
        assert "-- 2 of 4 completions" in capsys.readouterr().out
    finally:
        WorstreeEngine.reset_instance()

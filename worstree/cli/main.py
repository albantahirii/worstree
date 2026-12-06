"""Autocomplete CLI: interactive REPL plus one-shot commands."""
from __future__ import annotations

import argparse
import dataclasses
import json
import shlex
import sys
import time
from typing import Any, Callable, Dict, List, Optional, TextIO

from ..config import Settings
from ..engine import WorstreeEngine
from ..io.loader import DictionaryError
from ..validation import ValidationError, validate_int

MAX_LIMIT = 100_000  # shared by `:limit N` and `complete --limit N`

HELP = """\
Type a prefix to list ALL its completions (S06). Commands:
  :top PREFIX [K]      ranked by learned frequency (S07)    :select WORD    count a choice
  :search WORD (S02)   :insert WORD (S01)   :delete WORD (S04)   :count PREFIX (S03/S08)
  :fuzzy WORD [D] (S09)   :pattern P (S10)   :longest TEXT (S11)   :segment TEXT (S12)
  :extend PREFIX (S13)    :dfs/:bfs PREFIX (S14)   :stats (S15)   :load NAME (S05)
  :limit N|all         cap printed completions      :history   :help   :quit
Press Tab to complete from the Trie."""


class Repl:
    """Line-oriented autocomplete shell. Every command delegates to the engine."""

    def __init__(self, engine: WorstreeEngine, out: Optional[TextIO] = None) -> None:
        self.engine = engine
        self.out = out or sys.stdout  # resolved at call time so redirection works
        self.limit: Optional[int] = None
        self.commands: Dict[str, Callable[[List[str]], None]] = {
            "top": self._top, "select": self._select, "search": self._search, "insert": self._insert,
            "delete": self._delete, "count": self._count, "fuzzy": self._fuzzy, "pattern": self._pattern,
            "longest": self._longest, "segment": self._segment, "extend": self._extend,
            "dfs": lambda a: self._traverse(a, "dfs"), "bfs": lambda a: self._traverse(a, "bfs"),
            "stats": self._stats, "load": self._load,
            "limit": self._set_limit, "history": self._history, "help": lambda _: self._print(HELP),
        }

    def run(self) -> None:
        _enable_tab_completion(self.engine)
        info = self.engine.info()
        self._print(f"Worstree — {info['dictionary']}: {info['words']:,} words, {info['nodes']:,} nodes. :help for commands.")
        while True:
            try:
                line = input("worstree> ")
            except (EOFError, KeyboardInterrupt):
                self._print("")
                return
            if not self.handle(line):
                return

    def handle(self, line: str) -> bool:
        """Execute one input line; returns False when the user quits."""
        line = line.strip()
        if line in (":q", ":quit", ":exit"):
            return False
        try:
            if line.startswith(":"):
                name, *args = shlex.split(line[1:])
                command = self.commands.get(name)
                if command is None:
                    self._print(f"unknown command :{name} — try :help")
                else:
                    command(args)
            elif line:
                self.complete(line)
        except (ValidationError, LookupError, DictionaryError, ValueError) as exc:
            self._print(f"error: {exc}")
        return True

    # --- S06: the core use case ------------------------------------------------------

    def complete(self, prefix: str) -> None:
        result = self.engine.complete(prefix, self.limit)
        started = time.perf_counter()
        self._print(format_columns(result["results"]) or "(no completions)")
        output_ms = (time.perf_counter() - started) * 1000
        shown = f"{result['returned']:,} of {result['total']:,}" if self.limit else f"{result['total']:,}"
        self._print(f"-- {shown} completions | algorithm {result['elapsed_us']:.1f} µs | "
                    f"terminal output {output_ms:.2f} ms")

    # --- other scenarios -------------------------------------------------------------

    def _top(self, args: List[str]) -> None:
        prefix = _arg(args, 0)
        k = validate_int(_arg(args, 1, "10"), "k", 1, 1000)
        result = self.engine.top_k(prefix, k)
        rows = [f"{r['frequency']:>6}  {r['word']}" for r in result["results"]]
        self._print("\n".join(rows) or "(no completions)")
        self._print(f"-- top {k} | {result['elapsed_us']:.1f} µs (whole subtree visited)")

    def _select(self, args: List[str]) -> None:
        result = self.engine.select(_arg(args, 0))
        self._print(f"{result['word']} → frequency {result['frequency']}")

    def _search(self, args: List[str]) -> None:
        result = self.engine.search(_arg(args, 0))
        self._print(f"{result['word']}: {'found' if result['found'] else 'not found'} "
                    f"| path {_trace(result['trace'])} | {result['elapsed_us']:.1f} µs")

    def _insert(self, args: List[str]) -> None:
        r = self.engine.insert(_arg(args, 0))
        state = f"inserted, {r['nodes_created']} new node(s)" if r["inserted"] else "already present"
        self._print(f"{r['word']}: {state} | {_trace(r['trace'])}")

    def _delete(self, args: List[str]) -> None:
        r = self.engine.delete(_arg(args, 0))
        state = f"deleted, {r['nodes_pruned']} node(s) pruned" if r["deleted"] else "not present"
        self._print(f"{r['word']}: {state} | {_trace(r['trace'])}")

    def _count(self, args: List[str]) -> None:
        r = self.engine.starts_with(_arg(args, 0, ""))
        self._print(f"'{r['prefix']}': starts_with={r['found']}, {r['count']:,} words | {r['elapsed_us']:.1f} µs")

    def _fuzzy(self, args: List[str]) -> None:
        d = validate_int(_arg(args, 1, "1"), "distance", 0, 3)
        r = self.engine.fuzzy(_arg(args, 0), d)
        self._print(", ".join(f"{m['word']}({m['distance']})" for m in r["results"]) or "(no suggestions)")
        self._print(f"-- visited {r['visited_nodes']:,} of {r['total_nodes']:,} nodes | {r['elapsed_us']:.1f} µs")

    def _pattern(self, args: List[str]) -> None:
        r = self.engine.pattern(_arg(args, 0), self.limit)
        self._print(format_columns(r["results"]) or "(no matches)")
        self._print(f"-- {r['total']:,} matches | {r['elapsed_us']:.1f} µs")

    def _longest(self, args: List[str]) -> None:
        r = self.engine.longest_prefix(_arg(args, 0))
        self._print(f"longest stored prefix: {r['match']}")

    def _segment(self, args: List[str]) -> None:
        r = self.engine.segment(_arg(args, 0))
        self._print(" | ".join(r["words"]) if r["words"] else "(no segmentation)")

    def _extend(self, args: List[str]) -> None:
        r = self.engine.extend(_arg(args, 0))
        self._print(f"Tab extends '{r['prefix']}' → '{r['extension']}'")

    def _traverse(self, args: List[str], order: str) -> None:
        r = self.engine.traverse(_arg(args, 0, ""), order, 40)
        self._print(" → ".join(n["path"] + ("•" if n["is_end"] else "") for n in r["nodes"]))

    def _stats(self, _: List[str]) -> None:
        stats = self.engine.statistics()
        stats["level_widths"] = f"{len(stats['level_widths'])} levels"
        self._print(json.dumps(stats, indent=2))

    def _load(self, args: List[str]) -> None:
        report = self.engine.load(_arg(args, 0))
        self._print(json.dumps(dataclasses.asdict(report), indent=2))

    def _set_limit(self, args: List[str]) -> None:
        value = _arg(args, 0)
        self.limit = None if value == "all" else validate_int(value, "limit", 1, MAX_LIMIT)
        self._print(f"completion limit: {self.limit or 'all'}")

    def _history(self, _: List[str]) -> None:
        for row in self.engine.history(15):
            self._print(f"{row['created_at']}  {row['operation']:<14} {row['query']!r:<20} "
                        f"{row['result_count']:>6}  {row['elapsed_us']:.1f} µs")

    def _print(self, text: str) -> None:
        print(text, file=self.out)


def _arg(args: List[str], index: int, default: Optional[str] = None) -> str:
    if index < len(args):
        return args[index]
    if default is None:
        raise ValueError("missing argument — see :help")
    return default


def _trace(trace: List[Any]) -> str:
    return " ".join(f"{event}:{path}" for event, path in trace)


def format_columns(words: List[str], width: int = 100) -> str:
    if not words:
        return ""
    cell = max(map(len, words)) + 2
    per_row = max(1, width // cell)
    return "\n".join("".join(w.ljust(cell) for w in words[i:i + per_row]).rstrip()
                     for i in range(0, len(words), per_row))


def _enable_tab_completion(engine: WorstreeEngine) -> None:
    try:
        import readline
    except ImportError:  # e.g. Windows without pyreadline
        return
    candidates: List[str] = []

    def completer(text: str, state: int) -> Optional[str]:
        nonlocal candidates
        if state == 0:
            try:
                candidates = engine.complete(text, 200)["results"] if text else []
            except ValidationError:
                candidates = []
        return candidates[state] if state < len(candidates) else None

    readline.set_completer(completer)
    readline.set_completer_delims(" \t\n")
    # macOS ships libedit, which uses a different binding syntax than GNU readline.
    binding = "bind ^I rl_complete" if "libedit" in (readline.__doc__ or "") else "tab: complete"
    readline.parse_and_bind(binding)


# --- argparse entry point -------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="worstree", description="Trie autocomplete engine.")
    parser.add_argument("--dictionary", help="dictionary file name in data/dictionaries")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("repl", help="interactive autocomplete (default)")
    complete = sub.add_parser("complete", help="print all completions for a prefix")
    complete.add_argument("prefix")
    complete.add_argument("--limit", type=int)
    sub.add_parser("stats", help="structure statistics (S15)")
    bench = sub.add_parser("bench", help="run the benchmark suite (S16)")
    bench.add_argument("--quick", action="store_true", help="smaller sample for a fast run")
    bench.add_argument("--cache-only", action="store_true",
                       help="run only the K1 cache trade-off and add it to the saved report")
    serve = sub.add_parser("serve", help="start the HTTP API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings.from_env()
    if args.dictionary:
        settings = dataclasses.replace(settings, dictionary=args.dictionary)
    # One boundary for user-input errors: a message on stderr and exit code 2, never a traceback.
    try:
        # Same bounds as `:limit`, checked before the dictionary is loaded.
        limit = validate_int(args.limit, "limit", 1, MAX_LIMIT) if args.command == "complete" else None
        engine = WorstreeEngine.instance(settings)
        if args.command in (None, "repl"):
            Repl(engine).run()
        elif args.command == "complete":
            repl = Repl(engine)
            repl.limit = limit
            repl.complete(args.prefix)
        elif args.command == "stats":
            Repl(engine).handle(":stats")
        elif args.command == "bench":
            from ..benchmark.runner import run_cache_tradeoff, run_suite
            if args.cache_only:
                run_cache_tradeoff(engine, quick=args.quick)
            else:
                run_suite(engine, quick=args.quick)
        elif args.command == "serve":
            from ..api.server import serve
            serve(engine, args.host, args.port)
    except (ValidationError, DictionaryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0

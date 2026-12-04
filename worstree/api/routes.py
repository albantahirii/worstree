"""Endpoint table: maps HTTP routes to engine calls. No algorithmic logic lives here."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Pattern, Tuple

from ..config import BENCHMARK_RESULTS_DIR
from ..engine import WorstreeEngine
from ..scenarios import SCENARIOS
from ..validation import ValidationError, validate_int


@dataclass
class Request:
    query: Dict[str, str]
    body: Dict[str, Any] = field(default_factory=dict)
    params: Dict[str, str] = field(default_factory=dict)

    def arg(self, name: str, default: Optional[str] = None) -> str:
        value = self.params.get(name, self.query.get(name, self.body.get(name, default)))
        if value is None:
            raise ValidationError(f"missing parameter: {name}")
        return str(value)

    def int_arg(self, name: str, minimum: int, maximum: int, default: Optional[int] = None) -> Optional[int]:
        return validate_int(self.query.get(name, self.body.get(name)), name, minimum, maximum, default)


Response = Tuple[int, Any]
Handler = Callable[[Request], Response]
Route = Tuple[str, Pattern[str], Handler]


def build_routes(engine: WorstreeEngine) -> List[Route]:
    def ok(payload: Any) -> Response:
        return 200, payload

    def insert(r: Request) -> Response:
        result = engine.insert(r.arg("word"))
        return (201 if result["inserted"] else 200), result

    table: List[Tuple[str, str, Handler]] = [
        ("GET", "/api/health", lambda r: ok({"status": "ok"})),
        ("GET", "/api/info", lambda r: ok(engine.info())),
        ("GET", "/api/scenarios", lambda r: ok([s._asdict() for s in SCENARIOS])),
        ("POST", "/api/dictionary", lambda r: ok(asdict(engine.load(r.arg("name"))))),
        ("GET", "/api/search", lambda r: ok(engine.search(r.arg("word")))),
        ("GET", "/api/starts-with", lambda r: ok(engine.starts_with(r.arg("prefix", "")))),
        ("POST", "/api/words", insert),
        ("DELETE", "/api/words/{word}", lambda r: ok(engine.delete(r.arg("word")))),
        ("POST", "/api/words/{word}/select", lambda r: ok(engine.select(r.arg("word")))),
        ("GET", "/api/complete", lambda r: ok(engine.complete(r.arg("prefix", ""), r.int_arg("limit", 1, 1_000_000)))),
        ("GET", "/api/top", lambda r: ok(engine.top_k(r.arg("prefix", ""), r.int_arg("k", 1, 100, 10)))),
        ("GET", "/api/fuzzy", lambda r: ok(engine.fuzzy(r.arg("word"), r.int_arg("distance", 0, 3, 1)))),
        ("GET", "/api/pattern", lambda r: ok(engine.pattern(r.arg("pattern"), r.int_arg("limit", 1, 5_000, 200)))),
        ("GET", "/api/longest-prefix", lambda r: ok(engine.longest_prefix(r.arg("text")))),
        ("GET", "/api/segment", lambda r: ok(engine.segment(r.arg("text")))),
        ("GET", "/api/extend", lambda r: ok(engine.extend(r.arg("prefix", "")))),
        ("GET", "/api/traverse", lambda r: ok(engine.traverse(
            r.arg("prefix", ""), r.arg("order", "dfs"), r.int_arg("max_nodes", 1, 300, 60),
            r.int_arg("depth", 1, 8)))),
        ("GET", "/api/tree", lambda r: ok(engine.tree(
            r.arg("prefix", ""), r.int_arg("depth", 1, 8, 3), r.int_arg("max_nodes", 1, 300, 60)))),
        ("GET", "/api/stats", lambda r: ok(engine.statistics())),
        ("GET", "/api/history", lambda r: ok(engine.history(r.int_arg("limit", 1, 100, 20)))),
        ("GET", "/api/benchmark", lambda r: ok(_saved_benchmark())),
    ]
    return [(method, _compile(path), handler) for method, path, handler in table]


def _compile(path: str) -> Pattern[str]:
    """'/api/words/{word}' → regex with a named group per placeholder."""
    return re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path) + "$")


def _saved_benchmark() -> Dict[str, Any]:
    """Serve the last measured report (produced by `worstree bench`); never synthesised."""
    path = BENCHMARK_RESULTS_DIR / "benchmark.json"
    if not path.exists():
        raise LookupError("no benchmark report yet — run `python -m worstree bench`")
    report = json.loads(path.read_text(encoding="utf-8"))
    report["autocomplete"].pop("rows", None)  # per-query rows are large; summaries suffice for the UI
    return report

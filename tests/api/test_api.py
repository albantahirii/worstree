"""HTTP API (SYS-5): real server on a free port, real HTTP requests."""
import json
import urllib.error
import urllib.parse
import urllib.request

import pytest

from worstree.api.server import start_background


@pytest.fixture
def call(engine):
    server = start_background(engine, "127.0.0.1", 0)
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def request(method, path, body=None):
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
        req = urllib.request.Request(base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read())

    yield request
    server.shutdown()
    server.server_close()


def test_autocomplete_and_scenario_endpoints(call):
    status, body = call("GET", "/api/complete?prefix=car")
    assert status == 200 and body["results"] == ["car", "card", "care", "cart"] and body["total"] == 4
    assert call("GET", "/api/complete?prefix=car&limit=1")[1]["results"] == ["car"]
    assert call("GET", "/api/fuzzy?word=cqr&distance=1")[1]["results"][0] == {"word": "car", "distance": 1}
    assert call("GET", "/api/segment?text=cardog")[1]["words"] == ["car", "dog"]
    assert len(call("GET", "/api/scenarios")[1]) == 16


def test_mutations_use_http_semantics(call):
    assert call("POST", "/api/words", {"word": "Cargo"})[0] == 201
    assert call("POST", "/api/words", {"word": "cargo"})[0] == 200  # duplicate: nothing created
    word = urllib.parse.quote("shkollë")
    status, body = call("DELETE", f"/api/words/{word}")
    assert status == 200 and body["deleted"] and body["nodes_pruned"] == 4  # o-l-l-ë; "shk" is shared with shkencë
    assert call("POST", "/api/words/cart/select")[1]["frequency"] == 1
    assert call("GET", "/api/top?prefix=car&k=1")[1]["results"] == [{"word": "cart", "frequency": 1}]


def test_errors_map_to_status_codes(call):
    assert call("GET", "/api/search?word=bad1")[0] == 400
    assert call("GET", "/api/search")[1]["error"] == "missing parameter: word"
    assert call("GET", "/api/top?prefix=c&k=999")[0] == 400
    assert call("POST", "/api/words", b"{not json")[0] == 400
    assert call("POST", "/api/words/unknown/select")[0] == 404
    assert call("GET", "/api/nope")[0] == 404
    assert call("DELETE", "/api/complete")[0] == 405

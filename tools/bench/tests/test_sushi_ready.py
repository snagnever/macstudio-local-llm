"""The settings check of sushi_ready.py. No server."""
import sushi_ready


def test_the_settings_of_the_server():
    assert sushi_ready.problems({"context_length": 262144, "memory_budget_gb": 96.0}, 262144, 96.0) == []
    assert len(sushi_ready.problems({"context_length": 1000000}, 262144, 96.0)) == 2


def test_a_failed_load_ends_the_wait(monkeypatch):
    def failed(_url, _body=None):
        raise sushi_ready.HTTPError("u", 503, "x", {}, __import__("io").BytesIO(b'{"error": "no memory"}'))

    monkeypatch.setattr(sushi_ready, "call", failed)
    assert "the load failed" in sushi_ready.wait("http://x", limit_s=5, pause_s=0)

"""The request of the quality probes: its settings, its record and its failures."""
import argparse
import http.client

import pytest
from chat_server import ChatServer

import chat_client


def options(*argv):
    parser = argparse.ArgumentParser()
    chat_client.add_options(parser, max_tokens=100, timeout=5)
    return parser.parse_args(["--base-url", "http://x/v1", "--model", "m", "--arm", "a", "--output", "o", *argv])


def test_a_setting_that_is_not_given_is_not_sent():
    assert chat_client.settings(options()) == {"model": "m", "max_tokens": 100}


def test_every_given_setting_is_sent_and_zero_is_a_value():
    args = options("--reasoning-effort", "high", "--temperature", "1.0", "--top-p", "0.95", "--top-k", "0", "--min-p", "0")
    assert chat_client.settings(args) == {"model": "m", "max_tokens": 100, "reasoning_effort": "high", "temperature": 1.0,
                                          "top_p": 0.95, "top_k": 0, "min_p": 0.0}


def test_an_answer_has_its_text_times_and_tokens():
    with ChatServer(lambda body: "olá") as server:
        got = chat_client.ask(server.url + "/", "a prompt", {"model": "m"}, 5)
    assert server.bodies == [{"model": "m", "messages": [{"role": "user", "content": "a prompt"}]}]
    assert got["content"] == "olá" and got["reasoning"] == "thinking"
    record = got["record"]
    assert record.pop("wall_end") >= record.pop("wall_start") > 0
    assert record == {"prompt_tokens": 2, "completion_tokens": 40, "cached_tokens": 3, "reasoning_tokens": 25,
                      "reasoning_chars": 8, "finish_reason": "stop", "http_status": 200, "error": None}


def test_a_refused_request_is_a_record_with_the_text_of_the_server():
    with ChatServer(lambda body: 507) as server:
        got = chat_client.ask(server.url, "a prompt", {}, 5)
    assert got["content"] == "" and got["record"]["http_status"] == 507
    assert got["record"]["error"].startswith("HTTP 507: ") and "a prompt" in got["record"]["error"]
    assert got["record"]["prompt_tokens"] is None and got["record"]["wall_end"]


@pytest.mark.parametrize("answer", [{}, {"choices": []}, {"error": "x"}, {"choices": [None]}])
def test_an_answer_without_a_message_is_an_error(answer):
    with ChatServer(lambda body: answer) as server:
        assert chat_client.ask(server.url, "p", {}, 5)["record"]["error"]


@pytest.mark.parametrize("failure", [ConnectionResetError("lost"), http.client.IncompleteRead(b"x"), TimeoutError("late")])
def test_a_lost_connection_is_a_record(monkeypatch, failure):
    def fail(*args, **kwargs):
        raise failure
    monkeypatch.setattr(chat_client, "urlopen", fail)
    record = chat_client.ask("http://x/v1", "p", {}, 5)["record"]
    assert record["error"].startswith(type(failure).__name__) and record["http_status"] is None


def test_a_null_content_is_an_empty_answer():
    with ChatServer(lambda body: {"choices": [{"message": {"content": None}, "finish_reason": "length"}]}) as server:
        got = chat_client.ask(server.url, "p", {}, 5)
    assert got["content"] == "" and got["record"]["error"] is None and got["record"]["reasoning_tokens"] is None

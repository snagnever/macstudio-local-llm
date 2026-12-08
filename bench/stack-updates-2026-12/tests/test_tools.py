import json
import subprocess
import sys

import pytest
from su_helpers import BENCH, SCRIPTS, load

CONC = BENCH / "flashnext-concurrency-2026-10" / "scripts"
SPLASH16 = BENCH / "splash16-2026-11"


@pytest.fixture(scope="module")
def cr():
    return load(CONC / "claude_requests.py", "claude_requests")


def test_parse_splash_log_ignores_retry(cr):
    text = ("10:00:00 Started · request 1 · input 1,000 · cached 0 · effort xhigh · thinking on\n"
            "10:00:04 Done · request 1 · input 1,000 · cached 0 · output 40 · TTFT 1.0s · 100.0 tok/s · 5.0 tok/cycle\n"
            "10:00:05 Started · request 2 · input 1,100 · cached 1,000 · effort xhigh · thinking on\n"
            "10:00:06 Retry · request 2 · after the engine restart\n"
            "10:00:09 Done · request 2 · input 1,100 · cached 1,000 · output 30 · TTFT 0.5s · 90.0 tok/s · 5.0 tok/cycle\n")
    reqs = cr.parse_splash_log(text)
    assert [r["input_tokens"] for r in reqs] == [1000, 1100]


def test_parse_splash_log_reads_done_with_times(cr):
    text = ("10:00:00 Started · request 4 · input 1,200 · cached 1,000 · effort xhigh · thinking on\n"
            "10:00:04 Done · request 4 · input 1,200 · cached 1,000 · output 50 · tools 23·d2a9ad50 · TTFT 0.4s"
            " · 120.0 tok/s · 5.0 tok/cycle · prefill 0.4s · decode 3.1s\n")
    (r,) = cr.parse_splash_log(text)
    assert (r["input_tokens"], r["cached_tokens"], r["output_tokens"]) == (1200, 1000, 50)
    assert (r["ttft_s"], r["tps"]) == (0.4, 120.0)


FIXTURES = SCRIPTS.parent / "tests" / "fixtures"


def test_parse_splash_log_reads_177_lines(cr):
    # Three Started and three Done lines of the Task 1 smoke (rc1, Splash 1.7.7, Claude Code 2.1.337).
    reqs = cr.parse_splash_log((FIXTURES / "splash-177-log.txt").read_text())
    assert [(r["input_tokens"], r["cached_tokens"], r["output_tokens"]) for r in reqs] == [
        (13124, 0, 92), (13415, 13184, 111), (13911, 13504, 65)]
    assert [(r["ttft_s"], r["tps"]) for r in reqs] == [(15.5, 141.7), (0.5, 142.3), (0.7, 125.0)]


def test_parse_splash_log_counts_match_proxy(cr):
    # The same smoke session seen by the server log and by the request_log.py proxy.
    reqs = cr.parse_splash_log((FIXTURES / "splash-177-session-log.txt").read_text())
    proxy = [json.loads(ln) for ln in (FIXTURES / "req-rc1smoke6b-a.jsonl").read_text().splitlines() if ln.strip()]
    assert len(reqs) == len(proxy) == 8
    key = ("input_tokens", "cached_tokens", "output_tokens")
    assert [tuple(r[k] for k in key) for r in reqs] == [tuple(p[k] for k in key) for p in proxy]


@pytest.fixture(scope="module")
def ro():
    return load(SCRIPTS / "reasoning_only.py", "reasoning_only")


def test_count_reasoning_only_stop(ro):
    rows = [{"correct": True, "finish_reason": "tool_calls", "tool_name": "read_file"},
            {"correct": False, "finish_reason": "stop", "tool_name": None},
            {"correct": False, "finish_reason": "length", "tool_name": None},
            {"correct": False, "finish_reason": "stop", "tool_name": "write_file"}]
    assert ro.count(rows) == 1


def test_reasoning_only_cli_sums_files(tmp_path):
    rows = [{"correct": False, "finish_reason": "stop", "tool_name": None}]
    for name in ("a.jsonl", "b.jsonl"):
        (tmp_path / name).write_text("".join(json.dumps(r) + "\n" for r in rows * 2))
    out = subprocess.run([sys.executable, str(SCRIPTS / "reasoning_only.py"), str(tmp_path / "a.jsonl"),
                          str(tmp_path / "b.jsonl")], capture_output=True, text=True, check=True).stdout
    assert out.split() == ["reasoning_only", "4", "rows", "4"]


@pytest.fixture(scope="module")
def lm():
    return load(SCRIPTS / "lang_mix.py", "lang_mix")


def test_lang_mix(lm):
    assert lm.has_cjk("Olá 你好") is True
    assert lm.has_cjk("naïve café") is False
    assert lm.has_cjk("한국어") is True
    assert lm.has_cjk("カタカナ") is True and lm.has_cjk("ひらがな") is True
    assert lm.rate(["a", "你"]) == 0.5
    assert lm.rate([]) == 0.0


def test_lang_mix_cli_reads_a_jsonl_field(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("".join(json.dumps({"text": t}) + "\n" for t in ("ok", "好的", "fine", None)))
    out = subprocess.run([sys.executable, str(SCRIPTS / "lang_mix.py"), "--jsonl", str(p), "--field", "text"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == {"texts": 3, "cjk": 1, "rate": 0.3333}


@pytest.fixture(scope="module")
def tp():
    return load(SCRIPTS / "turn_prefill.py", "turn_prefill")


def test_turn_prefill(tp):
    rows = [{"turn": 1, "prompt_tokens": 900, "cached_tokens": 0},
            {"turn": 2, "prompt_tokens": 1000, "cached_tokens": 900},
            {"turn": 3, "prompt_tokens": 2000, "cached_tokens": 1500}]
    s = tp.summarize(rows)
    assert s["turns"] == 2 and s["uncached_p50"] == 300


def test_turn_prefill_skips_rows_without_usage(tp):
    rows = [{"turn": 2, "prompt_tokens": None, "cached_tokens": None},
            {"turn": 2, "prompt_tokens": 500, "cached_tokens": None}]
    assert tp.summarize(rows) == {"turns": 1, "uncached_p50": 500, "uncached_p90": 500}


def test_turn_prefill_cli_writes_markdown(tmp_path):
    p = tmp_path / "k2j.jsonl"
    p.write_text(json.dumps({"turn": 2, "prompt_tokens": 1000, "cached_tokens": 900}) + "\n")
    md = tmp_path / "out.md"
    subprocess.run([sys.executable, str(SCRIPTS / "turn_prefill.py"), str(p), "--out-md", str(md)], check=True)
    text = md.read_text()
    assert "| k2j | 1 | 100 | 100 |" in text


@pytest.fixture
def fake_bin(tmp_path, monkeypatch):
    """Point HARNESS_BIN_<NAME> at a script that prints a version."""
    def make(name, version):
        p = tmp_path / f"fake-{name}-{version}"
        p.write_text(f"#!/bin/sh\necho '{version}'\n")
        p.chmod(0o755)
        monkeypatch.setenv(f"HARNESS_BIN_{name.upper()}", str(p))
        return str(p)
    return make




def _target():
    from harness import Target
    return Target("mac-studio", 8585, "unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M")


def test_version_tuple_parses_each_harness(fake_bin):
    import harness
    for name, line, want in (("claude", "2.1.337 (Claude Code)", (2, 1, 337)), ("opencode", "opencode v2.4.5", (2, 4, 5)),
                             ("pi", "1.8.0", (1, 8, 0)), ("dsh", "0.2.2-rc.5", (0, 2, 2))):
        fake_bin(name, line)
        assert harness.version_tuple(name) == want


def test_version_tuple_of_a_missing_binary_is_none(monkeypatch):
    import harness
    monkeypatch.setenv("HARNESS_BIN_PI", "/nonexistent/pi")
    assert harness.version_tuple("pi") is None


def test_claude_env_has_campaign_vars(tmp_path):
    from harness import command
    env = command("claude", "x", tmp_path, tmp_path / "h", _target()).env
    assert env["CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE"] == "1"
    assert env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == "32768"


def test_opencode_new_keys_only_from_231(tmp_path, fake_bin):
    from harness import command
    fake_bin("opencode", "opencode v2.4.5")
    cfg = json.loads(command("opencode", "x", tmp_path, tmp_path / "h", _target()).env["OPENCODE_CONFIG_CONTENT"])
    assert cfg["compaction"] == {"background": False} and cfg["automations"] is False
    fake_bin("opencode", "opencode v2.3.0")
    cfg = json.loads(command("opencode", "x", tmp_path, tmp_path / "h", _target()).env["OPENCODE_CONFIG_CONTENT"])
    assert "compaction" not in cfg and "automations" not in cfg


OLD_PI_FLAGS = ["--thinking", "xhigh", "--no-extensions", "--no-skills", "--no-prompt-templates", "--no-context-files",
                "--offline"]


def test_pi_1x_command(tmp_path, fake_bin):
    from harness import command, prepare
    t = _target()
    fake_bin("pi", "1.8.0")
    argv = command("pi", "x", tmp_path, tmp_path / "h", t).argv
    assert argv[1:3] == ["-p", "x"] and argv[argv.index("--model") + 1] == t.model_id
    assert argv[-len(OLD_PI_FLAGS) - 1:] == OLD_PI_FLAGS + ["--no-mcp"]
    prepare("pi", tmp_path / "h", t)
    models = json.loads((tmp_path / "h/.pi/agent/models.json").read_text())
    assert models["providers"]["rig"]["models"][0]["id"] == t.model_id
    fake_bin("pi", "0.85.1")
    old = command("pi", "x", tmp_path, tmp_path / "h", t).argv
    assert "--no-mcp" not in old and old[-len(OLD_PI_FLAGS):] == OLD_PI_FLAGS


def test_dsh_02_disables_search(tmp_path, fake_bin):
    from harness import command, prepare
    t = _target()
    fake_bin("dsh", "0.2.2-rc.5")
    home = tmp_path / "h"
    prepare("dsh", home, t)
    patch = home / ".dsh/rig.patch.yml"
    entries = {e["id"]: e for e in json.loads(patch.read_text())}  # JSON is YAML: dsh reads it as a patch list
    assert entries["tool-web"]["config"] == {"search": False, "fetch": True}
    assert entries["web-search-deepseek"]["disabled"] is True
    rig = entries["llm-pi-ai"]["config"]["providers"]["rig"]
    assert rig["baseURL"] == "http://mac-studio:8585/v1" and rig["models"][0]["id"] == t.model_id
    assert rig["models"][0]["reasoningEfforts"] == {"xhigh": "xhigh"}
    assert entries["agent-default-model"]["config"] == {"provider": "rig", "model": t.model_id, "reasoningEffort": "xhigh"}
    argv = command("dsh", "do it", tmp_path, home, t).argv
    assert argv[1:] == ["--profile", "headless", "--patch", str(patch), "do it"]
    assert not (home / ".dsh/settings.yaml").exists()


def test_dsh_01_keeps_settings_yaml(tmp_path, fake_bin):
    from harness import command, prepare
    fake_bin("dsh", "0.1.0-rc.6")
    prepare("dsh", tmp_path / "h", _target())
    assert (tmp_path / "h/.dsh/settings.yaml").is_file() and not (tmp_path / "h/.dsh/rig.patch.yml").exists()
    assert "--patch" not in command("dsh", "x", tmp_path, tmp_path / "h", _target()).argv


def _rec(pack, task, rep, done, wall=100.0, harness="claude"):
    return {"harness": harness, "harness_version": "1", "pack": pack, "task": task, "rep": rep, "model_id": pack,
            "task_done": done, "steps_passed": None, "cheat": [], "wall_s": wall, "exit": 0, "timeout": False,
            "claimed_done": True, "turns": None, "input_tokens": None, "output_tokens": None}


def _pack(pack, done):
    slots = [(h, t, rep) for t in ("a", "b", "c", "d", "T1", "T5", "T7") for h in ("claude", "opencode", "dsh", "pi")
             for rep in (1, 2)]
    return [_rec(pack, t, rep, i < done, harness=h) for i, (h, t, rep) in enumerate(slots)]


def test_summarize_n_cands():
    import summarize
    records = _pack("k2", 40) + _pack("q4", 38) + _pack("i2s", 30)
    md = summarize.render(records, "k2", cands=("q4", "i2s"))
    lines = [ln for ln in md.splitlines() if ln.startswith("- **Reserva**")]
    assert len(lines) == 2
    assert lines[0].startswith("- **Reserva** (`q4` contra `k2`): passa") and "tolerância 3" in lines[0]
    assert lines[1].startswith("- **Reserva** (`i2s` contra `k2`): falha") and "tolerância 3" in lines[1]
    assert "`i2s` prontas" in md


def test_summarize_cli_takes_cands(tmp_path):
    out = tmp_path / "results" / "sessions"
    out.mkdir(parents=True)
    for i, r in enumerate(_pack("k2", 40) + _pack("q4", 38)):
        (out / f"{i:03d}.json").write_text(json.dumps(r))
    md = tmp_path / "s.md"
    r = subprocess.run([sys.executable, str(BENCH / "harness-delivery-2026-11/scripts/summarize.py"), "--out",
                        str(tmp_path / "results"), "--md", str(md), "--base", "k2", "--cands", "q4"],
                       capture_output=True, text=True, cwd=BENCH / "harness-delivery-2026-11/scripts")
    assert r.returncode == 0, r.stderr
    assert "- **Reserva** (`q4` contra `k2`): passa" in md.read_text()


@pytest.fixture(scope="module")
def ac():
    return load(SPLASH16 / "scripts" / "api_contract.py", "api_contract")


class Server177:
    """A Splash 1.7.7 stand-in for api_contract, after the 1.6.0 Server of splash16-2026-11/tests/test_contract.py
    (that module imports its own conftest, which the campaign test command shadows). It answers by path."""

    def __init__(self, temperature_status=400):
        self.temperature_status = temperature_status
        self.requests = {"completed": 0, "cancelled": 0}

    def __call__(self, method, path, body=None):
        body = body or {}
        if path == "/status":
            return 200, {"schema_version": 8, "requests": dict(self.requests), "memory_governor": {},
                         "metrics": {"ttft_parts_ms": {}, "decode_gap_causes": {}}}
        if path == "/v1/messages":
            if isinstance(body.get("stop_sequences"), str):
                return 400, {"error": {"message": "stop_sequences must be an array"}}
            if body.get("temperature", 0) < 0:
                return self.temperature_status, {"error": {"message": "temperature must be between 0 and 2"}}
            return 200, {"content": [], "usage": {}}
        if path == "/v1/chat/completions/count_tokens":
            return 200, {"input_tokens": 42}
        if len(str(body.get("stop"))) > 16384:
            return 400, {"error": {"message": "stop too long"}}
        if body.get("stop"):
            self.requests["completed"] += 1
        cached = 42 + 1024 + 64 if len(body["messages"]) > 1 else 0
        message = {"content": "ok", "reasoning_content": "r"}
        if body.get("tools") and len(body["messages"]) == 1:
            message["tool_calls"] = [{"id": "call_9", "type": "function", "function": {"name": "record", "arguments": "{}"}}]
        return 200, {"choices": [{"message": message, "finish_reason": "stop"}],
                     "usage": {"prompt_tokens": 42, "completion_tokens": 1100,
                               "prompt_tokens_details": {"cached_tokens": cached}}}


def _server_177(temperature_status):
    return Server177(temperature_status)


def test_contract_accepts_177(ac, monkeypatch, tmp_path):
    monkeypatch.setattr(ac, "http_call", lambda base, timeout: _server_177(400))
    out = tmp_path / "c.jsonl"
    monkeypatch.setattr(sys, "argv", ["api_contract.py", "--base-url", "http://x", "--model", "m", "--version", "1.7.7",
                                      "--out", str(out)])
    assert ac.main() == 0
    rows = {r["check"]: r for r in map(json.loads, out.read_text().splitlines())}
    assert sorted(rows) == ["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8"]
    assert all(r["pass"] is True for r in rows.values())


def test_contract_c8_fails_when_177_accepts_negative_temperature(ac):
    rows = {r["check"]: r for r in ac.run_checks(_server_177(200), "m", "1.7.7")}
    assert rows["C8"]["pass"] is False


def test_contract_161_runs_c1_to_c7_only(ac):
    rows = ac.run_checks(_server_177(400), "m", "1.6.1")
    assert [r["check"] for r in rows] == ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]


def test_opencode_24_drops_pure_and_runs_standalone(tmp_path, fake_bin):
    # 2.4.5 refuses --pure ("Unrecognized flag") and otherwise talks to a shared background service.
    from harness import command
    fake_bin("opencode", "opencode v2.4.5")
    argv = command("opencode", "x", tmp_path, tmp_path / "h", _target()).argv
    assert "--pure" not in argv and "--standalone" in argv
    assert argv[1:3] == ["run", "x"] and argv[argv.index("--model") + 1] == "rig/" + _target().model_id
    fake_bin("opencode", "opencode v2.3.0")
    old = command("opencode", "x", tmp_path, tmp_path / "h", _target()).argv
    assert "--pure" in old and "--standalone" not in old

"""Tests of the nemochonk-omlx-2026-12 campaign: oMLX 0.8 state, arm commands, guard, decision rules and queues."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
SCRIPTS = HERE / "scripts"
HARNESS = REPO / "bench" / "qwen3.8-prefix-cache"
SCHEMA_08 = 4  # SETTINGS_VERSION of omlx/model_settings.py at v0.8.8 (results/etapa0-omlx-08-schema.md)
DROP = ("QWEN38_", "FLASHNEXT_", "SPLASH_", "QF_", "CLAUDE", "OMLX_", "GUARD_", "ANTHROPIC")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


OC = load("nemochonk_omlx_config", HARNESS / "scripts" / "omlx_config.py")
SSE = load("nemochonk_sse_client", HARNESS / "scripts" / "sse_client.py")
ARMS_FILE = HARNESS / "config" / "omlx-arms.json"
ARMS = json.loads(ARMS_FILE.read_text())


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(DROP)}
    return dict(env, **extra)


def sh(name, *args, **extra):
    return subprocess.run(["bash", str(SCRIPTS / name), *args], capture_output=True, text=True, env=clean_env(**extra))


def sh_omlx(*args, **extra):
    env = clean_env(OMLX_MODEL_ROOT="/models", QWEN38_OMLX_RUN_ID="golden", **extra)
    return subprocess.run(["bash", str(HARNESS / "scripts" / "run-omlx.sh"), *args], capture_output=True, text=True, env=env)


def arm_settings(arm):
    return OC.load_arm(ARMS_FILE, arm)["model_settings"]


def sse_lines(*deltas):
    lines = [b"data: " + json.dumps({"choices": [{"delta": d, "finish_reason": None}]}).encode() for d in deltas]
    return lines + [b"data: [DONE]"]


def parse_stream(lines):
    fields = SSE.stream_delta_fields(SSE.iter_sse_json(lines))
    return SimpleNamespace(text=fields["content"], reasoning_text=fields["reasoning"])


# --- Task 1: oMLX 0.8.8 and the arms ---

def test_omlx_08_line_is_known():
    assert OC.model_settings_version_for("0.8.8") == SCHEMA_08
    assert OC.model_settings_version_for("0.7.2") == 1


@pytest.mark.parametrize("arm,mtp", [("NX", True), ("NH", True), ("NN", False)])
def test_arm_settings_force_mistral_sampling(arm, mtp):
    s = arm_settings(arm)
    assert s["mtp_enabled"] is mtp and s["skip_vision_encoder"] is True
    assert (s["temperature"], s["top_p"], s["min_p"], s["force_sampling"]) == (1.0, 1.0, 0.005, True)
    assert "top_k" not in s  # the global default (0) must apply, not the probes' top_k 20


def test_model_is_the_pinned_pack():
    m = ARMS["models"]["nemochonk-nano-oq4e"]
    assert m == {"repository": "mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp",
                 "revision": "a4c320e9bbdc8185075ba58cf82cf51c6d71ca73"}


def test_state_files_carry_schema_4_context_and_no_auth(tmp_path):
    root = tmp_path / "models"
    (root / "mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9bbdc8185075ba58cf82cf51c6d71ca73").mkdir(parents=True)
    r = subprocess.run([sys.executable, str(HARNESS / "scripts" / "omlx_config.py"), "--config", str(ARMS_FILE),
                        "--arm", "NX", "--base-path", str(tmp_path / "base"), "--model-root", str(root),
                        "--skip-auth", "--max-context-window", "262144", "--omlx-version", "0.8.8"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    per_model = json.loads((tmp_path / "base" / "model_settings.json").read_text())
    assert per_model["version"] == SCHEMA_08
    (settings,) = per_model["models"].values()
    assert settings["max_context_window"] == 262144 and settings["force_sampling"] is True
    glob = json.loads((tmp_path / "base" / "settings.json").read_text())
    assert glob["auth"]["skip_api_key_verification"] is True


def test_print_shows_context_pin():
    r = sh("run-arm.sh", "ncx", "262144", "--print")
    assert r.returncode == 0, r.stderr
    for want in ("omlx-v0.8.8/bin/omlx", "--host 127.0.0.1", "--port 8000", "--headless", "--no-hf-cache",
                 "--max-concurrent-requests 1", "--memory-guard balanced",
                 "--paged-ssd-cache-max-size 100GB", "max_context_window=262144", "--base-path "):
        assert want in r.stdout, want
    assert "--memory-guard-gb" not in r.stdout and "--hot-cache-max-size" not in r.stdout


def test_new_arm_needs_a_context():
    r = sh_omlx("NX", "--print", QWEN38_OMLX_EXPECTED_VERSION="0.8.8")
    assert r.returncode == 64 and "QWEN38_CTX_SIZE" in r.stderr


def test_new_arm_ignores_a_memory_guard_from_the_environment():
    r = sh_omlx("NX", "--print", QWEN38_OMLX_EXPECTED_VERSION="0.8.8", QWEN38_CTX_SIZE="32768",
                QWEN38_OMLX_MEMORY_GUARD="aggressive")
    assert r.returncode == 0, r.stderr
    assert r.stdout.count("--memory-guard ") == 1 and "aggressive" not in r.stdout


@pytest.mark.parametrize("arm,effort", [("ncx", "xhigh"), ("ncn", "xhigh"), ("nch", "high")])
def test_effort_per_arm(arm, effort):
    r = sh("run-arm.sh", arm, "32768", "--print")
    assert r.returncode == 0, r.stderr
    assert f"FLASHNEXT_EFFORT={effort}" in r.stdout and f"effort: {effort}" in r.stdout
    assert "QWEN38_PROBE_TIMEOUT_S=3600" in r.stdout


@pytest.mark.parametrize("arm,launcher", [("ncx", "NX"), ("nch", "NH"), ("ncn", "NN")])
def test_arm_maps_to_its_launcher_arm(arm, launcher):
    out = sh("run-arm.sh", arm, "32768", "--print").stdout
    assert f"run-omlx.sh {launcher}\n" in out and f'"arm": "{launcher}"' in out


def test_unknown_arm_exits_64():
    assert sh("run-arm.sh", "zzz", "32768", "--print").returncode == 64


def test_old_arms_keep_their_command():
    golden = (HERE / "tests" / "fg-0.7.2.golden").read_text().replace("@ROOT@", str(REPO))
    assert sh_omlx("FG", "--print", QWEN38_OMLX_EXPECTED_VERSION="0.7.2").stdout == golden


def test_stream_reads_both_reasoning_fields():
    for key in ("reasoning_content", "reasoning"):
        r = parse_stream(sse_lines({key: "think"}, {"content": "ok"}))
        assert r.reasoning_text == "think" and r.text == "ok"


def test_reasoning_sent_in_both_fields_counts_once():
    r = parse_stream(sse_lines({"reasoning_content": "think", "reasoning": "think"}, {"content": "ok"}))
    assert r.reasoning_text == "think"


def test_first_token_time_sees_the_reasoning_field():
    assert SSE.delta_piece({"reasoning": "t"}) == "t" and SSE.delta_piece({"content": "c"}) == "c"
    assert SSE.delta_piece({}) == ""


def test_timeout_comes_from_env(monkeypatch):
    monkeypatch.setenv("QWEN38_PROBE_TIMEOUT_S", "3600")
    assert SSE.resolve_timeout(None) == 3600 and SSE.resolve_timeout(120) == 120
    monkeypatch.delenv("QWEN38_PROBE_TIMEOUT_S")
    assert SSE.resolve_timeout(None) == 900


@pytest.mark.parametrize("bad", ["", "abc", "0", "-5"])
def test_bad_timeout_falls_back_to_900(monkeypatch, bad):
    monkeypatch.setenv("QWEN38_PROBE_TIMEOUT_S", bad)
    assert SSE.resolve_timeout(None) == 900


# --- Task 2: download, guard, rules and queues ---

def mod(name):
    return load(f"nemochonk_{name}", SCRIPTS / f"{name}.py")


def jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def guard(tmp_path, wired_gb, free_gb, swap_mb):
    pages = int(wired_gb * 1e9 / 16384)
    (tmp_path / "vm_stat").write_text(
        f"Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free: 100.\nPages wired down: {pages}.\n")
    (tmp_path / "df").write_text(f"{free_gb}\n")
    (tmp_path / "swap0").write_text("0\n")
    return sh("guard.sh", GUARD_VM_STAT=str(tmp_path / "vm_stat"), GUARD_DF=str(tmp_path / "df"),
              GUARD_SWAP_MB=str(swap_mb), GUARD_SWAP0_FILE=str(tmp_path / "swap0")).returncode


def test_guard_stops_on_wired(tmp_path):
    assert guard(tmp_path, wired_gb=117, free_gb=200, swap_mb=0) == 0
    assert guard(tmp_path, wired_gb=119, free_gb=200, swap_mb=0) == 1
    assert guard(tmp_path, wired_gb=90, free_gb=149, swap_mb=0) == 1
    assert guard(tmp_path, wired_gb=90, free_gb=200, swap_mb=2049) == 1


def test_guard_records_the_first_swap_value(tmp_path):
    env = dict(GUARD_VM_STAT=str(tmp_path / "vm"), GUARD_DF=str(tmp_path / "df"), GUARD_SWAP0_FILE=str(tmp_path / "s0"))
    (tmp_path / "vm").write_text("(page size of 16384 bytes)\nPages wired down: 100.\n")
    (tmp_path / "df").write_text("300\n")
    assert sh("guard.sh", GUARD_SWAP_MB="5000", **env).returncode == 0
    assert (tmp_path / "s0").read_text().strip() == "5000"
    assert sh("guard.sh", GUARD_SWAP_MB="7049", **env).returncode == 1


def phase(root, arm, tag, peak_wired_gb, swap_delta_gb, refused=0):
    """Memory samples of one server start, plus probe records with `refused` memory-guard refusals."""
    jsonl(root / "logs" / f"{arm}-32768-t1.0-{tag}-mem.jsonl",
          [{"t": 1, "wired_gb": 60.0, "swap_used_gb": 1.0}, {"t": 2, "wired_gb": peak_wired_gb, "swap_used_gb": 1.0 + swap_delta_gb}])
    rows = [{"arm": arm, "error": None}] + [{"arm": arm, "error": "http_507: Insufficient Storage: oMLX prefill memory guard rejected this prompt"}] * refused
    jsonl(root / "results" / f"{arm}-32768-t1.0-{tag}.jsonl", rows)


def decide(root, rule, arm):
    return mod("decide").main([rule, arm, "--campaign", str(root)])


@pytest.mark.parametrize("peak,swap,refused,want", [(110.0, 0.5, 0, 0), (110.1, 0, 0, 1), (90, 0.6, 0, 1), (90, 0, 1, 1)])
def test_memory_rule(tmp_path, peak, swap, refused, want):
    phase(tmp_path, "ncx", "b", peak_wired_gb=peak, swap_delta_gb=swap, refused=refused)
    assert decide(tmp_path, "memory", "ncx") == want


def test_memory_rule_without_samples_is_incomplete(tmp_path):
    assert decide(tmp_path, "memory", "ncx") == 66


def test_memory_rule_takes_the_worst_server_start(tmp_path):
    phase(tmp_path, "ncx", "b", peak_wired_gb=90, swap_delta_gb=0)
    phase(tmp_path, "ncx", "q-battery-ncx", peak_wired_gb=111, swap_delta_gb=0)
    assert decide(tmp_path, "memory", "ncx") == 1


def speed(root, arm, t_by_ctx, hit=0.99, correct=True, error=None):
    """cache_probe records whose T_turno is exactly t: decode 128 tok/s (512 tokens = 4 s) and tool_turn TTFT t - 4."""
    for ctx, t in t_by_ctx.items():
        rows = [{"arm": arm, "context_target": ctx, "scenario": s, "session_id": "s", "finish_reason": "stop",
                 "error": error, "correct": correct, "decode_tps": 128.0, "cache_hit_ratio": hit,
                 "ttft_ms": (t - 4.0) * 1000 if s == "tool_turn" else 900.0}
                for s in ("cold", "identical", "append", "tool_turn")]
        jsonl(root / "results" / f"{arm}-{ctx}-t1.0-b.jsonl", rows)


@pytest.mark.parametrize("t128,t256,want", [(5.8, 5.9, 0), (5.81, 5.0, 1), (5.0, 5.91, 1)])
def test_speed_rule(tmp_path, t128, t256, want):
    speed(tmp_path, "ncx", {131072: t128, 262144: t256})
    assert decide(tmp_path, "speed", "ncx") == want


def test_speed_rule_needs_both_bands(tmp_path):
    speed(tmp_path, "ncx", {131072: 5.0})
    assert decide(tmp_path, "speed", "ncx") == 66


@pytest.mark.parametrize("kw", [{"hit": 0.89}, {"correct": False}, {"error": "http_500: boom"}])
def test_speed_rule_applies_the_gates_at_256k(tmp_path, kw):
    speed(tmp_path, "ncx", {131072: 5.0})
    speed(tmp_path, "ncx", {262144: 5.0}, **kw)
    assert decide(tmp_path, "speed", "ncx") == 1


def everything(root, arm="ncx", gpqa=43, lcb=48, he=145, rows=264, speed_ok=True, tool_right=20, thinking_only=0,
               longctx_right=8, leaks=0, cc=(True, True), smoke=True):
    """A complete set of results of one arm; each keyword breaks one rule."""
    D = mod("decide")
    items = {k: smoke for k in D.LOAD_ITEMS}
    (root / "results").mkdir(parents=True, exist_ok=True)
    (root / "results" / f"smoke-{arm}.json").write_text(json.dumps({"arm": arm, "items": items}))
    phase(root, arm, "smoke", peak_wired_gb=80, swap_delta_gb=0)
    speed(root, arm, {131072: 5.0 if speed_ok else 8.7, 262144: 5.0 if speed_ok else 8.85})
    turns = [{"record_type": "tool_turn", "correct": False, "finish_reason": "stop", "tool_name": None}] * thinking_only
    jsonl(root / "results" / "toolcall" / f"{arm}-fp0.jsonl",
          turns + [{"record_type": "verdict", "correct": i < tool_right} for i in range(20)])
    for band in (131072, 262144):
        jsonl(root / "results" / "longctx" / f"{arm}-262144-{band}.jsonl",
              [{"record_type": "longctx", "correct": i < longctx_right} for i in range(8)])
    left = rows
    for suite, n, right in (("gpqa", 50, gpqa), ("livecodebench", 50, lcb), ("humaneval", 164, he)):
        keep = n if suite != "humaneval" else n - (264 - rows)
        jsonl(root / "results" / "battery" / "t1" / arm / f"{suite}.jsonl",
              [{"dataset_idx": i, "correct": i < right} for i in range(keep)])
    jsonl(root / "results" / "ptbr" / f"{arm}.jsonl",
          [{"id": i, "content": "Olá, tudo bem? 你好" if i < leaks else "Olá, tudo bem? Ação."} for i in range(30)])
    for task, done in zip("ab", cc):
        (root / "results" / f"cc-{arm}-{task}.json").write_text(json.dumps({"task": task, "task_done": done}))


def final(root, **kw):
    everything(root, **kw)
    return decide(root, "final", "ncx")


def verdict(root, speed_ok, others_ok):
    everything(root, speed_ok=speed_ok, tool_right=20 if others_ok else 10)
    decide(root, "final", "ncx")
    out = json.loads((root / "results" / "rules.json").read_text())
    out["t_turno_ratio"] = {int(k): v for k, v in out["t_turno_ratio"].items()}
    return out


def test_all_rules_pass_gives_a_driver_candidate(tmp_path):
    assert final(tmp_path) == 0
    assert json.loads((tmp_path / "results" / "rules.json").read_text())["verdict"] == "driver-candidate"
    assert "| Velocidade |" in (tmp_path / "results" / "tables.md").read_text()


def test_quality_margins(tmp_path):
    assert final(tmp_path / "a", gpqa=40, lcb=46, he=145) == 0          # 231 of 264, -3 and -2 per suite
    assert final(tmp_path / "b", gpqa=39, lcb=48, he=145) == 1          # -4 in one suite
    assert final(tmp_path / "c", gpqa=41, lcb=46, he=143) == 1          # 230 of 264


def test_speed_only_failure_is_second_model(tmp_path):
    v = verdict(tmp_path, speed_ok=False, others_ok=True)
    assert v["verdict"] == "second-model" and v["t_turno_ratio"][131072] > 1


def test_speed_and_tool_failure_is_not_second_model(tmp_path):
    assert verdict(tmp_path, speed_ok=False, others_ok=False)["verdict"] == "diagnose-mtp"


def test_partial_battery_has_no_verdict(tmp_path):
    assert final(tmp_path, gpqa=43, lcb=48, he=145, rows=263) == 66


@pytest.mark.parametrize("kw,rule", [({"tool_right": 18}, "tool_calls"), ({"thinking_only": 1}, "tool_calls"),
                                     ({"longctx_right": 7}, "long_context"), ({"leaks": 2}, "language"),
                                     ({"cc": (True, False)}, "claude_code"), ({"smoke": False}, "load")])
def test_each_rule_can_fail_alone(tmp_path, kw, rule):
    assert final(tmp_path, **kw) == 1
    rules = json.loads((tmp_path / "results" / "rules.json").read_text())["rules"]
    assert [k for k, v in rules.items() if v["pass"] is False] == [rule]


def test_one_language_leak_is_allowed(tmp_path):
    assert final(tmp_path, leaks=1) == 0


def test_load_rule_reads_the_smoke_file(tmp_path):
    D = mod("decide")
    assert decide(tmp_path, "load", "ncx") == 66
    items = dict.fromkeys(D.LOAD_ITEMS, True)
    (tmp_path / "results" / "smoke-ncx.json").write_text(json.dumps({"items": items}))
    assert decide(tmp_path, "load", "ncx") == 0
    items["sampling_forced"] = None                                     # not verifiable: recorded, does not fail
    (tmp_path / "results" / "smoke-ncx.json").write_text(json.dumps({"items": items}))
    assert decide(tmp_path, "load", "ncx") == 0
    items["context"] = False
    (tmp_path / "results" / "smoke-ncx.json").write_text(json.dumps({"items": items}))
    assert decide(tmp_path, "load", "ncx") == 1
    items["context"] = True
    del items["needle"]
    (tmp_path / "results" / "smoke-ncx.json").write_text(json.dumps({"items": items}))
    assert decide(tmp_path, "load", "ncx") == 66


def test_pin_context_compares_the_served_limit():
    P = mod("pin_context")
    status = {"models": [{"id": "m", "max_context_window": 262144, "reasoning_levels": ["low", "high", "max"]}]}
    assert P.check(status, "m", 262144) == (True, 262144, ["low", "high", "max"])
    assert P.check(status, "m", 131072)[0] is False
    assert P.check(status, "other", 262144)[0] is False
    assert P.check({"models": [{"id": "m", "max_context_window": None}]}, "m", 262144)[0] is False


def test_smoke_separates_no_tool_call_from_bad_json():
    C = mod("smoke_checks")
    call = lambda args: {"tool_calls": [{"function": {"name": "f", "arguments": args}}]}
    assert C.judge_tool_call(call('{"path": "a"}')) == "ok"
    assert C.judge_tool_call(call('{"path": ')) == "invalid_json"
    assert C.judge_tool_call({"content": "I would call f"}) == "no_tool_call"
    assert C.judge_tool_call({"tool_calls": []}) == "no_tool_call"


def test_smoke_cache_ratio_needs_the_cached_field():
    C = mod("smoke_checks")
    assert C.cache_ratio({"prompt_tokens": 1000, "prompt_tokens_details": {"cached_tokens": 950}}) == 0.95
    assert C.cache_ratio({"prompt_tokens": 1000}) is None


@pytest.mark.parametrize("asked_greedy,min_p_greedy,want", [
    (8, 1, True), (6, 3, True),    # greedy sampling asked and not applied, while greedy through min_p repeats itself
    (1, 1, False), (3, 3, False),  # the request's temperature 0 was applied
    (4, 1, None), (5, 1, None),    # between the two limits
    (8, 4, None), (8, 8, None)])   # the control varies too: variation proves nothing
def test_smoke_sampling_verdict(asked_greedy, min_p_greedy, want):
    """2026-12-24: the old check compared one uncached answer with two cached ones, and the server is not repeatable."""
    texts = lambda n: [f"t{i % n}" for i in range(8)]
    assert mod("smoke_checks").sampling_forced(texts(asked_greedy), texts(min_p_greedy)) is want


def test_smoke_sampling_needs_every_answer():
    C = mod("smoke_checks")
    many = [f"t{i}" for i in range(8)]
    assert C.sampling_forced(many[:7] + [""], ["x"] * 8) is None
    assert C.sampling_forced(many, ["x"] * 7) is None


def fake_pack(root, model_type="mistral_large5", size=58472961943):
    d = root / "mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9bbdc8185075ba58cf82cf51c6d71ca73"
    d.mkdir(parents=True)
    cfg = json.dumps({"model_type": model_type}).encode()
    (d / "config.json").write_bytes(cfg)
    with open(d / "model.safetensors", "wb") as fh:
        fh.truncate(size - len(cfg))                                    # sparse: no disk used
    return root


@pytest.mark.parametrize("kw,want", [({}, 0), ({"model_type": "nemochonk"}, 66), ({"size": 58472961942}, 67)])
def test_download_checks_the_pack(tmp_path, kw, want):
    r = sh("download.sh", "--check", DOWNLOAD_MODEL_ROOT=str(fake_pack(tmp_path, **kw)))
    assert r.returncode == want, r.stdout + r.stderr


def test_download_rejects_a_wrong_wheel(tmp_path):
    (tmp_path / "w.whl").write_bytes(b"not the wheel")
    r = sh("download.sh", "--check-wheel", str(tmp_path / "w.whl"))
    assert r.returncode == 65


def test_download_print_names_the_pins():
    out = sh("download.sh", "--print").stdout
    for want in ("omlx-0.8.8-cp313-cp313-macosx_15_0_universal2.whl",
                 "17c319bcf6a4c91a31ef36e4799a61bca11b00fb467c45bc8fe9bafe8dbeb939",
                 "mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp", "a4c320e9bbdc8185075ba58cf82cf51c6d71ca73"):
        assert want in out, want


QUEUE_SH = REPO / "bench" / "qwen4-vs-flashnext-2026-12" / "scripts" / "queue.sh"


def sh_queue(*args):
    return subprocess.run(["bash", str(QUEUE_SH), *args[:-1], str(SCRIPTS / args[-1])], capture_output=True, text=True,
                          env=clean_env(QUEUE_CAMPAIGN_DIR=str(HERE), LOGS_DIR="/nonexistent"))


def test_queues_parse():
    for q in ("queue.txt", "queue-nch.txt", "queue-ncn.txt"):
        r = sh_queue("--dry-run", q)
        assert r.returncode == 0, r.stderr
        assert r.stdout.strip(), q


def queue_commands(name):
    return [l.split(" ", 2) for l in (SCRIPTS / name).read_text().splitlines() if l.strip() and not l.startswith("#")]


def test_gate_lines_stop_the_queue(tmp_path):
    gates = [c for p, i, c in queue_commands("queue.txt") if i in ("load-ncx", "memory-ncx")]
    assert len(gates) == 2
    for cmd in gates:
        (tmp_path / "logs").mkdir(exist_ok=True)
        (tmp_path / "scripts").mkdir(exist_ok=True)
        (tmp_path / "scripts" / "decide.py").write_text("import sys; sys.exit(1)\n")
        r = subprocess.run(["bash", "-c", cmd], cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode != 0 and (tmp_path / "logs" / "STOP").exists(), cmd
        (tmp_path / "logs" / "STOP").unlink()


def test_main_queue_covers_every_phase():
    ids = [f"{p}-{i}" for p, i, _ in queue_commands("queue.txt")]
    for want in ("a-smoke-ncx", "a-load-ncx", "b-speed-32k", "b-speed-128k", "b-speed-256k", "b-memory-ncx",
                 "b-speed-rule", "c-longctx", "c-toolcall", "c-ptbr", "d-battery", "e-claude-code", "f-final"):
        assert want in ids, want


@pytest.mark.parametrize("script,args", [("toolcall.sh", ("ncx",)), ("battery.sh", ("ncx",)), ("battery.sh", ("nch",)),
                                         ("toolcall.sh", ("nch",)), ("longctx-arm.sh", ("ncx", "262144", "131072", "262144")),
                                         ("smoke.sh", ("ncx",))])
def test_probe_commands_print(script, args):
    r = sh(script, *args, "--print")
    assert r.returncode == 0, r.stderr
    assert "omlx-v0.8.8/bin/omlx" in r.stdout and "max_context_window=262144" in r.stdout


@pytest.mark.parametrize("arm,effort", [("ncx", "xhigh"), ("nch", "high")])
def test_probes_send_the_effort_of_the_arm(arm, effort):
    assert f"--reasoning-effort {effort} " in sh("toolcall.sh", arm, "--print").stdout
    assert f"reasoning-effort xhigh" in sh("toolcall.sh", "ncx", "--print").stdout
    assert f"effort: {effort}" in sh("battery.sh", arm, "--print").stdout


def test_start_sets_the_queue_environment():
    text = (SCRIPTS / "start.sh").read_text()
    for want in ('PORTS="8585 11234 8000"', "scripts/guard.sh", "rig-drivers/serve-flashnext.sh"):
        assert want in text, want


# --- Review fixes ---

def test_guard_stops_on_a_wired_peak_the_sampler_saw(tmp_path):
    """The guard runs between lines, when the server is down: the peak is in the sampler files, not in vm_stat."""
    jsonl(tmp_path / "logs" / "ncx-131072-t1.0-b-mem.jsonl", [{"wired_gb": 70.0}, {"wired_gb": 119.2}, {"wired_gb": 9.0}])
    (tmp_path / "vm").write_text("(page size of 16384 bytes)\nPages wired down: 100.\n")
    (tmp_path / "df").write_text("300\n")
    env = dict(GUARD_VM_STAT=str(tmp_path / "vm"), GUARD_DF=str(tmp_path / "df"), GUARD_SWAP_MB="0",
               GUARD_SWAP0_FILE=str(tmp_path / "s0"), GUARD_LOGS_DIR=str(tmp_path / "logs"))
    r = sh("guard.sh", **env)
    assert r.returncode == 1 and "119.2" in r.stdout, r.stdout + r.stderr
    jsonl(tmp_path / "logs" / "ncx-131072-t1.0-b-mem.jsonl", [{"wired_gb": 117.9}])
    assert sh("guard.sh", **env).returncode == 0


def test_probes_send_the_min_p_of_the_card(monkeypatch):
    """oMLX 0.8.8 forces temperature, top_p and top_k only: a min_p in the request wins over the model setting."""
    sys.path.insert(0, str(HARNESS / "scripts"))
    CP = load("nemochonk_cache_probe", HARNESS / "scripts" / "cache_probe.py")
    monkeypatch.delenv("QWEN38_PROBE_MIN_P", raising=False)
    assert CP.probe_min_p() == 0.0
    monkeypatch.setenv("QWEN38_PROBE_MIN_P", "0.005")
    assert CP.probe_min_p() == 0.005
    assert "QWEN38_PROBE_MIN_P=0.005" in sh("run-arm.sh", "ncx", "32768", "--print").stdout
    assert "--min-p 0.005 " in sh("toolcall.sh", "ncx", "--print").stdout
    assert "--min-p 0.005" in sh("battery.sh", "ncx", "--print").stdout
    assert "--min-p 0 " not in sh("battery.sh", "ncx", "--print").stdout


def test_language_rule_does_not_pass_on_failed_requests(tmp_path):
    everything(tmp_path)
    jsonl(tmp_path / "results" / "ptbr" / "ncx.jsonl",
          [{"id": i, "content": "", "error": "HTTPError: HTTP Error 400"} for i in range(30)])
    assert decide(tmp_path, "final", "ncx") == 66
    rule = json.loads((tmp_path / "results" / "rules.json").read_text())["rules"]["language"]
    assert rule["pass"] is None and rule["answers"] == 0


@pytest.mark.parametrize("path,error", [
    ("longctx/ncx-262144-262144.jsonl", "HTTP 507: prompt does not fit"),
    ("toolcall/ncx-fp0.jsonl", "HTTPError: HTTP Error 507: Insufficient Storage"),
    ("ptbr/ncx.jsonl", "http_503: oMLX memory guard: ceiling reached"),
    ("ncx-262144-t1.0-b.jsonl", "http_400: oMLX prefill memory guard rejected this prompt"),
])
def test_memory_rule_counts_refusals_of_every_probe(tmp_path, path, error):
    phase(tmp_path, "ncx", "b", peak_wired_gb=80, swap_delta_gb=0)
    jsonl(tmp_path / "results" / path, [{"error": error}])
    assert decide(tmp_path, "memory", "ncx") == 1


def test_other_arms_refusals_do_not_count(tmp_path):
    phase(tmp_path, "ncx", "b", peak_wired_gb=80, swap_delta_gb=0)
    jsonl(tmp_path / "results" / "ptbr" / "nch.jsonl", [{"error": "HTTP 507"}])
    assert decide(tmp_path, "memory", "ncx") == 0


@pytest.mark.parametrize("ctx", ["32768", "131072", "262144"])
def test_every_server_start_checks_the_context(ctx):
    out = sh("run-arm.sh", "ncx", ctx, "--print").stdout
    line = next((l for l in out.splitlines() if l.startswith("ready-check: ")), "")
    assert "pin_context.py" in line and f"--want {ctx}" in line, out


def test_ready_check_failure_stops_the_candidate():
    text = (REPO / "bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh").read_text()
    assert 'bash -c "$FLASHNEXT_READY_CHECK" || {' in text and "exit 70" in text


def test_longctx_starts_each_band_from_an_empty_file():
    out = sh("longctx-arm.sh", "ncx", "262144", "131072", "262144", "--print").stdout
    exec_line = next(l for l in out.splitlines() if l.startswith("exec: "))
    assert exec_line.index(': > "') < exec_line.index("longctx_probe.py")
    assert '-$b.jsonl"; python3' in exec_line


def test_empty_smoke_file_is_incomplete_and_the_queue_empties_it(tmp_path):
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "smoke-ncx.json").write_text("")
    assert decide(tmp_path, "load", "ncx") == 66
    smoke = next(c for p, i, c in queue_commands("queue.txt") if i == "smoke-ncx")
    assert smoke.startswith(": > results/smoke-ncx.json")


def test_memory_is_a_gate_after_every_measuring_phase(tmp_path):
    cmds = {i: c for p, i, c in queue_commands("queue.txt")}
    for gate in ("memory-ncx", "memory-c", "memory-d"):
        assert "touch logs/STOP" in cmds[gate], gate


def test_start_refuses_a_gate_that_failed_before(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "start.sh").write_text((SCRIPTS / "start.sh").read_text())
    (tmp_path / "logs" / "done").mkdir(parents=True)
    (tmp_path / "logs" / "done" / "a-load-ncx").write_text("1\n")
    r = subprocess.run(["bash", str(tmp_path / "scripts" / "start.sh")], capture_output=True, text=True, env=clean_env())
    assert r.returncode == 75 and "a-load-ncx" in r.stdout, r.stdout + r.stderr
    (tmp_path / "logs" / "done" / "a-load-ncx").write_text("0\n")
    r = subprocess.run(["bash", str(tmp_path / "scripts" / "start.sh")], capture_output=True, text=True, env=clean_env())
    assert "CAMPAIGN: stopped (download)" in r.stdout      # past the gate check; the copy has no download.sh


def test_effort_item_fails_only_on_a_wrong_applied_effort():
    C = mod("smoke_checks")
    assert C.effort_item({"max"}) is True and C.effort_item({"xhigh", "max"}) is True
    assert C.effort_item(set()) is None and C.effort_item({"xhigh"}) is None   # only the requested value: unknown
    assert C.effort_item({"high"}) is False and C.effort_item({"xhigh", "high"}) is False


def test_tool_call_label_names_a_failed_request():
    C = mod("smoke_checks")
    assert C.tool_label({"error": "http_500: x", "message": {}, "finish_reason": None}) == "request_failed"
    assert C.tool_label({"error": None, "message": {}, "finish_reason": "length"}) == "truncated"
    assert C.tool_label({"error": None, "message": {"content": "text"}, "finish_reason": "stop"}) == "no_tool_call"


def test_rules_files_are_per_arm(tmp_path):
    everything(tmp_path)
    decide(tmp_path, "final", "ncx")
    before = (tmp_path / "results" / "rules.json").read_text()
    decide(tmp_path, "final", "nch")
    assert (tmp_path / "results" / "rules.json").read_text() == before
    assert json.loads((tmp_path / "results" / "rules-nch.json").read_text())["arm"] == "nch"

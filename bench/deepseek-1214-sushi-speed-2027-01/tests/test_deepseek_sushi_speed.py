"""The rules of decide.py at their limits, and the commands of run-arm.sh."""
import importlib.util
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

CAMPAIGN = Path(__file__).resolve().parents[1]
SCRIPTS = CAMPAIGN / "scripts"
spec = importlib.util.spec_from_file_location("deepseek_speed_decide", SCRIPTS / "decide.py")
decide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(decide)
ane_spec = importlib.util.spec_from_file_location("deepseek_speed_ane", SCRIPTS / "ane_calc.py")
ane = importlib.util.module_from_spec(ane_spec)
ane_spec.loader.exec_module(ane)
TEXTS = [f"t{n}" for n in range(8)]
WOBBLE = (1.0, 1.004, 0.996, 1.002)
LEFT_AFTER_SMOKE = {"mem100"}  # its swap grew by 0.53 GB in the smoke test, and the limit is 0.5: queue 1 does not have it


def save(folder, name, rows, swap=0.0):
    (folder / f"{name}.jsonl").write_text("\n".join(map(json.dumps, rows)))
    with (folder / "runs.jsonl").open("a") as f:
        f.write(json.dumps({"name": name, "swap_delta_gb": swap, "ram_peak_gb": 105}) + "\n")


def writing(folder, arm, factor, swap=0.0):
    for n, wobble in enumerate(WOBBLE, 1):
        save(folder, f"{arm}-write-{n}", [{"record_type": "decode", "context": 32768, "task": t, "error": None, "completion_tokens": 1001,
                                           "decode_s": 1000 / (60 * factor * wobble)} for t in TEXTS for _ in range(2)], swap)


def turns(folder, arm, starts, cold=186.0, append=44.0, tool=4.06, first=1, tps=60.0):
    for n in range(first, first + starts):
        k = WOBBLE[(n - 1) % len(WOBBLE)]
        save(folder, f"{arm}-turn-{n}", [{"scenario": s, "finish_reason": "stop", "error": None, "correct": True, "ttft_ms": v * k * 1000, "decode_tps": tps}
                                         for s, v in (("cold", cold), ("identical", 0.1), ("append", append), ("tool_turn", tool))])


def settings(folder, index=1.0, rows=1.0, mem=1.0, mem_tool=4.06, swap=0.0, **cp8):
    for arm, factor in (("base", 1.0), ("index", index), ("rows", rows)):
        writing(folder, arm, factor)
    writing(folder, "mem100", mem, swap)
    turns(folder, "base", 2)
    turns(folder, "mem100", 2, tool=mem_tool)
    turns(folder, "cp16", 2, append=19)
    turns(folder, "cp8", 2, **{"append": 7, **cp8})
    return decide.stage("settings", folder)


def test_writing_passes_from_3_percent(tmp_path):
    result = settings(tmp_path, index=1.04, rows=1.02)
    assert result["passed"] == ["index", "cp8"]


def test_the_near_points_must_not_make_the_cold_prompt_slow(tmp_path):
    assert settings(tmp_path, cold=195)["passed"] == ["cp16"]


def test_swap_takes_an_arm_out(tmp_path):
    assert "mem100" in settings(tmp_path, mem_tool=3.6)["passed"]
    (tmp_path / "b").mkdir()
    assert "mem100" not in settings(tmp_path / "b", mem_tool=3.6, swap=0.6)["passed"]


def test_code_stage(tmp_path):
    for arm, factor in (("built", 1.0), ("block", 1.05), ("draft8", 0.9)):
        writing(tmp_path, arm, factor)
    turns(tmp_path, "built", 3)
    turns(tmp_path, "ahead", 3, tool=3.2)
    assert decide.stage("code", tmp_path)["passed"] == ["block", "ahead"]


def test_the_kernels_stage_reads_its_own_base(tmp_path):
    turns(tmp_path, "base", 2, tool=9.0)
    turns(tmp_path, "base", 2, first=3)
    turns(tmp_path, "index", 2, tool=3.7)
    turns(tmp_path, "rows", 2, tool=4.0)
    assert decide.stage("kernels", tmp_path)["passed"] == ["index"]


def test_the_combination_needs_a_faster_session_and_keeps_the_limit_of_the_first_read(tmp_path):
    turns(tmp_path, "built", 2, tool=9.0)
    turns(tmp_path, "built", 2, first=4)
    turns(tmp_path, "ahead16", 2, cold=189.0, append=20.0, tool=3.9)
    turns(tmp_path, "ahead8", 2, cold=195.0, append=7.0, tool=3.9)
    found = decide.stage("combination", tmp_path)
    assert found["passed"] == ["ahead16"]
    assert found["arms"]["ahead8"]["turn"]["times"]["session, same writing"]["95% between starts"][1] < 1
    turns(tmp_path, "ahead16", 2, tool=4.06)
    assert decide.stage("combination", tmp_path)["passed"] == []


def test_the_times_add_the_answer_to_the_wait(tmp_path):
    turns(tmp_path, "base", 2, first=3, tps=51.2)
    turns(tmp_path, "index", 2, tool=2.0, tps=102.4)
    turns(tmp_path, "rows", 2)
    found = decide.stage("kernels", tmp_path)["arms"]["index"]["turn"]["times"]
    assert found["turn"]["base"] == pytest.approx(14.06, rel=0.01) and found["turn"]["cand"] == pytest.approx(7.0, rel=0.01)
    assert found["turn, same writing"]["cand"] == pytest.approx(12.0, rel=0.01)
    assert found["session"]["base"] == pytest.approx(186 + 44 + 20 * 4.06 + 22 * 10, rel=0.01)


def test_the_turn_is_the_one_of_the_shared_tool(tmp_path):
    turns(tmp_path, "base", 1, tps=47.0)
    start = decide.waits(tmp_path, "base-turn-1")
    assert decide.totals(start)["turn"] == pytest.approx(decide.stats.turn(decide.read(tmp_path, "base-turn-1"))["t_turno_s"])


def test_an_arm_measured_in_writing_only_gets_calculated_times(tmp_path):
    found = settings(tmp_path, index=2.0)["arms"]["index"]["write"]["times, calculated"]["turn"]
    assert found["base"] == pytest.approx(4.06 + 512 / 60, rel=0.01) and found["cand"] == pytest.approx(4.06 + 512 / 120, rel=0.01)


def test_an_arm_with_a_missing_start_is_incomplete_and_the_others_keep_their_result(tmp_path):
    settings(tmp_path, index=1.04, mem_tool=3.6)
    (tmp_path / "mem100-turn-2.jsonl").unlink()
    result = decide.stage("settings", tmp_path)
    assert list(result["incomplete"]) == ["mem100"] and result["passed"] == ["index", "cp8"]


def test_no_verdict_without_the_base(tmp_path):
    writing(tmp_path, "index", 1.0)
    with pytest.raises(decide.Missing):
        decide.stage("settings", tmp_path)


@pytest.mark.parametrize("cached,problems", [(24576, 0), (0, 1)])
def test_smoke_needs_a_restore_point(tmp_path, cached, problems):
    for arm in decide.SMOKE:
        save(tmp_path, f"{arm}-smoke-1", [{"scenario": s, "finish_reason": "stop", "error": None, "correct": True, "cached_tokens": cached}
                                          for s in ("cold", "append")])
    assert len(decide.smoke(tmp_path)["failed"]) == problems


def ane_log(folder, name, text):
    logs = folder.parent / "logs"
    logs.mkdir(exist_ok=True)
    (logs / f"{name}-server.log").write_text(text)


def shared(folder, cold, tool=4.06, fallback=0):
    turns(folder, "ane-off", 2)
    turns(folder, "ane-shared", 2, cold=cold, tool=tool)
    for n in (1, 2):
        ane_log(folder, f"ane-off-turn-{n}", "")
        ane_log(folder, f"ane-shared-turn-{n}", f"[dsv41-ane] shared N=32768 blocks=160 fallback={fallback} wait=12.5ms (evaluate=1ms convert=1ms)\n" * 4)
    return decide.stage("ane-shared", folder)


def test_the_neural_engine_needs_a_faster_first_read_and_no_slower_turn(tmp_path):
    for n, (cold, tool, want) in enumerate([(173, 4.06, True), (186, 4.06, False), (173, 4.3, False)]):
        folder = tmp_path / str(n) / "results"
        folder.mkdir(parents=True)
        assert (shared(folder, cold, tool)["passed"] == ["ane-shared"]) is want


def test_a_block_that_the_gpu_ran_takes_the_neural_engine_out(tmp_path):
    (tmp_path / "results").mkdir()
    found = shared(tmp_path / "results", 173, fallback=1)
    assert found["passed"] == [] and found["neural engine"]["ane-shared-turn-1"]["fallback"] == 4


def test_the_smoke_of_the_neural_engine_needs_its_work_in_the_log(tmp_path):
    folder = tmp_path / "results"
    folder.mkdir()
    for arm in decide.ANE_SMOKE:
        save(folder, f"{arm}-smoke-1", [{"scenario": s, "finish_reason": "stop", "error": None, "correct": True} for s in ("cold", "append")])
        ane_log(folder, f"{arm}-smoke-1", "")
    assert len(decide.smoke(folder, decide.ANE_SMOKE)["failed"]) == 1
    ane_log(folder, "ane-shared-smoke-1", "[dsv41-ane] shared N=32768 blocks=160 fallback=0 wait=1.0ms")
    assert decide.smoke(folder, decide.ANE_SMOKE)["failed"] == []


def test_the_code_tests_need_each_result_and_take_the_last_one(tmp_path):
    rows = [{"name": name, "exit": 0, "passed": True} for name in decide.ane_code_test.TESTS]
    (tmp_path / "ane-code.jsonl").write_text("\n".join(map(json.dumps, [{"name": "routed", "exit": 1, "passed": False}, *rows])))
    assert decide.ane_code(tmp_path)["failed"] == []
    (tmp_path / "ane-code.jsonl").write_text("\n".join(map(json.dumps, rows[1:])))
    assert len(decide.ane_code(tmp_path)["failed"]) == 1


def test_a_skipped_code_test_did_not_pass():
    passed = decide.ane_code_test.passed
    assert passed(0, "1/1 dsv41 ane: the routed chain...OK\nAll 1 tests passed.") and passed(0, "  rows 64\nPASS: 0 failures")
    assert not passed(0, "1/1 dsv41 ane: small...SKIP\n0 passed; 1 skipped; 0 failed.") and not passed(0, "SKIP: no device") and not passed(1, "OK")
    assert not passed(0, "")
    slow = decide.ane_code_test.run("mode", ["bash", "-c", "echo OK; exit 3"])
    assert slow["exit"] == 3 and not slow["passed"] and slow["wall_end"] >= slow["wall_start"]


def test_the_two_sides_of_the_neural_engine_use_one_build():
    off, on = plan("ane-off", "turn"), plan("ane-shared", "turn")
    assert "sushi-v2.0.0-ane/sushi" in off and "sushi-v2.0.0-ane/sushi" in on
    assert "SUSHI_DSV41_ANE" not in off and "SUSHI_DSV41_ANE=shared" in on


def plan(arm, test):
    done = subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), arm, test, "1", "--print"], capture_output=True, text=True,
                          env={**os.environ, "SUSHI_DSV41_INDEX_SMAT": "1"})
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.mark.parametrize("arm,setting", [("index", "SUSHI_DSV41_INDEX_SMAT=1"), ("block", "SUSHI_DSV41_BLOCK_VERIFY=1"), ("cp16", "SUSHI_DSV41_CED_CP_STRIDE=16384")])
def test_the_command_says_the_variables_of_the_arm(arm, setting):
    assert setting in plan(arm, "turn") and "SMAT=1" not in plan("base", "turn")


def test_the_combination_has_both_settings_and_the_profile_has_its_log():
    assert "SUSHI_DSV41_WIDE_PREFETCH=1 SUSHI_DSV41_CED_CP_STRIDE=16384" in plan("ahead16", "turn")
    text = plan("prof", "read")
    assert "SUSHI_ENGINE_KERNEL_PROF=all" in text and "debug" in text and "--scenarios cold" in text
    assert "debug" not in plan("plain", "read")


def test_the_cut_has_the_matrices_of_the_layer_and_their_description(tmp_path):
    names = ["attn.wq_a", "attn.wq_b", "attn.wo_a", "attn.wo_b"] + [f"ffn.shared_experts.w{n}" for n in (1, 2, 3)]
    header, data = {"__metadata__": {"codebook_table": "spec1-w15"}}, b""
    for layer in (5, 6):
        for n, name in enumerate(names):
            shape = [2, 4, 8, 64] if name == "attn.wo_a" else [4, 8, 64]
            header[f"layers.{layer}.{name}.trellis"] = {"dtype": "U8", "shape": shape, "data_offsets": [len(data), len(data) + 3]}
            data += bytes([layer, n, 0])
    text = json.dumps(header).encode()
    (tmp_path / "model-trunk-00.safetensors").write_bytes(struct.pack("<Q", len(text)) + text + data)
    command = [sys.executable, str(SCRIPTS / "ane-bench/cut_weights.py"), str(tmp_path)]
    out = subprocess.run([*command, "6"], capture_output=True, check=True).stdout
    size = struct.unpack("<Q", out[:8])[0]
    found = json.loads(out[8:8 + size])
    assert out[8 + size:] == b"".join(bytes([6, n, 0]) for n in range(7)) and len(found) == 8
    described = json.loads(found["__metadata__"]["stq_tensors"])
    assert described["layers.6.attn.wo_a"]["orig_shape"] == [2, 128, 64] and described["layers.6.attn.wq_a"]["window"] == 15
    assert subprocess.run([*command, "7"], capture_output=True).returncode == 1


def test_the_reads_beside_the_neural_engine_are_the_same_reads():
    beside, read = plan("plain", "beside"), plan("plain", "read")
    assert "ane.sh" in beside and "ane.sh" not in read
    assert beside.count("--context 32768 --scenarios cold") == read.count("--context 32768 --scenarios cold") == 1
    assert subprocess.run(["bash", str(SCRIPTS / "ane.sh")], capture_output=True, env={**os.environ, "HOME": "/nonexistent"}).returncode != 0


profile_spec = importlib.util.spec_from_file_location("deepseek_speed_profile", SCRIPTS / "ane_profile.py")
profile = importlib.util.module_from_spec(profile_spec)
profile_spec.loader.exec_module(profile)


def test_the_profile_takes_the_last_request_and_the_place_of_each_call():
    macro = "dsv41.dsv41_macro.runWithAhead (in sushi) (dsv41_macro.zig:%d)"
    names = {"0x1": "dsv41.dsv41_mla.qProj (in sushi) (dsv41_mla.zig:1994)", "0x2": macro % 1009, "0x3": "rate_groups.moePrefillSharedFusedFromWith (in sushi)",
             "0x4": macro % 1192, "0x5": macro % 1417, "0x6": "other"}
    rows = [("a_gemm_simdmat_64__x|i1=1280,i2=32768,", "0x1 0x2", 300), ("a_gemm_simdmat_32__x|i1=5120,", "0x3 0x4", 200),
            ("a_gemm_simdmat_tm_32__x|i1=5120,", "0x3 0x4", 500), ("b", "0x1 0x5", 70), ("c", "0x6", 9)]
    def block(extra):
        return "\n".join(f"[engine-prof] {k}: 2.0 dispatches, {ms + extra:.3f} ms total, 1 us each; at {at}" for k, at, ms in rows)
    first = "[engine-prof] a_gemm_simdmat_64__x|i1=1280,i2=32768,: 1.0 dispatches, 100.000 ms total, 1 us each; at 0x1 0x2"
    text = f"{first}\n[dsv41-macro] final N=32768 K=8 layers=0..20+20 total=1100.0ms (attn=1ms)\n{block(0)}"
    found = profile.summary(text, names)
    assert found["whole read, ms"] == pytest.approx({"attention": 200, "experts": 700, "last tokens": 70, "outside": 9})
    assert found["projections"] == pytest.approx({"wq_a": 0, "wq_b": 0.1, "wo_a": 0, "wo_b": 0, "shared": 0.1})


GPU = {"attention": 11.0, "experts": 12.0, "projections": {"wq_a": 0.5, "wq_b": 2.0, "wo_a": 1.5, "wo_b": 2.0, "shared": 2.0}}


def test_a_fast_neural_engine_leaves_only_the_work_of_the_gpu(monkeypatch):
    monkeypatch.setattr(ane, "DELIVERY_S", 0)
    times = ane.calculate(GPU, dict.fromkeys(GPU["projections"], 0.0), 1.0)
    assert times == pytest.approx({"ane-shared": 21 / 23, "ane-input": 18.5 / 23, "ane-all": 15 / 23})


def test_a_slow_neural_engine_or_a_slow_gpu_takes_the_gain_away():
    assert ane.calculate(GPU, dict.fromkeys(GPU["projections"], 13.0), 1.0)["ane-shared"] > 1
    assert ane.calculate(GPU, dict.fromkeys(GPU["projections"], 2.0), 3.0)["ane-shared"] > 1


def test_every_writing_arm_has_the_same_restore_points_and_no_seed():
    for arm in ("base", "index", "rows", "mem100", "built", "block", "draft8"):
        text = plan(arm, "write")
        assert "SUSHI_DSV41_CED_CP_STRIDE=8192" in text and "--no-seed" in text and "0.35" in text


@pytest.mark.parametrize("args", [("base",), ("other", "turn", "1"), ("base", "other", "1"), ("base", "turn", "0")])
def test_usage(args):
    assert subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), *args], capture_output=True).returncode == 64


def test_the_queues_have_the_starts_that_the_rules_read():
    lines = [line.split() for path in SCRIPTS.glob("queue-*.txt") for line in path.read_text().splitlines() if " scripts/run-arm.sh " in line]
    have = {f"{arm}-{test}-{n}" for *_, arm, test, n in lines}
    want = {f"{arm}-{test}-{n + (decide.FIRST_BASE.get(stage, 1) - 1 if arm == base else 0)}"
            for stage, (base, tests) in decide.STAGES.items() for test, (starts, arms) in tests.items()
            for arm in (base, *arms) if arm not in LEFT_AFTER_SMOKE for n in range(1, starts + 1)} | {f"{arm}-smoke-1" for arm in (*decide.SMOKE, *decide.ANE_SMOKE)}
    assert want <= have

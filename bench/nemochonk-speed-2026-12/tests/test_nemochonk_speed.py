"""The configurations, the queues, the limits and the rules. No model and no rig."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import complete_draft  # noqa: E402
import iterate  # noqa: E402

K32, K128 = iterate.K32, iterate.K128


def arm(*args, **env):
    return subprocess.run(["/bin/bash", str(SCRIPTS / "run-arm.sh"), *map(str, args)], capture_output=True, text=True, env={**os.environ, **env})


def server(config, **env):
    done = arm(config, "speed", K128, "i1s1", "--print", **env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["server"]


def changed(config):
    """The words of the server command that are not in the base, and those that only the base has."""
    base, cand = server("base"), server(config)
    return [w for w in cand if w not in base], [w for w in base if w not in cand]


# --- run-arm.sh ---

def test_the_base_is_the_recorded_configuration_of_splash():
    words = server("base", SPLASH_REASONING_EFFORT="low")
    recorded = [json.loads(line) for line in (iterate.REPO / "bench/nemochonk-splash193-2026-12/results/runs.jsonl").read_text().splitlines()]
    want = next(r["server_command"] for r in recorded if r["name"] == f"splash-speed-{K128}-b1")
    want = want.split() if isinstance(want, str) else want
    assert [w.split("/")[-1] for w in words] == [w.split("/")[-1] for w in want]


@pytest.mark.parametrize("config,new", [("v13", "8375e95cf68cea0799bb400d3aa26ba2b9715842"), ("v12", "4afc550a34ad3ccc8af2ae3c1f937b8ce724abbf")])
def test_a_draft_changes_only_the_draft(config, new):
    added, removed = changed(config)
    assert len(added) == len(removed) == 1 and added[0].endswith(f"nemochonk-speed-2026-12/NemoChonk-Nano-95B-A7B-DFlash2-{config}-{new}")


@pytest.mark.parametrize("name", ["v13", "v12"])
def test_a_completed_draft_keeps_every_field_of_the_author(tmp_path, name):
    source = {f: f"tlwu {f}" for f in complete_draft.FIELDS}
    author = {"hidden_size": 3072, "dflash_config": {"arch": "X"}}
    for (repo, revision), config in ((complete_draft.SOURCE, {**source, "hidden_size": 1, "other": 1}), (complete_draft.DRAFTS[name], author)):
        folder = complete_draft.snapshot(tmp_path / "hub", repo, revision)
        folder.mkdir(parents=True)
        (folder / "config.json").write_text(json.dumps(config))
        (folder / "model.safetensors").write_text(repo)
    for _ in (1, 2):  # a second run changes nothing
        made = complete_draft.make(name, tmp_path / "hub", tmp_path / "out")
    assert json.loads((made / "config.json").read_text()) == {**author, **source}
    assert json.loads((folder / "config.json").read_text()) == author
    assert (made / "model.safetensors").read_text() == complete_draft.DRAFTS[name][0]
    assert server(name)[server(name).index("--draft-model") + 1].endswith(made.name)


def test_a_field_of_the_author_is_never_replaced():
    with pytest.raises(ValueError, match="attention_bias"):
        complete_draft.completed({"attention_bias": True}, {f: 0 for f in complete_draft.FIELDS})


def test_a_pack_a_format_and_a_version_change_only_themselves():
    added, removed = changed("gsq")
    assert len(added) == len(removed) == 2 and added[1].endswith("GSQ-RCO-IQ3_XXS.gguf")
    assert changed("kv16") == (["--kv-format", "bf16"], []) and changed("st16") == (["--state-format", "bf16"], [])
    assert changed("s1.9.4")[0][0].endswith("splash-v1.9.4/bin/splash") and len(changed("s1.9.4")[0]) == 1


@pytest.mark.parametrize("args", [("nope", "speed", K128, "i1s1"), ("gsq_v13", "speed", K128, "i1s1"), ("v13_v12", "speed", K128, "i1s1"),
                                  ("base", "nope", K128, "i1s1"), ("base", "speed", "128k", "i1s1"), ("base", "speed", K128, "1"), ("base",)])
def test_usage(args):
    assert arm(*args).returncode == 64


# --- The state of a campaign ---

@pytest.fixture
def root(tmp_path):
    for name in ("results", "logs", "scripts"):
        (tmp_path / name).mkdir()
    iterate.save(tmp_path / "results/refused.json", {"refused": []})
    return tmp_path


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def run(root, step, wanted, speeds, now=None):
    """Write the records of every line of a queue file. speeds: {configuration: speed over the base}. Every start has 1% of noise."""
    for line in (root / f"scripts/queue-{step}.txt").read_text().splitlines():
        if line.startswith("#"):
            continue
        config, probe, context, start = line.split()[4:]
        fast, noise = speeds.get(config, 1.0), 1 + (int(start[-1]) - 2) / 100
        if probe == "speed":
            rows = [{"scenario": s, "finish_reason": "stop", "error": None, "correct": True, "cache_hit_ratio": 0.0 if s == "cold" else 0.99,
                     "ttft_ms": 108000 if s == "cold" else 1100 * noise / fast, "decode_tps": 106 * fast / noise, "prompt_tokens": 30000}
                    for s in ("cold", "identical", "append", "tool_turn")]
        else:
            rows = [{"record_type": "decode", "context": c, "task": f"t{t}", "error": None, "completion_tokens": 1001,
                     "decode_s": 1000 / (80 + t) / fast} for c in (K32, K128) for _ in (0, 1) for t in range(8)]
        write(iterate.record(root, config, probe, int(context), start), rows)


def cycle(root, speeds, splash=None, now=0.0):
    code = iterate.next_step(root, splash, now)
    if code:
        return code
    run(root, f"i{json.loads((root / 'results/pending.json').read_text())['n']}", None, speeds)
    return iterate.decide(root, now)


def history(root):
    return [(i["candidate"], i["best"], i["new_best"]) for i in iterate.load(root / "results/iterations.json", [])]


def test_three_losses_in_a_row_stop_the_campaign(root, capsys):
    codes = [cycle(root, {}) for _ in range(4)]
    assert codes == [0, 0, 0, 3] and [h[0] for h in history(root)] == ["v13", "v12", "gsq"]
    assert "3 iterations in a row" in capsys.readouterr().out
    assert iterate.final_queue(root) == 0 and not (root / "scripts/queue-final.txt").exists()
    assert iterate.final(root) == 0 and "keep the default" in (root / "results/comparison.md").read_text()


def test_the_next_iteration_starts_from_the_best_one(root):
    speeds = {"v13": 1.10, "v12": 1.05, "v13_gsq": 1.16, "v13_gsq_kv16": 1.16, "v13_gsq_st16": 1.17, "v12_gsq": 1.12}
    while cycle(root, speeds) == 0:
        pass
    assert history(root)[:5] == [("v13", "base", True), ("v12", "v13", False), ("v13_gsq", "v13", True),
                                 ("v13_gsq_kv16", "v13_gsq", False), ("v13_gsq_st16", "v13_gsq", False)]
    assert history(root)[5:] == [("v12_gsq", "v13_gsq", False)]
    iterate.final_queue(root)
    run(root, "final", None, speeds)
    assert iterate.final(root) == 0
    result = json.loads((root / "results/comparison.json").read_text())
    assert result["outcome"] == "propose for the slot" and result["best"] == "v13_gsq" and result["quality_test"]


def test_a_gain_of_4_percent_is_a_new_best_but_not_a_new_slot(root):
    speeds = {"v13": 1.045}
    while cycle(root, speeds) == 0:
        pass
    assert history(root)[0] == ("v13", "base", True)
    iterate.final_queue(root)
    run(root, "final", None, speeds)
    iterate.final(root)
    result = json.loads((root / "results/comparison.json").read_text())
    assert result["outcome"] == "keep the default" and not result["quality_test"]


def test_a_newer_splash_goes_first_and_a_refused_one_never(root):
    iterate.save(root / "results/refused.json", {"refused": ["v13"]})
    cycle(root, {"s1.9.4": 1.1}, splash="1.9.4")
    cycle(root, {"s1.9.4": 1.1}, splash="1.9.4")
    assert [h[0] for h in history(root)] == ["s1.9.4", "s1.9.4_v12"]


def test_eight_iterations_are_the_maximum(root):
    iterations = [{"new_best": i % 2 == 0} for i in range(8)]
    assert iterate.stop_reason(iterations, ["x"], 1.0) == "8 iterations"
    assert iterate.stop_reason(iterations[:7], ["x"], 1.0) is None
    assert iterate.stop_reason(iterations[:7], [], 1.0) == "no candidate is left"


def test_the_time_limit_keeps_the_confirmation(root):
    write(root / "results/runs.jsonl", [{"wall_start": 1000.0}, {"wall_start": 9000.0}])
    assert iterate.hours(root, 1000 + 5.7 * 3600) == pytest.approx(5.7)
    assert iterate.next_step(root, None, 1000 + 5.8 * 3600) == 3
    assert iterate.next_step(root, None, 1000 + 5.7 * 3600) == 0


def test_a_pause_of_a_person_does_not_count(root):
    write(root / "results/runs.jsonl", [{"wall_start": 1000.0}])
    iterate.save(root / "logs/state.json", {"pauses": [{"requested": 1, "started": 2000, "ended": 5600}, {"requested": 1, "started": 8200, "ended": None}]})
    assert iterate.hours(root, 8200 + 3600) == pytest.approx(1.0)


def test_a_missing_or_bad_start_is_never_a_verdict(root, capsys):
    iterate.next_step(root, None, 0.0)
    assert iterate.main(["decide", "--campaign", str(root)]) == 65
    run(root, "i1", None, {})
    path = iterate.record(root, "v13", "speed", K128, "i1s1")
    path.write_text(path.read_text().replace('"correct": true', '"correct": false'))
    assert iterate.main(["decide", "--campaign", str(root)]) == 65 and "wrong keys" in capsys.readouterr().err
    assert (root / "results/pending.json").exists() and iterate.main(["next", "--campaign", str(root)]) == 0
    assert iterate.main(["drop", "--campaign", str(root)]) == 65
    assert iterate.main(["drop", "--reason", "crash at 128K", "--campaign", str(root)]) == 0
    iterate.next_step(root, None, 0.0)
    assert json.loads((root / "results/pending.json").read_text())["candidate"] == "v12" and history(root) == []


def test_smoke(root):
    assert iterate.smoke(root) == 1
    for config in ("base", "v12", "gsq"):
        path = iterate.record(root, config, "speed", K32, "i0s1")
        write(path, [{"scenario": s, "finish_reason": "stop", "error": None, "correct": True, "prompt_tokens": 30000,
                      "cache_hit_ratio": 0.0 if s == "cold" else 0.99} for s in ("cold", "identical", "append", "tool_turn")])
        accepted = 0 if config == "gsq" else 60
        write(root / f"logs/{path.stem}-status.jsonl",
              [{"status": {"metrics": {"decode_output_tokens": 100, "accepted_draft_tokens": accepted, "decode_wall_ms": 900}}}])
    assert iterate.smoke(root) == 0
    assert json.loads((root / "results/refused.json").read_text())["refused"] == ["v13", "gsq", "kv16", "st16"]


def test_every_line_of_a_queue_is_a_run(root):
    iterate.next_step(root, None, 0.0)
    lines = (root / "scripts/queue-i1.txt").read_text().splitlines() + (SCRIPTS / "queue-smoke.txt").read_text().splitlines()
    names = []
    for line in lines:
        if not line.startswith("#"):
            phase, step, command = line.split(None, 2)
            done = subprocess.run(["/bin/bash", "-c", f"{command} --print"], cwd=SCRIPTS.parent, capture_output=True, text=True)
            assert done.returncode == 0, done.stderr
            names.append(json.loads(done.stdout)["name"])
    assert names[:6] == [f"{c}-speed-{K128}-i1s{s}" for c, s in (("base", 1), ("v13", 1), ("v13", 2), ("base", 2))] + [
        f"{c}-decode-{K128}-i1s1" for c in ("base", "v13")]
    assert names[6:] == [f"{c}-speed-{K32}-i0s1" for c in ("base", *iterate.CHANGES)]


def test_the_recorded_driver_and_the_recorded_ratio_of_the_texts():
    for context, names in iterate.DRIVER_FILES.items():
        assert all(5.0 < iterate.stats.turn(iterate.stats.read([iterate.DRIVER / n]))["t_turno_s"] < 5.6 for n in names)
    old = iterate.REPO / "bench/nemochonk-splash193-2026-12/results"
    sides = [[old / f"{e}-decode-{K128}-b{n}.jsonl" for n in (1, 2)] for e in ("omlx", "splash")]
    assert iterate.speed.compare_texts(*sides, K128)["ratio"] == pytest.approx([1.041, 0.991, 1.096], abs=0.001)

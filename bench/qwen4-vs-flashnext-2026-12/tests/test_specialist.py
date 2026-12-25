"""Tests of the specialist-task tools (specialist, page_check, blind_pairs, vision_fixtures, vision_probe).

None of them needs Chrome or opencode.
"""
import http.server
import json
import os
import threading
from pathlib import Path

import pytest

import blind_pairs
import page_check
import specialist
import vision_fixtures
import vision_probe
from qf_helpers import HERE, run_script

TASKS = ["gear-city", "horse", "rubik", "rafflesia", "gandalf-lion"]
RUBRIC_KINDS = {"selector", "text", "canvas", "no-external"}


@pytest.mark.parametrize("name", TASKS)
def test_tasks_have_prompt_file_rubric(name):
    spec = specialist.parse_task(HERE / "tasks" / f"{name}.md")
    assert len(spec["prompt"]) > 40
    assert spec["file"] in ("index.html", "out.svg")
    assert 4 <= len(spec["rubric"]) <= 6
    assert {k for k, _ in spec["rubric"]} <= RUBRIC_KINDS


def test_task_prompts_quote_the_note():
    note = (HERE.parent.parent / "research" / "qwen4-35b-community-20261209.md").read_text()
    for name in TASKS:
        prompt = specialist.parse_task(HERE / "tasks" / f"{name}.md")["prompt"]
        assert prompt in note, name


@pytest.mark.mac
def test_specialist_print(tmp_path):
    env = {"BASE_URL": "http://rig.local:8585/v1", "MODEL_ID": "qwen4-test"}
    out = run_script("specialist.py", "--pack", "q8", "--task", "rubik", "--rep", "2", "--logs", str(tmp_path),
                     "--out", str(tmp_path / "res"), "--print", extra_env=env)
    assert out.returncode == 0, out.stderr
    info = json.loads(out.stdout)
    argv = info["argv"]
    prompt = specialist.parse_task(HERE / "tasks" / "rubik.md")["prompt"]
    assert any(prompt in a for a in argv)
    assert "index.html" in info["prompt"]
    assert "opencode" in argv and "run" in argv
    assert "rig/qwen4-test" in argv
    if Path("/usr/bin/sandbox-exec").exists() and os.environ.get("HARNESS_SANDBOX") != "0":
        assert argv[0].endswith("sandbox-exec")
    assert info["file"] == "index.html"


@pytest.mark.mac
def test_specialist_print_svgbench(tmp_path):
    env = {"BASE_URL": "http://rig.local:8585", "MODEL_ID": "m"}
    out = run_script("specialist.py", "--pack", "k2", "--svgbench", "cow-plowing", "--rep", "1",
                     "--logs", str(tmp_path), "--print", extra_env=env)
    assert out.returncode == 0, out.stderr
    info = json.loads(out.stdout)
    assert "plowing a field" in info["prompt"] and "out.svg" in info["prompt"]


def test_svgbench_model_dir_name():
    assert specialist.model_dir_name("k2") == "qwen38-flashnext-k2k-178"
    assert specialist.model_dir_name("q8", "q8h") == "qwen4-35b-q8h-178"
    assert specialist.model_dir_name("q4", "q4k") == "qwen4-35b-q4k-178"
    assert specialist.svg_artifact_name("cow-plowing", 1) == "cow-plowing.svg"
    assert specialist.svg_artifact_name("cow-plowing", 3) == "cow-plowing-v3.svg"


def test_page_check_rubric_static():
    html = ('<html><body><canvas id="c"></canvas><button class="go">Scramble</button>'
            '<script src="https://cdn.example.com/three.js"></script></body></html>')
    res = page_check.check_rubric(html, [("canvas", "true"), ("selector", "button.go"), ("selector", "svg, canvas#c"),
                                         ("text", "scramble"), ("text", "Solve"), ("no-external", "true")])
    assert [r["result"] for r in res] == ["pass", "pass", "pass", "pass", "fail", "fail"]
    clean = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/><a href="https://x.org">x</a></svg>'
    assert page_check.check_rubric(clean, [("no-external", "true"), ("selector", "path")])[0]["result"] == "pass"


def test_page_check_static_cli(tmp_path):
    page = tmp_path / "index.html"
    page.write_text("<canvas></canvas><button>Scramble</button><button>Solve</button>")
    res = run_script("page_check.py", str(page), "--rubric", str(HERE / "tasks" / "rubik.md"),
                     "--out", str(tmp_path / "o"), "--static")
    assert res.returncode == 0, res.stderr
    check = json.loads((tmp_path / "o" / "check.json").read_text())
    assert all(r["result"] == "pass" for r in check["rubric"])
    assert check["console_errors"] == []


def test_page_check_console_errors():
    err = ('[1:2:1209/1:ERROR:CONSOLE(7)] "Uncaught ReferenceError: THREE is not defined", source: file:///x (7)\n'
           '[1:2:1209/1:INFO:CONSOLE(8)] "hello", source: file:///x (8)\n')
    assert len(page_check.console_errors(err)) == 1


def _make_arm(root: Path, pack: str, tasks=("rubik", "horse"), reps=(1, 2)):
    for t in tasks:
        for r in reps:
            d = root / t / f"{pack}-r{r}"
            d.mkdir(parents=True)
            (d / "frame-0.png").write_bytes(b"png-" + pack.encode())
            (d / "frame-4000.png").write_bytes(b"png4-" + pack.encode())
            (d / "index.html").write_text(f"<html>{pack}</html>")
            (d / "record.json").write_text(json.dumps({"model_id": f"{pack}-model"}))
            (d / "check.json").write_text(json.dumps({
                "file": "index.html", "task": t, "chrome": True, "model_id": f"{pack}-model",
                "console_errors": [f'file://{d}/index.html: "boom" in {pack}-r{r}'],
                "rubric": [{"item": "canvas: true", "result": "pass"}], "frames": ["frame-0.png"]}))


def _tree_text(root: Path) -> str:
    parts = []
    for p in sorted(root.rglob("*")):
        parts.append(str(p.relative_to(root)))
        if p.is_file() and p.suffix in (".json", ".html"):
            parts.append(p.read_text())
    return "\n".join(parts)


def test_blind_pairs_deterministic_and_hidden(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    _make_arm(a, "k2k")
    _make_arm(b, "q8h")
    keys = []
    for n in (1, 2):
        key = blind_pairs.build(a, b, None, None, 1209, tmp_path / f"pairs{n}", tmp_path / f"key{n}.json")
        keys.append(key)
    assert keys[0] == keys[1]
    assert len(keys[0]) == 4
    assert json.loads((tmp_path / "key1.json").read_text()) == keys[0]
    assert {v["A"] for v in keys[0].values()} | {v["B"] for v in keys[0].values()} == {"k2k", "q8h"}
    for k in keys[0].values():
        assert {k["A"], k["B"]} == {"k2k", "q8h"} and k["task"] in ("rubik", "horse")
    # a different seed may flip some coins; over 4 pairs both orders are not guaranteed, so only check determinism
    text = _tree_text(tmp_path / "pairs1")
    for secret in ("k2k", "q8h", "-model", "boom\" in"):
        assert secret not in text, secret
    pairs = tmp_path / "pairs1"
    assert (pairs / "pair-01" / "A" / "frame-0.png").is_file() and (pairs / "pair-01" / "B" / "check.json").is_file()
    assert not list(pairs.rglob("index.html")) and not list(pairs.rglob("record.json"))
    index = json.loads((pairs / "index.json").read_text())
    assert set(index) == set(keys[0]) and set(index.values()) == {"rubik", "horse"}
    assert json.loads((pairs / "verdicts-user.json").read_text()) == {p: "" for p in index}


def test_blind_pairs_same_root_with_pack_filters(tmp_path):
    _make_arm(tmp_path / "r", "k2k", tasks=("rubik",), reps=(1,))
    _make_arm(tmp_path / "r", "q8h", tasks=("rubik",), reps=(1,))
    key = blind_pairs.build(tmp_path / "r", tmp_path / "r", "k2k", "q8h", 1209, tmp_path / "p", tmp_path / "k.json")
    assert list(key) == ["pair-01"] and {key["pair-01"]["A"], key["pair-01"]["B"]} == {"k2k", "q8h"}


def test_blind_pairs_cli(tmp_path):
    _make_arm(tmp_path / "a", "k2k", tasks=("rubik",), reps=(1,))
    _make_arm(tmp_path / "b", "q8h", tasks=("rubik",), reps=(1,))
    res = run_script("blind_pairs.py", "--a", str(tmp_path / "a"), "--b", str(tmp_path / "b"), "--seed", "1209",
                     "--out", str(tmp_path / "pairs"), "--key", str(tmp_path / "logs" / "pairs-key.json"))
    assert res.returncode == 0, res.stderr
    assert (tmp_path / "logs" / "pairs-key.json").is_file()


def test_vision_fixtures_match_truth(tmp_path):
    t1 = vision_fixtures.generate(tmp_path / "a", seed=1209, html_only=True)
    t2 = vision_fixtures.generate(tmp_path / "b", seed=1209, html_only=True)
    assert t1 == t2
    assert len(t1["receipts"]) == 6 and len(t1["sketches"]) == 2
    for r in t1["receipts"]:
        assert 3 <= len(r["items"]) <= 7
        assert round(r["total"] * 100) == sum(round(it["price"] * 100) for it in r["items"])
        page = (tmp_path / "a" / f"{r['id']}.html").read_text()
        assert r["store"] in page and r["date"] in page and f"{r['total']:.2f}" in page
        assert all(it["name"] in page for it in r["items"])
    for s in t1["sketches"]:
        page = (tmp_path / "a" / f"{s['id']}.html").read_text()
        assert all(label in page for label in s["elements"])
    assert json.loads((tmp_path / "a" / "truth.json").read_text()) == t1
    assert vision_fixtures.generate(tmp_path / "c", seed=7, html_only=True) != t1
    # --headless=new lays a page out at least 500 px wide: a narrower receipt window cuts the prices.
    assert vision_fixtures.RECEIPT_W >= 500


TRUTH_RECEIPT = {"id": "receipt-1", "store": "Blue Harbor Cafe", "date": "2026-03-04",
                 "items": [{"name": "Dish soap", "price": 3.5}, {"name": "Pasta 500g", "price": 1.25}],
                 "total": 4.75}


def test_vision_grading():
    good = '```json\n{"store": "blue harbor cafe", "date": "2026-03-04", "items": [{"name": "Dish soap", ' \
           '"price": "$3.50"}, {"name": "Pasta 500g", "price": 1.25}], "total": 4.75}\n```'
    g = vision_probe.grade_receipt("<think>x</think>" + good, TRUTH_RECEIPT)
    assert g["json_ok"] and g["store_ok"] and g["date_ok"] and g["total_ok"] and g["item_recall"] == 1.0
    bad = '{"store": "Other", "date": "2026-03-05", "items": [{"name": "Dish soap", "price": 3.6}], "total": 4.76}'
    g = vision_probe.grade_receipt(bad, TRUTH_RECEIPT)
    assert not (g["store_ok"] or g["date_ok"] or g["total_ok"]) and g["item_recall"] == 0.0
    assert vision_probe.grade_receipt("no json here", TRUTH_RECEIPT)["json_ok"] is False

    truth = {"id": "sketch-1", "elements": ["Header", "Search", "Card", "Card", "Footer"]}
    page = "<html><header>Header</header><input placeholder='search'><div>Card</div><footer>Footer</footer></html>"
    g = vision_probe.grade_sketch(page, truth)
    assert g["labels_found"] == 4 and g["missing"] == ["card"] and abs(g["label_recall"] - 0.8) < 1e-9


class _FakeServer(http.server.BaseHTTPRequestHandler):
    seen = []
    replies = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).seen.append((self.path, body))
        text = type(self).replies.pop(0)
        out = json.dumps({"choices": [{"message": {"content": text}}], "usage": {"completion_tokens": 9}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


def test_vision_probe_http_path(tmp_path):
    fx = tmp_path / "fx"
    truth = vision_fixtures.generate(fx, html_only=True)
    for r in truth["receipts"]:
        (fx / r["image"]).write_bytes(b"\x89PNG-fake")
    for s in truth["sketches"]:
        (fx / s["image"]).write_bytes(b"\x89PNG-fake")
    _FakeServer.seen, _FakeServer.replies = [], []
    for i, r in enumerate(truth["receipts"]):
        reply = json.dumps({"store": r["store"], "date": r["date"], "items": r["items"],
                            "total": r["total"] if i else r["total"] + 1})
        _FakeServer.replies.append(reply)
    for s in truth["sketches"]:
        _FakeServer.replies.append("<html>" + " ".join(s["elements"]) + "</html>")
    srv = http.server.HTTPServer(("127.0.0.1", 0), _FakeServer)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        res = run_script("vision_probe.py", "--base-url", f"http://127.0.0.1:{srv.server_port}/v1", "--model", "m",
                         "--fixtures", str(fx), "--out", str(tmp_path / "out" / "probe.json"))
    finally:
        srv.shutdown()
    assert res.returncode == 0, res.stderr
    report = json.loads((tmp_path / "out" / "probe.json").read_text())
    assert report["summary"]["receipts_total_ok"] == 5 and report["summary"]["receipts_item_recall"] == 1.0
    assert report["summary"]["sketches_label_recall"] == 1.0 and report["summary"]["errors"] == 0
    assert len(_FakeServer.seen) == 8
    path, body = _FakeServer.seen[0]
    assert path == "/v1/chat/completions" and body["model"] == "m"
    assert body["max_tokens"] == 131072
    assert not [k for k in ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "frequency_penalty",
                            "repetition_penalty", "reasoning_effort", "reasoning") if k in body]
    part = body["messages"][0]["content"][1]
    assert part["type"] == "image_url" and part["image_url"]["url"].startswith("data:image/png;base64,")


def test_produced_symlink_is_refused(tmp_path):
    import specialist
    repo = tmp_path / "repo"; repo.mkdir()
    secret = tmp_path / "secret.txt"; secret.write_text("<svg>x</svg>")
    (repo / "out.svg").symlink_to(secret)
    assert specialist._file_ok(repo / "out.svg", "out.svg", repo) is False
    (repo / "real.svg").write_text("<svg>ok</svg>")
    assert specialist._file_ok(repo / "real.svg", "real.svg", repo) is True


def test_page_check_keeps_chrome_sandbox():
    import page_check
    assert "--disable-gpu-sandbox" not in page_check.BASE_FLAGS


def test_auto_outcomes_ties_and_walls(tmp_path):
    """auto_outcomes.py: a tie when both arms agree, the right arm otherwise; walls are medians over tasks/items."""
    import importlib.util, json as _json
    spec = importlib.util.spec_from_file_location("auto_outcomes", HERE / "scripts" / "auto_outcomes.py")
    ao = importlib.util.module_from_spec(spec); spec.loader.exec_module(ao)
    lc = tmp_path / "longctx"; lc.mkdir()
    def w(name, kind, oks, el):
        lc.joinpath(name).write_text("\n".join(_json.dumps({"record_type": kind, "id": f"q{i}", "correct": ok,
                                                             "elapsed_s": el}) for i, ok in enumerate(oks)))
    for arm, oks, el in (("chosen", [True, True], 1.0), ("k2", [True, False], 2.0)):
        w(f"ferry-{arm}-262144.jsonl", "ferry", oks, el); w(f"ferry-{arm}-393216.jsonl", "ferry", oks, el)
        w(f"repo-qa-{arm}.jsonl", "repo_qa", oks, el)
    vis = tmp_path / "vision"; vis.mkdir()
    for arm, total_ok, wall in (("chosen", True, 1.0), ("k2", True, 3.0)):
        vis.joinpath(f"{arm}.jsonl").write_text(_json.dumps({"results": [
            {"id": "receipt-1", "kind": "receipt", "total_ok": total_ok, "wall_s": wall},
            {"id": "sketch-1", "kind": "sketch", "label_recall": 1.0, "wall_s": wall}]}))
    (tmp_path / "specialist").mkdir()
    assert ao.main(["--results", str(tmp_path)]) == 0
    out = _json.loads((tmp_path / "specialist" / "auto-outcomes.json").read_text())
    assert out["longctx"]["outcomes"] == ["tie", "chosen"] * 3
    assert out["longctx"]["wall_chosen_s"] == 2.0 and out["longctx"]["wall_base_s"] == 4.0
    assert out["vision"] == {"outcomes": ["tie", "tie"], "wall_chosen_s": 1.0, "wall_base_s": 3.0}

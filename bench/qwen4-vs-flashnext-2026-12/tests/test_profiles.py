"""Provider profiles, the sampling proxy, and the env knobs of the old probes (plan Task 4b)."""
import http.client
import http.server
import json
import os
import re
import subprocess
import threading
from pathlib import Path

import pytest
from qf_helpers import BENCH, FIXTURES, HERE, SCRIPTS, clean_env, rig_server, run_arm, run_script, show_arm

PROFILES = SCRIPTS / "profiles.sh"
SAMPLING_NAMES = ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "frequency_penalty",
                  "repetition_penalty")
PACKS = ("k2", "q8", "q6", "q4", "sp", "lq")
ARMS = {"k2k": "k2", "q8h": "q8", "q8x": "q8", "q6h": "q6", "sph": "sp", "lqh": "lq", "q4h": "q4"}


def fn(name, *args):
    return subprocess.run(["bash", "-c", f'. "{PROFILES}"; {name} "$@"', "x", *args], capture_output=True, text=True,
                          env=clean_env())


def defaults(out):
    return dict(re.findall(r"--sampling-default (\w+)=(\S+)", out))


def effort(out):
    return re.search(r"--reasoning-effort (\w+)", out).group(1)


@pytest.mark.parametrize("pack", PACKS)
@pytest.mark.parametrize("profile", ["geral", "agente"])
def test_every_arm_has_provider_profile(pack, profile):
    r = fn("profile_xargs", pack, profile)
    assert r.returncode == 0, r.stderr
    d = defaults(r.stdout)
    assert tuple(d) == SAMPLING_NAMES and d["top_p"] == "0.95" and d["top_k"] == "20"
    assert (d["min_p"], d["presence_penalty"], d["frequency_penalty"], d["repetition_penalty"]) == ("0", "0", "0", "1.0")
    s = fn("profile_sampling", pack, profile).stdout.strip()
    assert s == (f"--temperature {d['temperature']} --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 "
                 "--repetition-penalty 1.0")


def test_unknown_pack_profile_or_effort_exits_64():
    for args in (("zz", "geral"), ("q8", "fast"), ("q8", "geral", "low"), ("q8", "geral", "max")):
        assert fn("profile_xargs", *args).returncode == 64
    assert fn("profile_sampling", "zz", "geral").returncode == 64
    assert subprocess.run(["bash", str(PROFILES), "profile_xargs", "zz", "geral"], capture_output=True).returncode == 64


def test_sparkle_agent_profile_is_06():
    assert defaults(fn("profile_xargs", "sp", "geral").stdout)["temperature"] == "1.0"
    assert defaults(fn("profile_xargs", "sp", "agente").stdout)["temperature"] == "0.6"
    assert "--temperature 0.6 " in fn("profile_sampling", "sp", "agente").stdout


def test_leanqwen_is_06_in_both_profiles():
    for profile in ("geral", "agente"):
        assert defaults(fn("profile_xargs", "lq", profile).stdout)["temperature"] == "0.6"


def test_other_packs_are_10_in_both_profiles():
    for pack in ("k2", "q8", "q6", "q4"):
        for profile in ("geral", "agente"):
            assert defaults(fn("profile_xargs", pack, profile).stdout)["temperature"] == "1.0"


def test_k2_xhigh_qwen4_high():
    assert effort(fn("profile_xargs", "k2", "geral").stdout) == "xhigh"
    for pack in ("q8", "q6", "q4", "sp", "lq"):
        assert effort(fn("profile_xargs", pack, "geral").stdout) == "high"
    assert effort(fn("profile_xargs", "q8", "geral", "xhigh").stdout) == "xhigh"
    assert effort(fn("profile_xargs", "k2", "agente", "high").stdout) == "high"


def test_profile_flags_exist_in_the_splash_help():
    help_text = (FIXTURES / "splash-178-help.txt").read_text()
    assert "--sampling-default NAME=VALUE" in help_text and "--reasoning-effort EFFORT" in help_text
    for name in SAMPLING_NAMES:
        assert name in help_text


# --- run-arm.sh: every campaign arm carries its profile ---

EXPECT_T = {("k2k", "geral"): "1.0", ("q8h", "geral"): "1.0", ("q8x", "geral"): "1.0", ("q6h", "geral"): "1.0",
            ("q4h", "geral"): "1.0", ("sph", "geral"): "1.0", ("sph", "agente"): "0.6", ("lqh", "geral"): "0.6",
            ("lqh", "agente"): "0.6", ("k2k", "agente"): "1.0", ("q8h", "agente"): "1.0"}


@pytest.mark.parametrize("arm,profile", sorted(EXPECT_T))
def test_arm_shows_sampling_default_temperature(arm, profile):
    out = show_arm(arm, extra_env={"PROFILE": profile})
    assert f"--sampling-default temperature={EXPECT_T[(arm, profile)]} " in out
    for name in SAMPLING_NAMES:
        assert f"--sampling-default {name}=" in out


def test_arm_default_profile_is_geral():
    assert "--sampling-default temperature=1.0 " in show_arm("sph")


@pytest.mark.parametrize("arm", ARMS)
def test_every_campaign_arm_shows_the_profile_of_its_pack(arm):
    out = show_arm(arm)
    want = fn("profile_xargs", ARMS[arm], "geral", "xhigh" if arm in ("k2k", "q8x") else "high").stdout.strip()
    assert want in out.replace("\n", " ")


def test_arm_agente_adds_a_revision_suffix():
    assert "-ehigh-pagente" in show_arm("sph", extra_env={"PROFILE": "agente"})
    assert "-pagente" not in show_arm("sph")


def test_arm_unknown_profile_exits_64():
    assert run_arm("q8h", extra_env={"PROFILE": "fast"}).returncode == 64


def test_arm_exports_sampling_for_the_old_probes(tmp_path):
    stub = tmp_path / "rc.sh"
    stub.write_text('echo "TS=$TOOLCALL_SAMPLING"; echo "AB=$AB_T1_SAMPLING"\n')
    for profile, temp in (("geral", "1.0"), ("agente", "0.6")):
        out = run_script("run-arm.sh", "sph", "1", extra_env={"QF_RC": str(stub), "PROFILE": profile,
                                                              "TOOLCALL_SAMPLING": "x"}).stdout
        want = f"--temperature {temp} --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0"
        assert f"TS={want}\n" in out and f"AB={want}\n" in out


def test_serve_vision_uses_the_profile():
    out = run_script("serve-vision.sh", "q8", "--print").stdout
    assert fn("profile_xargs", "q8", "geral").stdout.strip() in out


# --- sampling_proxy.py ---

class Upstream:
    """A fake Splash: keeps the bodies it got; /v1/chat/completions answers with a two-chunk stream."""

    def __init__(self):
        self.bodies = []
        self.release = threading.Event()
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                outer.bodies.append(body)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b"data: one\n\n")
                self.wfile.flush()
                outer.release.wait(10)
                self.wfile.write(b"data: two\n\n")

            def do_GET(self):
                payload = b'{"ok": true}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.release.set()
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture()
def proxy(tmp_path):
    import sampling_proxy
    up = Upstream()
    log = tmp_path / "proxy.jsonl"
    srv = sampling_proxy.make_server("127.0.0.1", 0, f"http://127.0.0.1:{up.port}", log)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield up, srv.server_address[1], log
    srv.shutdown()
    srv.server_close()
    up.close()


def post(port, path, body, release=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
    resp = conn.getresponse()
    if release is not None:
        release.set()
    data = resp.read()
    conn.close()
    return resp.status, data


SENT = {"model": "m", "messages": [{"role": "user", "content": "hi"}], "temperature": 0.2, "top_p": 0.5, "top_k": 5,
        "min_p": 0.1, "presence_penalty": 1.5, "frequency_penalty": 1, "repetition_penalty": 1.1, "max_tokens": 777}


@pytest.mark.parametrize("path", ["/v1/chat/completions", "/v1/messages", "/v1/responses"])
def test_proxy_strips_sampling(proxy, path):
    up, port, log = proxy
    up.release.set()
    status, data = post(port, path, dict(SENT))
    assert status == 200 and data == b"data: one\n\ndata: two\n\n"
    got = json.loads(up.bodies[-1])
    assert not [k for k in SAMPLING_NAMES if k in got]
    assert got["model"] == "m" and got["max_tokens"] == 777 and got["messages"] == SENT["messages"]


def test_proxy_logs_stripped_fields(proxy):
    up, port, log = proxy
    up.release.set()
    post(port, "/v1/chat/completions", dict(SENT))
    body = {"model": "m", "max_completion_tokens": 55, "messages": [
        {"role": "user", "content": "q"}, {"role": "assistant", "content": "a", "reasoning_content": "because"}]}
    post(port, "/v1/chat/completions", body)
    anthropic = {"model": "m", "max_tokens": 9, "temperature": 1, "messages": [
        {"role": "assistant", "content": [{"type": "thinking", "thinking": "t"}, {"type": "text", "text": "x"}]}]}
    post(port, "/v1/messages?beta=true", anthropic)
    recs = [json.loads(line) for line in log.read_text().splitlines()]
    assert [r["path"] for r in recs] == ["/v1/chat/completions"] * 2 + ["/v1/messages"]
    assert recs[0]["stripped"] == {k: SENT[k] for k in SAMPLING_NAMES} and recs[0]["max_tokens"] == 777
    assert recs[0]["reasoning_back"] is False and isinstance(recs[0]["t"], float)
    assert recs[1]["stripped"] == {} and recs[1]["max_tokens"] == 55 and recs[1]["reasoning_back"] is True
    assert recs[2]["stripped"] == {"temperature": 1} and recs[2]["reasoning_back"] is True


def test_proxy_reasoning_back_variants():
    import sampling_proxy as sp
    assert not sp.reasoning_back({"messages": [{"role": "assistant", "content": "x"}]})
    assert sp.reasoning_back({"messages": [{"role": "assistant", "reasoning": "r"}]})
    assert sp.reasoning_back({"input": [{"type": "reasoning", "summary": []}]})
    assert not sp.reasoning_back({"messages": [{"role": "user", "reasoning_content": "r"}]})


def test_proxy_streams_unchanged(proxy):
    up, port, log = proxy
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    conn.request("POST", "/v1/chat/completions", json.dumps({"model": "m"}), {"Content-Type": "application/json"})
    resp = conn.getresponse()
    first = resp.read1(100)  # arrives while the upstream still waits for the release
    assert first == b"data: one\n\n" and not up.release.is_set()
    up.release.set()
    assert resp.read() == b"data: two\n\n"
    conn.close()


def test_proxy_forwards_other_requests_untouched(proxy):
    up, port, log = proxy
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request("GET", "/v1/models")
    resp = conn.getresponse()
    assert resp.status == 200 and resp.read() == b'{"ok": true}'
    up.release.set()
    post(port, "/v1/embeddings", {"temperature": 3})
    assert json.loads(up.bodies[-1]) == {"temperature": 3} and not log.exists()


# --- old probes: env knobs, defaults unchanged ---

TOOLCALL = BENCH / "stack-updates-2026-10" / "scripts" / "toolcall-probe.sh"


def toolcall_print(extra_env=None, *args):
    r = subprocess.run(["bash", str(TOOLCALL), "w1z", "--sessions", "2", "--suffix", "x", *args, "--print"],
                       capture_output=True, text=True, env=clean_env(extra_env))
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_toolcall_probe_env_defaults_unchanged():
    # today's output of `toolcall-probe.sh w1z --sessions 2 --suffix x --print`, paths made portable
    want = (FIXTURES / "toolcall-probe-w1z-print.txt").read_text()
    want = want.replace("@BENCH@", str(BENCH)).replace("@HOME@", os.path.expanduser("~"))
    assert toolcall_print() == want


def test_toolcall_probe_env_overrides():
    out = toolcall_print({"TOOLCALL_CTX": "262144", "TOOLCALL_PROFILES": "0",
                          "TOOLCALL_SAMPLING": "--temperature 0.6 --top-p 0.95 --top-k 20 --min-p 0"})
    assert "--temperature 0.6 --top-p 0.95 --top-k 20 --min-p 0 --reasoning-effort" in out
    assert "--temperature 1.0" not in out
    assert "w1z-fp0-x.jsonl" in out and "fp1" not in out and out.count("tool_loop.py") == 1
    assert "w1z-262144-t1.0-toolcall-x.jsonl" in out and " 262144 " in out and "65536" not in out
    assert toolcall_print({"TOOLCALL_PROFILES": "1 0"}).index("fp1") < toolcall_print({"TOOLCALL_PROFILES": "1 0"}).index("fp0")
    r = subprocess.run(["bash", str(TOOLCALL), "w1z", "--print"], capture_output=True, text=True,
                       env=clean_env({"TOOLCALL_PROFILES": "2"}))
    assert r.returncode == 64


def test_tool_loop_accepts_the_profile_flags():
    sys_path = str(BENCH / "qwen3.8-prefix-cache" / "scripts")
    code = ("import sys; sys.path.insert(0, %r); import tool_loop as t; a = t.build_parser().parse_args(["
            "'--base-url','u','--model','m','--runtime','r','--runtime-revision','v','--model-revision','w',"
            "'--arm','a','--session-id','s','--output','o','--min-p','0','--presence-penalty','0',"
            "'--repetition-penalty','1.0']); c = t.sampling_controls_from_args(a); "
            "print(c['min_p'], c['presence_penalty'], c['repetition_penalty'])" % sys_path)
    r = subprocess.run(["python3", "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["0.0", "0.0", "1.0"]


def ab_flags(extra_env=None):
    battery = BENCH / "swift15-flashnext-2026-10" / "scripts" / "ab-battery.sh"
    r = subprocess.run(["bash", "-c", f'. "{battery}" --lib; profile_flags t1'], capture_output=True, text=True,
                       env=clean_env(extra_env))
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_ab_battery_t1_override():
    default = "--temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0"
    assert ab_flags() == default
    assert ab_flags({"AB_T1_SAMPLING": "--temperature 0.6"}) == "--temperature 0.6"


# --- harness.py env overrides ---

def test_harness_env_overrides(tmp_path, monkeypatch):
    import harness
    from harness import Target, command
    t = Target("mac-studio", 8585, "m")
    for var in ("HARNESS_CONTEXT", "HARNESS_MAX_OUTPUT", "HARNESS_EFFORT"):
        monkeypatch.delenv(var, raising=False)
    c = command("claude", "x", tmp_path, tmp_path / "h", t)
    assert (harness.context(), harness.max_output(), harness.effort()) == (131072, 32768, "xhigh")
    assert c.env["CLAUDE_CODE_MAX_CONTEXT_TOKENS"] == "131072" and c.env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == "32768"
    monkeypatch.setenv("HARNESS_CONTEXT", "262144")
    monkeypatch.setenv("HARNESS_MAX_OUTPUT", "131072")
    monkeypatch.setenv("HARNESS_EFFORT", "high")
    c = command("claude", "x", tmp_path, tmp_path / "h", t)
    assert c.env["CLAUDE_CODE_MAX_CONTEXT_TOKENS"] == "262144" and c.env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == "131072"
    assert c.env["CLAUDE_CODE_EFFORT_LEVEL"] == "high"
    cfg = json.loads(command("opencode", "x", tmp_path, tmp_path / "h", t).env["OPENCODE_CONFIG_CONTENT"])
    model = cfg["provider"]["rig"]["models"]["m"]
    assert model["limit"] == {"context": 262144, "output": 131072} and model["variants"] == {"high": {"reasoningEffort": "high"}}
    assert "high" in command("pi", "x", tmp_path, tmp_path / "h", t).argv


# --- rig-server.sh ---

def test_rig_server_profile_and_proxy_print():
    env = {"RIG_SPLASH_TAG": "1.7.8", "RIG_PROFILES_SH": str(PROFILES), "RIG_PROFILE": "agente",
           "RIG_SAMPLING_PROXY": "8586"}
    out = rig_server("start", "sp", "--print", extra_env=env).stdout
    assert "--reasoning-effort high --sampling-default temperature=0.6 " in out and "FLASHNEXT_SPLASH_REVX='-ehigh-pagente'" in out
    assert "sampling_proxy.py --listen 8586 --upstream http://127.0.0.1:8585 --log " in out
    k2 = rig_server("start", "k2", "--print", extra_env=env).stdout
    assert "--reasoning-effort xhigh" in k2 and "-exhigh-pagente" in k2
    geral = rig_server("start", "lq", "--print", extra_env={**env, "RIG_PROFILE": "geral", "RIG_SAMPLING_PROXY": ""}).stdout
    assert "temperature=0.6" in geral and "sampling_proxy" not in geral and "-pagente" not in geral
    assert rig_server("start", "z4", "--print", extra_env={**env, "RIG_SPLASH_TAG": "1.6.1"}).returncode == 64
    assert rig_server("start", "q8", "--print", extra_env={**env, "RIG_PROFILE": "nope"}).returncode == 64


def test_rig_server_ctx():
    # The matrix of stage E boots at 262144 (plan section 4); the default stays 131072.
    env = {"RIG_SPLASH_TAG": "1.7.8"}
    assert " rc2 131072 " in rig_server("start", "q8", "--print", extra_env=env).stdout
    assert " rc2 262144 " in rig_server("start", "q8", "--print", extra_env={**env, "RIG_CTX": "262144"}).stdout
    assert rig_server("start", "q8", "--print", extra_env={**env, "RIG_CTX": "big"}).returncode == 64
    matrix = [l for l in (SCRIPTS / "queue-e.txt").read_text().splitlines() if l.startswith("e matrix ")]
    assert len(matrix) == 1 and "RIG_CTX=262144 " in matrix[0]
    assert '--out "$CAMPAIGN/results/matrix" --logs "$CAMPAIGN/logs/matrix"' in matrix[0]


def test_rig_server_boot_log_is_timestamped_and_stop_can_skip_the_user_server():
    text = (BENCH / "harness-delivery-2026-11" / "scripts" / "rig-server.sh").read_text()
    assert 'BOOT="$LOGS/server-$pack-$ts.log"' in text and 'echo "BOOT_LOG=$BOOT"' in text
    assert 'RIG_NO_USER_RESTART' in text and "server-$pack.log" not in text


# --- queue files ---

def queue(letter):
    return (SCRIPTS / f"queue-{letter}.txt").read_text()


def test_queues_use_the_new_arm_codes_and_caps():
    allq = "".join(queue(c) for c in "abcde")
    assert "q4k" not in allq and "32768" not in "".join(l for l in queue("b").splitlines() if "toolcall" in l)
    for line in (queue("a") + queue("b")).splitlines():
        if "toolcall-probe.sh" in line:
            assert "TOOLCALL_CTX=262144" in line and "TOOLCALL_PROFILES=0" in line and "--max-tokens 131072" in line
            assert 'TOOLCALL_SAMPLING="$(profile_sampling ' in line
    for line in queue("c").splitlines():
        if "run-battery.sh" in line:
            for need in ("TOOLBENCH_MAX_TOKENS=131072", "--ctx 262144", "AB_T1_SAMPLING=", "--profiles t1"):
                assert need in line


def test_stage_d_and_e_lines_run_through_the_proxy_with_harness_env():
    for line in queue("d").splitlines():
        if "specialist.py" in line:
            assert "PROFILE=agente" in line and "HARNESS_CONTEXT=262144" in line and "HARNESS_MAX_OUTPUT=131072" in line
            assert "with-proxy.sh" in line and "run-arm.sh" in line and " 262144 " in line
    long_lines = [l for l in queue("d").splitlines() if l.startswith("d long-")]
    assert len([l for l in long_lines if " 393216 " in l and "repo_qa.py" in l]) == 3
    assert len([l for l in long_lines if "ferry_probe.py" in l and "--context 262144" in l]) == 3
    matrix = [l for l in queue("e").splitlines() if l.startswith("e matrix ")][0]
    for need in ("RIG_PROFILES_SH=", "RIG_PROFILE=agente", "RIG_SAMPLING_PROXY=8586", "RIG_NO_USER_RESTART=1",
                 "HARNESS_CONTEXT=262144", "HARNESS_MAX_OUTPUT=131072"):
        assert need in matrix
    assert "kill -INT" not in matrix
    assert all("PROFILE=agente" in l and " 262144 " in l for l in queue("e").splitlines() if "run-arm.sh rc2" in l)
    assert "audit-proxy" in queue("a") and "claude opencode pi dsh" in queue("a")


def test_with_proxy_runs_the_command_through_the_proxy(tmp_path):
    up = Upstream()
    up.release.set()
    log = tmp_path / "p.jsonl"
    cmd = ("import os,json,urllib.request;"
           "u=os.environ['BASE_URL'];print(u);"
           "urllib.request.urlopen(urllib.request.Request(u+'/chat/completions',data=json.dumps({'temperature':1}).encode()))")
    r = subprocess.run(["bash", str(SCRIPTS / "with-proxy.sh"), "18586", str(log), "python3", "-c", cmd],
                       capture_output=True, text=True, env=clean_env({"BASE_URL": f"http://127.0.0.1:{up.port}/v1"}))
    up.close()
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "http://127.0.0.1:18586/v1"
    assert json.loads(log.read_text())["stripped"] == {"temperature": 1}

"""The campaigns that run next: the published list, the names, and the queues that did not start."""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "scripts/rig-live"), str(TOOLS / "bench"), str(Path(__file__).parent)]
import catalog  # noqa: E402
import reader  # noqa: E402
from rig_live_campaign import Campaign  # noqa: E402


def one(name, status="proposed", **fields):
    return {"id": name, "title": f"The long title of {name}", "status": status, "created": "2026-12-01", "waiting_for": ["user"],
            "depends_on": [], "next_step": f"Approve {name}", **fields}


LIST = {"next": ["beta", "alpha", "gone"], "campaigns": [
    one("alpha", waiting_for=["campaign", "scripts"], depends_on=["old", "tests", "beta"]), one("beta", short_title="Beta", readiness="approval"),
    one("later", created="2026-12-05"), one("early", "blocked", created="2026-11-01"), one("tests", "running", short_title="The tests"),
    one("old", "done")]}


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setattr(reader, "catalog", catalog.Catalog())


def names(following):
    return [(c["place"], c["id"]) for c in following]


def test_the_order_of_the_next_campaigns():
    reader.catalog.use(LIST)
    found = reader.catalog.following(set())
    assert names(found) == [(1, "beta"), (2, "alpha"), (None, "early"), (None, "later")]
    assert found[0] == {"id": "beta", "title": "The long title of beta", "name": "Beta", "place": 1, "waiting_for": ["user"], "after": [],
                        "next_step": "Approve beta", "readiness": "approval"}
    assert found[1]["after"] == ["The tests", "Beta"]  # a campaign that is closed does not hold it
    assert names(reader.catalog.following({"beta"})) == [(1, "alpha"), (None, "early"), (None, "later")]


def test_no_list_yet(tmp_path):
    Campaign(tmp_path)
    assert reader.View().snapshot()["next"] is None


def test_an_older_list_without_an_order():
    reader.catalog.use({"campaigns": [one("alpha")]})
    assert names(reader.catalog.following(set())) == [(None, "alpha")]


@pytest.mark.parametrize("status, waits", [("running", False), ("done", False), ("proposed", True), (None, True)])
def test_the_rig_knows_the_status_before_the_list(tmp_path, status, waits):
    ran = Campaign(tmp_path)
    ran.edit(lambda d: d["runner"].update(ended=time.time()))
    (ran.dir / "campaign.yaml").write_text("title: Alpha\n" + (f"status: {status}\n" if status else ""))
    reader.catalog.use(LIST)
    assert ("alpha" in [c["id"] for c in reader.View().snapshot()["next"]]) is waits


def test_a_live_campaign_is_not_a_next_one(tmp_path):
    Campaign(tmp_path)
    reader.catalog.use(LIST)
    data = reader.View().snapshot()
    assert "alpha" not in [c["id"] for c in data["next"]] and data["campaigns"][0]["running"] is True


def test_the_list_comes_to_an_open_page(tmp_path):
    Campaign(tmp_path)
    view = reader.View()
    reader.catalog.use(LIST)
    kind, change = view.poll()
    assert kind == "update" and names(change["next"])[0] == (1, "beta") and view.poll() is None


def test_the_short_name_of_a_campaign(tmp_path):
    ran = Campaign(tmp_path, name="beta")
    assert reader.View().snapshot()["campaign"]["name"] is None
    reader.catalog.use(LIST)
    assert reader.View().snapshot()["campaigns"][0]["name"] == "Beta"
    (ran.dir / "campaign.yaml").write_text("short_title: 'Of the worktree'\ntitle: Alpha\n")
    assert reader.View().snapshot()["campaign"]["name"] == "Of the worktree"


def test_the_words_of_a_campaign(tmp_path):
    ran = Campaign(tmp_path, name="beta")
    words = lambda: [reader.View().snapshot()[place][key] for place, key in (("campaign", "question"), ("campaign", "about"))]
    assert words() == [None, None]
    reader.catalog.use({"campaigns": [one("beta", plain_question="Is it fast?", about="We measure it.")]})
    assert words() == ["Is it fast?", "We measure it."] and reader.View().snapshot()["campaigns"][0]["question"] == "Is it fast?"
    (ran.dir / "campaign.yaml").write_text("title: Beta\nplain_question: 'Is it faster?'\n")
    assert words() == ["Is it faster?", "We measure it."]  # the worktree is newer, and the list has what it does not have


@pytest.mark.parametrize("worktree, listed, live, is_closed", [
    ("done", None, False, True), ("running", "done", False, False), ("proposed", None, False, False), (None, "done", False, True),
    ("approved", "abandoned", False, True), ("done", "done", True, False), (None, None, False, None)])
def test_a_campaign_with_no_process_can_still_wait(tmp_path, worktree, listed, live, is_closed):
    ran = Campaign(tmp_path)
    if not live:
        ran.edit(lambda d: d["runner"].update(ended=time.time()))
    (ran.dir / "campaign.yaml").write_text("title: Alpha\n" + (f"status: {worktree}\n" if worktree else ""))
    if listed:
        reader.catalog.use({"campaigns": [one("alpha", listed)]})
    data = reader.View().snapshot()
    assert data["campaign"]["closed"] is data["campaigns"][0]["closed"] is is_closed


def test_the_finished_campaigns(tmp_path):
    Campaign(tmp_path)
    assert reader.View().snapshot()["finished"] == []
    reader.catalog.use({"campaigns": [one("old", "done", finished="2026-12-01"), one("dropped", "abandoned", finished="2026-12-09"), one("alpha"),
                                      one("new", "done", finished="2026-12-08", short_title="New", plain_question="Is it new?")]})
    data = reader.View().snapshot()
    assert data["finished"] == [{"id": "new", "title": "The long title of new", "name": "New", "question": "Is it new?", "finished": "2026-12-08"},
                                {"id": "old", "title": "The long title of old", "name": None, "question": None, "finished": "2026-12-01"}]


# The queues that did not start

def write_queue(campaign, name, *lines):
    (campaign.dir / "scripts").mkdir(exist_ok=True)
    (campaign.dir / "scripts" / name).write_text("\n".join(lines) + "\n")


def plan(campaign_id="alpha"):
    return [(s["id"], s["title"]) for s in reader.campaign_state(campaign_id)["campaign"]["steps"] if s["status"] == "planned"]


def test_the_queues_that_did_not_start(tmp_path):
    ran = Campaign(tmp_path).step("a-b1")
    write_queue(ran, "queue-10.txt", "last x true")
    write_queue(ran, "queue-1.txt", "a b1 true", "a b2 true")
    write_queue(ran, "queue-2.txt", "#: c | The second", "#: c x | One model", "c x true")
    write_queue(ran, "queue-3.txt", "broken")
    write_queue(ran, "notes.txt", "n n true")
    assert plan() == [("a-b2", "a-b2"), ("c-x", "One model"), ("last-x", "last-x")]
    assert [p["title"] for p in reader.campaign_state("alpha")["campaign"]["phases"]] == ["Two sessions of 256K", "b", "The second", "last"]
    time.sleep(0.01)
    write_queue(ran, "queue-10.txt", "last y true")
    assert plan()[-1] == ("last-y", "last-y")


def test_a_closed_campaign_has_no_plan(tmp_path):
    ran = Campaign(tmp_path)
    write_queue(ran, "queue.txt", "z x true")
    ran.edit(lambda d: d["runner"].update(ended=time.time()))
    assert plan() == []
    (ran.dir / "campaign.yaml").write_text("title: Alpha\nstatus: running\n")  # between two queues
    assert plan() == [("z-x", "z-x")]
    (ran.dir / "campaign.yaml").write_text("title: Alpha\nstatus: abandoned\n")
    assert plan() == []


# The network

@pytest.fixture
def site():
    class Site(BaseHTTPRequestHandler):
        body, asked = json.dumps(LIST), 0

        def do_GET(self):
            Site.asked += 1
            self.send_response(200)
            self.end_headers()
            self.wfile.write(Site.body.encode())

        def log_message(self, *args):
            pass
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True).start()
    Site.url = f"http://127.0.0.1:{httpd.server_address[1]}/campaigns.json"
    yield Site
    httpd.shutdown()
    httpd.server_close()


def read(one):
    one.refresh()
    with one.reading:  # the thread gives it back at its end
        pass


def test_the_list_is_read_again_only_when_it_is_old(site, monkeypatch):
    said = []
    found = catalog.Catalog(site.url, said.append)
    read(found), read(found)
    assert site.asked == 1 and found.order == LIST["next"] and not said
    monkeypatch.setattr(catalog, "EACH_S", 0)
    for site.body in ("<html>", "[]", '{"campaigns": 3}'):
        read(found), read(found)
        assert names(found.following(set()))[0] == (1, "beta")  # the last good list stays
    assert site.asked == 7 and len(said) == 3  # each different error, one time


def test_without_an_address_nothing_is_read():
    found = catalog.Catalog(None)
    found.refresh()
    assert found.asked == float("-inf") and not found.reading.locked()


def test_the_default_price_of_the_energy(tmp_path):
    """It does not need the technical details: a campaign that the list does not have, with no official slot, has it too."""
    Campaign(tmp_path)
    price = {"usd_per_kwh": 0.13, "without_taxes": True}
    for listed, want in (({}, None), ({"energy": price}, price), ({"energy": "0.13"}, None)):
        reader.catalog.use({"campaigns": [], "technical": listed})
        found = reader.View().snapshot()["campaign"]
        assert found["energy_price"] == want and found["technical"] is None


def test_the_result_and_the_technical_details():
    technical = {"computer": {"Machine": "Mac"}, "engines": {"splash": {"name": "Splash"}}, "models": {"fn-concise": {"name": "Fast"}}}
    result = {"answer": "Yes.", "tests": []}
    reader.catalog.use({"next": [], "technical": technical, "campaigns": [
        one("a", plain_result=result, runtimes=["splash-1.8.2", "splash-1.9.2", "llama.cpp-b11609", "coreml"]), one("b", plain_result="Yes"), one("c"), one("d", plain_result={"answer": "Yes."}), one("e", plain_result={"answer": "Yes.", "tests": 1})]})
    assert reader.catalog.result("a") == result and reader.catalog.result("d") == {"answer": "Yes."}  # a conclusion can have no numbers
    assert reader.catalog.result("b") is reader.catalog.result("e") is reader.catalog.result("gone") is None
    stack = reader.catalog.stack("a", ["fn-concise", "other"])
    assert stack["engines"] == [{"name": "Splash", "versions": ["1.8.2", "1.9.2"]}, {"name": "llama.cpp", "versions": ["b11609"]}, {"name": "coreml", "versions": []}]
    assert stack["models"] == [{"id": "fn-concise", "name": "Fast"}] and stack["computer"] == {"Machine": "Mac"}
    assert reader.catalog.stack("c", ["other"]) is None and reader.catalog.stack("c", ["fn-concise"])["engines"] == []


def test_an_older_list_has_no_technical_details():
    reader.catalog.use(LIST)
    assert reader.catalog.stack("alpha", ["fn-concise"]) is None and reader.catalog.result("alpha") is None


# The model that runs, and the sides of the campaign

REV, DRAFT = "0142554c963a", "DFlash2, incoai/Flash-DFlash2 @ a22a174"
PACK = {"name": "Fast", "repo": "ukisai/Fast-GGUF", "rev": "0142554", "quant": "GGUF IQ4_XS, table Q8_0", "draft": DRAFT, "lora": None, "effort": "xhigh",
        "disk": 123.3, "memory": {"Splash 1.9.2": 71.1}, "sampling": "temperature 1.0"}
FREE = {**PACK, "name": "Fast + Heretic v2 LoRA", "lora": "Heretic v2, someone/heretic @ c6bd0c1, applied at runtime"}
TECHNICAL = {"computer": {}, "engines": {"splash": {"name": "Splash"}, "omlx": {"name": "oMLX"}},
             "models": {"fast-concise": PACK, "fast-free": FREE, "qwen4-original": {**PACK, "name": "Qwen4", "rev": "3260a77", "draft": "DFlash2, Radix/Q4-Dflash2 @ cb9d9b2"}}}


def command(name="fast-concise", *more, engine="splash-v1.9.2/bin/splash", model="rig-local/Fast-GGUF:IQ4_XS", revision=REV):
    return [f"/Users/someone/.local/opt/{engine}", "serve", "--model", model, "--revision", revision, "--default-reasoning-effort", "high",
            "--served-model-name", name, "--served-model-name", "other", *more]


@pytest.fixture
def running():
    def ask(model_id, server=None, runtimes=("splash-1.8.2", "splash-1.9.2")):
        reader.catalog.use({"technical": TECHNICAL, "campaigns": [one("alpha", runtimes=list(runtimes))]})
        return reader.catalog.running("alpha", model_id, server)
    return ask


def test_the_model_that_loads_is_known_from_the_command_of_its_server(running):
    found = running(None, command())
    assert (found["id"], found["name"], found["known"]) == ("fast-concise", "Fast", True)
    assert (found["engine"], found["engine_name"], found["effort"]) == ("splash-1.9.2", "Splash 1.9.2", "high")  # the command, and not the slot
    assert (found["quant"], found["lora"], found["draft"], found["disk"]) == (PACK["quant"], None, DRAFT, 123.3)
    assert "/Users" not in json.dumps(found)


def test_without_a_command_the_slot_says_the_model(running):
    found = running("fast-free")
    assert (found["name"], found["lora"], found["effort"]) == (FREE["name"], FREE["lora"], "xhigh")
    assert found["engine"] is found["engine_name"] is None  # two versions ran in this campaign
    assert running("fast-free", runtimes=["splash-1.9.2"])["engine_name"] == "Splash 1.9.2"
    assert running("other") is running(None) is None


@pytest.mark.parametrize("model_id, more, name, lora", [
    ("fast-free", ["--lora", "/Users/someone/lora/heretic-v2"], FREE["name"], FREE["lora"]),
    ("fast-free", [], "Fast", None),
    ("fast-concise", ["--lora", "/Users/someone/lora/new-style/"], "Fast + new-style LoRA", "new-style")])
def test_the_lora_is_the_one_of_the_command(running, model_id, more, name, lora):
    found = running(model_id, command(model_id, *more))
    assert (found["name"], found["lora"]) == (name, lora) and "/Users" not in json.dumps(found)


@pytest.mark.parametrize("more, draft", [
    (["--draft-model", "Radix/Q4-Dflash2", "--draft-revision", "cb9d9b21871526"], "DFlash2, Radix/Q4-Dflash2 @ cb9d9b2"),
    (["--draft-model", "/Users/someone/hub/models--Radix--Q4-Dflash2/snapshots/cb9d9b21871526/"], "DFlash2, Radix/Q4-Dflash2 @ cb9d9b2"),
    (["--draft-model", "tlwu/New-DFlash2", "--draft-revision", "f8417c127ef82f"], "tlwu/New-DFlash2 @ f8417c1"),
    (["--draft-model", "/Users/someone/drafts/mine"], "mine"),
    ([], DRAFT)])  # Splash finds the draft by itself, and the command does not name it
def test_the_draft_is_the_one_of_the_command(running, more, draft):
    found = running("fast-concise", command("fast-concise", *more))
    assert found["draft"] == draft and "/Users" not in json.dumps(found)


def test_other_weights_with_the_name_of_a_slot_are_not_the_slot(running):
    found = running("fast-concise", command(model="someone/Trial-GGUF:Q2_0", revision="99bb8f7aaaa"))
    assert (found["name"], found["known"], found["quant"], found["repo"], found["rev"]) == ("Trial-GGUF", False, "Q2_0", "someone/Trial-GGUF", "99bb8f7")
    assert "disk" not in found and "tune" not in found
    local = running("mine", ["/opt/omlx-v0.8.9/bin/omlx", "serve", "--model", "/Users/someone/models/Mine-4bit/"])
    assert (local["name"], local["engine_name"], local["repo"], local["quant"]) == ("Mine-4bit", "oMLX 0.8.9", None, None)
    assert "/Users" not in json.dumps(local)


def test_the_weights_are_known_from_the_folder_of_their_revision(running):
    words = ["/opt/splash-v1.9.2/bin/splash", "serve", "--model", "x/y:IQ4_XS", "--model-dir", f"/hub/models--x--y/snapshots/{REV}/IQ4_XS"]
    assert running("fast-concise", words)["known"] is True


def test_an_engine_whose_command_does_not_name_its_lora_keeps_the_one_of_the_slot(running):
    found = running("fast-free", ["/opt/omlx-v0.8.9/bin/omlx", "serve", "--model-dir", f"/models/{REV}"])
    assert (found["lora"], found["engine"]) == (FREE["lora"], "omlx-0.8.9")


@pytest.mark.parametrize("bad", ["splash serve", [], [3, None], {"a": 1}, ["splash", "--model"]])
def test_a_command_that_cannot_be_read_changes_nothing(running, bad):
    assert running("fast-concise", bad)["name"] == "Fast" and running("other", bad) is None


def test_the_step_on_the_page_has_its_model(tmp_path):
    ran = Campaign(tmp_path)
    reader.catalog.use({"technical": TECHNICAL, "campaigns": [one("alpha")]})
    ran.step(stage="load", model_id=None, server_command=command(), started=time.time())
    step = reader.View().snapshot()["step"]
    assert (step["model"]["name"], step["model"]["engine_name"]) == ("Fast", "Splash 1.9.2") and "server_command" not in json.dumps(step)
    ran.state.end_step("b1", 0)
    assert reader.replay("alpha", "b1")["step"]["model"]["name"] == "Fast"


@pytest.mark.parametrize("words", ["compares: [fast-concise on splash-1.8.2, 'fast-concise on splash-1.9.2']\n",
                                   "compares:\n- fast-concise on splash-1.8.2\n- fast-concise on splash-1.9.2\nmodels: [a]\n"])
def test_the_sides_of_a_campaign_before_they_run(tmp_path, words):
    ran = Campaign(tmp_path)
    reader.catalog.use({"technical": TECHNICAL, "campaigns": [one("alpha", compares=["qwen4-original", "fast-concise"])]})
    campaign = reader.View().snapshot()["campaign"]
    assert campaign["compares"] == [{"model": "qwen4-original", "engine": None, "engine_name": None, "pack": None}, {"model": "fast-concise", "engine": None, "engine_name": None, "pack": None}]
    assert [m["id"] for m in campaign["technical"]["models"]] == ["qwen4-original", "fast-concise"]
    (ran.dir / "campaign.yaml").write_text("title: Alpha\n" + words)  # the worktree is newer
    campaign = reader.View().snapshot()["campaign"]
    assert [(s["model"], s["engine"], s["engine_name"]) for s in campaign["compares"]] == [
        ("fast-concise", "splash-1.8.2", "Splash 1.8.2"), ("fast-concise", "splash-1.9.2", "Splash 1.9.2")]
    assert [m["id"] for m in campaign["technical"]["models"]] == ["fast-concise"]


def test_a_campaign_with_no_sides(tmp_path):
    ran = Campaign(tmp_path)
    assert reader.View().snapshot()["campaign"]["compares"] == []
    (ran.dir / "campaign.yaml").write_text("title: Alpha\ncompares: []\n")
    assert reader.View().snapshot()["campaign"]["compares"] == []


def test_a_side_that_ran_has_what_its_server_loaded(tmp_path):
    ran = Campaign(tmp_path)
    reader.catalog.use({"technical": TECHNICAL, "campaigns": [one("alpha", compares=["fast-concise on splash-1.8.2", "fast-concise on splash-1.9.2"])]})
    ran.step("b1", model_id="fast-concise", server_command=command(engine="splash-v1.8.2/bin/splash"))
    ran.step("b2", model_id="fast-concise")  # a step of older tools does not say its engine
    old, new = reader.View().snapshot()["campaign"]["compares"]
    assert (old["pack"]["engine_name"], old["pack"]["effort"], new["pack"]) == ("Splash 1.8.2", "high", None)


def built(root, *campaigns):
    """The list that campaign.py writes in a worktree when it closes a campaign."""
    (root / "reports").mkdir(exist_ok=True)
    (root / "reports/campaigns.json").write_text(json.dumps({"campaigns": list(campaigns)}))


def closed_in(root, status="done"):
    c = Campaign(root / "bench")
    c.state.end_runner("done")
    (c.dir / "campaign.yaml").write_text(f"title: T\nstatus: {status}\n")
    return c


def shown():
    return reader.View("alpha").snapshot()["campaign"]["result"]


def test_the_result_of_a_campaign_comes_before_its_merge(tmp_path):
    ours, merged = {"answer": "Yes.", "tests": []}, {"answer": "Yes, 2 times."}
    closed_in(tmp_path)
    reader.catalog.use(LIST)
    assert shown() is None  # nothing built the list in the worktree
    built(tmp_path, one("beta"), one("alpha", "done", plain_result=ours))
    assert shown() == ours and reader.campaign_state("alpha")["campaign"]["result"] == ours
    reader.catalog.use({"campaigns": [one("alpha", "done", plain_result=merged)]})
    assert shown() == merged  # a correction after the merge does not reach the worktree


def test_a_campaign_that_is_open_has_no_result_from_its_worktree(tmp_path):
    closed_in(tmp_path, "running")
    built(tmp_path, one("alpha", "running", plain_result={"answer": "A draft."}))
    assert shown() is None


@pytest.mark.parametrize("text", ["{", "[]", '{"campaigns": 1}', '{"campaigns": ["alpha", {"id": "alpha", "plain_result": "Yes"}]}'])
def test_a_broken_list_in_the_worktree_gives_no_result(tmp_path, text):
    closed_in(tmp_path)
    built(tmp_path)
    (tmp_path / "reports/campaigns.json").write_text(text)
    assert shown() is None

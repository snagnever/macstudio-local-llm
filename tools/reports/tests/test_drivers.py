import copy
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("report_drivers", HERE / "drivers.py")
drivers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drivers)

MODEL = {"name": "Big", "repo": "o/big", "maker": "O", "total": "35B", "active": "3B", "experts": 256,
         "experts_active": "8 + 1 shared", "layers": 40, "context": "1M", "license": "MIT"}
PACK = {"tune": "Base", "arch": "big", "repo": "o/r", "rev": "0142554", "quant": "GGUF `Q8`", "draft": "d", "disk": 62.3,
        "memory": {"Splash 1.0": 41.8}}
CATALOG = {"machine": "M", "models": {"big": MODEL},
           "weights": {"w": PACK, "x": {**PACK, "tune": "Base, uncensored", "repo": "o/x", "rev": "a31d288", "memory": {"Splash 0.9": 40.0}}},
           "draft": {"d": "DFlash2, `o/d` @ `cb9d9b2`"}, "lora": {"l": "`o/l` @ `f2e9a2d`, applied at runtime"}}
MEASURE = {"context": "256K", "prefill_tps": 772, "cold_ttft_s": 332.2, "decode_tps": 117.4, "engine": "Splash 1.0",
           "effort": "xhigh", "source": "bench/a.md"}
SLOT = {"name": "Big Swift 1.5", "weights": "w", "launch": "~/serve.sh <slot>", "port": 8585,
        "effort": {"value": "xhigh", "origin": "Splash default"}, "sampling": {"value": "temperature 1.0", "origin": "Splash default"}}
DRIVERS = {"updated": "2026-12-23",
           "kinds": {"base": {"n": 1, "label": "Base", "purpose": "The original weights."},
                     "reduced": {"n": 2, "label": "Reduced thinking", "purpose": "Fewer thinking tokens."},
                     "heretic": {"n": 3, "label": "Heretic + reduced thinking", "purpose": "Uncensored."}},
           "list": [{"id": "big", "name": "Big & Co", "arch": "big", "engine": "Splash 1.0", "context": 262144,
                     "slots": {"base": {"gap": "No file on the rig."},
                               "reduced": {**SLOT, "daily": True, "speed": [MEASURE]},
                               "heretic": {**SLOT, "name": "Big heretic", "weights": "x", "lora": "l", "no_safety": True,
                                           "effort": {"value": "xhigh", "origin": "launcher"}, "speed": []}},
                     "rollback": {**SLOT, "name": "Big MLX", "engine": "mlx-serve 1.0", "port": 11234, "speed": []},
                     "quality": [{"measure": "Right answers, 264 questions", "reduced": 252, "heretic": 253, "sources": ["bench/a.md"]},
                                 {"measure": "Refusals, 200 harmful prompts", "reduced": 191, "heretic": 0, "sources": ["bench/a.md"]}],
                     "links": [{"label": "Model card", "href": "docs/models/big.md"}]}]}
DATA = {"catalog": CATALOG, "drivers": DRIVERS}


@pytest.fixture
def root(tmp_path):
    (tmp_path / "bench").mkdir()
    (tmp_path / "bench/a.md").write_text("x")
    return tmp_path


def test_a_valid_block_has_no_problems(root):
    assert drivers.problems(DATA, root) == []


@pytest.mark.parametrize("path, value, message", [
    (("slots", "reduced", "weights"), "nope", "no weights 'nope' in the catalog"),
    (("slots", "heretic", "lora"), "nope", "no lora 'nope' in the catalog"),
    (("slots", "base"), {}, "needs weights or gap"),
    (("slots", "reduced", "effort"), "xhigh", "effort needs value and origin"),
    (("slots", "reduced", "speed"), [{**MEASURE, "source": "bench/gone.md"}], "bench/gone.md does not exist"),
    (("slots", "reduced", "speed"), [{k: v for k, v in MEASURE.items() if k != "engine"}], "speed measure has no engine"),
    (("quality",), [{"measure": "M", "reduced": 1, "sources": ["bench/a.md"]}], "has no value for heretic"),
    (("arch",), "nope", "no model 'nope' in the catalog")])
def test_problems(root, path, value, message):
    data = copy.deepcopy(DATA)
    node = data["drivers"]["list"][0]
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    assert any(message in p for p in drivers.problems(data, root))


def test_every_revision_of_a_slot_is_in_the_manifest_and_the_reverse():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    cited, manifest = drivers.cited_revisions(data), drivers.manifest_revisions(drivers.MANIFEST)
    assert len(manifest) == 9
    assert [c for c in cited if not any(m.startswith(c) for m in manifest)] == []
    assert [m for m in manifest if not any(m.startswith(c) for c in cited)] == []


def test_the_block_of_the_repository_is_valid():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    assert drivers.problems(data, drivers.ROOT) == []


def test_the_links_of_the_block_exist():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    hrefs = [link["href"] for driver in data["drivers"]["list"] for link in driver["links"]]
    assert hrefs and [h for h in hrefs if not (drivers.ROOT / h).is_file()] == []

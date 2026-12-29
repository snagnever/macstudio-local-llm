"""docker_memory.py: the units of Docker and of macOS, and the peaks."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import docker_memory as d  # noqa: E402


@pytest.mark.parametrize("text,size", [("512MiB / 8GiB", 0.537), ("1.5GB", 1.5), ("16.38kB", 0.0), ("0B", 0), ("", 0)])
def test_the_units(text, size):
    assert d.gb(text) == pytest.approx(size, abs=0.001)


def test_the_commands_of_macos():
    assert d.vm_gb(f"1000000 /System/{d.VM}.xpc/x\n5 /bin/other\n") == 1.02
    assert d.wired_gb("Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages wired down:      1000000.\n") == 16.38
    assert d.swap_gb("vm.swapusage: total = 1024.00M  used = 1000.00M  free = 24M") == 1.049
    assert d.containers("a\t1GiB / 8GiB\nb\t0B / 0B\n") == {"a": 1.074, "b": 0}


def row(time, vm, wired, containers, images="1GB"):
    return {"time": time, "vm_gb": vm, "wired_gb": wired, "swap_gb": 0, "containers": containers, "disk": {"Images": images}, "images": {f"i{time}": images}}


def test_the_peaks_of_a_time(tmp_path, capsys):
    path = tmp_path / "s.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in (row(1, 1, 10, {}), row(2, 5, 12, {"a": 2, "b": 1}, "3GB"), row(3, 4, 11, {"a": 2.5}), row(9, 50, 99, {}))))
    assert d.main(["--summary", str(path), "--until", "5"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert (got["samples"], got["vm_gb_before"], got["vm_gb_peak"], got["wired_gb_peak"]) == (3, 1, 5, 12)
    assert got["containers_gb_peak"] == 3 and got["container_gb_peak"] == {"a": 2.5, "b": 1}
    assert got["docker_images_gb_peak"] == 3 and set(got["images"]) == {"i1", "i2", "i3"}
    assert d.main(["--summary", str(path), "--since", "100"]) == 66

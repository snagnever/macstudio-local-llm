import pytest

# The MTPLX launcher refuses to print a command when the directory of the pinned pack is missing. It reads nothing in it.
MTPLX_PACKS = (
    "Youssofal-Qwen3.8-Flash-Next-MTPLX-Optimized-Speed-6bc2f6e8426ccb4af73c81bc56ba7718afc92cc6",
    "Youssofal-Qwen3.8-27B-MTPLX-Optimized-Speed-1d5087d2062c02b279180a53e4016cf9cd7a3d7e",
)


@pytest.fixture(autouse=True)
def home_with_empty_packs(request, tmp_path, monkeypatch):
    """A home with empty pack directories, so the tests of the printed commands run on any machine."""
    if request.node.get_closest_marker("rig"):
        return
    for pack in MTPLX_PACKS:
        (tmp_path / ".cache/local-llms/qwen3.8-prefix-cache" / pack).mkdir(parents=True)
    monkeypatch.setenv("HOME", str(tmp_path))

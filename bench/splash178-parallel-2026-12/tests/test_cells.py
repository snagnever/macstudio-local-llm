from sp_helpers import run_arm, show_arm

K2_REV = "0142554c963a8653912c0c8283f05f13f63653f3"


def test_tag_178_moves_k2c_and_rc():
    for arm in ("k2c4a", "rc2s"):
        out = show_arm("v178", arm)
        assert "splash-v1.7.8/bin/splash" in out and f"--revision {K2_REV}" in out
        assert "--max-context 131072" in out


def test_cap8_cell_adds_flag():
    assert "--max-concurrent-requests 8" in show_arm("v178c8", "rc2s")
    assert "v1.7.8-verify-auto-mc8" in show_arm("v178c8", "k2c4a")
    assert "--max-concurrent-requests" not in show_arm("v178", "rc2s")


def test_cells_write_apart():
    for cell in ("v177", "v178"):
        out = show_arm(cell, "rc2", "131072", "--tag", "r1")
        saida = [x for x in out.splitlines() if x.startswith("saida:")][0]
        assert f"splash178-parallel-2026-12/results/{cell}/" in saida
        assert f"--out {saida.split()[1].rsplit('/', 1)[0]}" in out


def test_control_cells_keep_their_runtime():
    assert "splash-v1.5.0/bin/splash" in show_arm("v150", "rc2s")
    assert "mlx-serve-v26.10.3" in show_arm("mlx", "rm2s")


def test_inherited_splash_env_does_not_reach_a_cell(monkeypatch):
    import sp_helpers
    real = sp_helpers.clean_env
    monkeypatch.setattr(sp_helpers, "clean_env", lambda extra=None: dict(
        real(extra), FLASHNEXT_SPLASH_XARGS="--decode-share 1.0", FLASHNEXT_SPLASH_PACK="z0"))
    out = show_arm("v178", "rc2")
    assert "--decode-share" not in out and K2_REV in out


def test_unknown_cell_exits_64():
    assert run_arm(None, "rc2").returncode == 64
    assert run_arm("v999", "rc2").returncode == 64
    # A Splash arm on the mlx-serve cell (or the reverse) would file numbers under the wrong runtime.
    assert run_arm("mlx", "rc2").returncode == 64
    assert run_arm("v178", "rm2").returncode == 64

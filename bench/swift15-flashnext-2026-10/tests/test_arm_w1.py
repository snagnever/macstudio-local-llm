import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
DRIVER = REPO / "bench" / "qwen38-flashnext-daily-driver-2026-09" / "scripts" / "run-candidate.sh"
SWIFT = "Dankpaws-Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw-13839b7191e0973ff9fea58232267c395b76c6c0"
IQ = "ddalcu-Qwen3.8-Flash-Next-MLX-Serve-iQ-MLX-4.7bpw-dafff5c3d8168c9d13275661153911096499a80a"


def _env(extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("QWEN38_", "FLASHNEXT_", "MLX_SERVE_", "MTPLX_", "OMLX_", "ENGINE_", "AB_"))}
    env.update(extra or {})
    return env


def show(cand, ctx="32768", *args):
    out = subprocess.run(["bash", str(DRIVER), cand, ctx, *args, "--print"],
                         capture_output=True, text=True, env=_env(), check=True)
    return out.stdout


def test_w1_serves_swift_pack_on_26101():
    out = show("w1")
    assert SWIFT in out
    assert IQ not in out
    assert "mlx-serve-v26.10.1/mlx-serve" in out
    assert "--runtime-revision v26.10.1 " in out


def test_w1_keeps_n2_flags():
    # O A/B só muda os pesos: o comando do servidor do w1 é o do n2 com outro --model.
    w1 = show("w1").replace(SWIFT, "MODEL")
    n2 = show("n2").replace(IQ, "MODEL")
    assert w1.replace("w1", "ARM") == n2.replace("n2", "ARM")


RUN_AB = HERE / "scripts" / "run-ab.sh"


def test_run_ab_print_wires_battery_through_exec():
    out = subprocess.run(["bash", str(RUN_AB), "w1", "--smoke", "--print"], capture_output=True, text=True,
                         env=_env(), check=True).stdout
    assert "exec: bash " in out and "ab-battery.sh" in out
    assert SWIFT in out
    assert "131072" in out


BATTERY = HERE / "scripts" / "ab-battery.sh"


def test_profile_flags_match_vendor_sampling():
    out = subprocess.run(["bash", "-c", f'source "{BATTERY}" --lib && profile_flags t1 && profile_flags t0'],
                         capture_output=True, text=True, env=_env(), check=True).stdout.splitlines()
    assert out == ["--temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0",
                   "--temperature 0"]


def test_profile_flags_refuses_unknown_profile():
    res = subprocess.run(["bash", "-c", f'source "{BATTERY}" --lib && profile_flags t2'],
                         capture_output=True, text=True, env=_env())
    assert res.returncode != 0 and "t2" in res.stderr


def test_run_ab_without_print_flag_survives_bash32_nounset():
    # O bash do rig é o 3.2: "${arr[@]}" de um array vazio com set -u aborta com "unbound variable".
    res = subprocess.run(["bash", "-n", str(RUN_AB)], capture_output=True, text=True)
    assert res.returncode == 0
    assert '${PRINT[@]+"${PRINT[@]}"}' in RUN_AB.read_text()


def _port_busy(port):
    import socket
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


@pytest.mark.rig
def test_early_exit_on_busy_port_spares_foreign_server(tmp_path):
    # Porta ocupada por outro servidor: o run-candidate sai sem subir o próprio, e o trap de saída
    # não pode derrubar o servidor alheio (em 2026-10-10 ele matou o mlx-serve do driver diário).
    import pytest
    if _port_busy(11234):
        pytest.skip("porta 11234 em uso por um servidor real")
    foreign = subprocess.Popen([sys.executable, "-m", "http.server", "11234", "--bind", "127.0.0.1"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if _port_busy(11234):
                break
            time.sleep(0.1)
        res = subprocess.run(["bash", str(DRIVER), "n2", "32768"], capture_output=True, text=True, timeout=90,
                             env=_env({"FLASHNEXT_RESULTS_DIR": str(tmp_path / "r"),
                                       "FLASHNEXT_LOGS_DIR": str(tmp_path / "l")}))
        assert res.returncode != 0 and "nao liberou" in res.stderr
        # O SIGTERM do trap leva alguns ms para terminar o processo: esperar antes de concluir.
        try:
            foreign.wait(timeout=3)
            killed = True
        except subprocess.TimeoutExpired:
            killed = False
        assert not killed, "o trap de saída matou o servidor alheio"
    finally:
        foreign.kill()
        foreign.wait()

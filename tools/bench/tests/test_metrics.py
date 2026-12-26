import sys
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "probe"
sys.path.insert(0, str(SCRIPTS))

from metrics import (
    normalize_server_measurements,
    parse_prometheus,
)


class MetricsTests(unittest.TestCase):
    def test_server_measurements_preserve_observed_sparse_work_without_inference(self):
        """Replacing observed server telemetry with a prompt-length guess must fail."""
        observed = normalize_server_measurements(
            {
                "x_mlx_dspark": {
                    "prompt_work_mode": "sparse",
                    "machine_roofline_tps": 88.5,
                    "specprefill_selected_tokens": 123,
                }
            },
            {},
        )

        self.assertEqual(observed["prompt_work_mode"], "sparse")
        self.assertEqual(observed["machine_roofline_tps"], 88.5)
        self.assertEqual(observed["specprefill_selected_tokens"], 123)
        self.assertIsNone(observed["specprefill_scored_tokens"])

    def test_ane_metric_counters_use_a_per_request_delta(self):
        """A warmup's lifetime counter must not count as measured ANE work."""
        observed = normalize_server_measurements(
            {},
            {"ane_executed_operations_total": 100.0},
            {"ane_executed_operations_total": 102.0},
        )

        self.assertEqual(observed["ane_executed_operations"], 2.0)

    def test_ane_compiled_layer_gauge_keeps_a_stable_nonzero_state(self):
        """Compilation state is a gauge; only execution counters are delta values."""
        observed = normalize_server_measurements(
            {},
            {"ane_compiled_mlp_layers": 8.0, "ane_executed_operations_total": 3.0},
            {"ane_compiled_mlp_layers": 8.0, "ane_executed_operations_total": 5.0},
        )

        self.assertEqual(observed["ane_compiled_mlp_layers"], 8.0)
        self.assertEqual(observed["ane_executed_operations"], 2.0)

    def test_prometheus_parser_reads_labels_and_ignores_comments(self):
        source = (
            '# HELP prefix_cache_hits_total Cache hits\n'
            'prefix_cache_hits_total{model="qwen"} 3\n'
            "prefix_cache_tokens_total 8192\n"
        )

        parsed = parse_prometheus(source)

        self.assertEqual(parsed['prefix_cache_hits_total{model="qwen"}'], 3.0)
        self.assertEqual(parsed["prefix_cache_tokens_total"], 8192.0)


if __name__ == "__main__":
    unittest.main()

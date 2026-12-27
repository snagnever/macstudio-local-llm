import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError


SCRIPTS = Path(__file__).resolve().parents[1] / "probe"
sys.path.insert(0, str(SCRIPTS))

import cache_probe
from cache_probe import (
    cache_hit_ratio,
    code_result_verdict,
    cached_tokens_from_usage,
    fixture_token_target,
    _payload,
    _prime_payload,
    _priming_messages,
    _warmup_payload,
    _messages_for_scenario,
    _base_messages,
    _record,
    _quant_label,
    mtp_acceptance_from_snapshots,
    scenario_messages,
    result_correct,
    token_ids_from_response,
)
from fixtures import build_code_fixture
from sse_client import StreamResult


class CacheProbeTests(unittest.TestCase):
    def test_oq4e_model_has_a_stable_quant_label(self):
        """Grouping the new target as unknown would corrupt paired summaries."""
        self.assertEqual(
            _quant_label("gcoli/Qwen3.8-27B-oQ4e-mtp"),
            "oq4e",
        )

    def test_mtplx_official_model_has_a_stable_quant_label(self):
        """Reporting the MTPLX artifact as unknown would break result grouping."""
        self.assertEqual(
            _quant_label("Youssofal/Qwen3.8-27B-MTPLX-Optimized-Speed"),
            "mtplx-speed",
        )

    def test_measurement_record_uses_schema_v3_and_has_speculation_fields(self):
        """Changing the v3 record contract must break this schema assertion."""
        args = SimpleNamespace(
            arm="M", context=16384, session_id="session", runtime="oMLX",
            runtime_revision="v0.6.3rc2", model="awq5", model_revision="target",
            cache_enabled=True, mtp_enabled=True, specprefill=True,
            specprefill_keep_pct=0.40, specprefill_threshold=8192,
            ane_prefill_enabled=False,
        )
        result = StreamResult(
            text="XENON", reasoning_text="", finish_reason="stop", ttft_ms=10.0,
            e2e_ms=20.0,
            usage={
                "prompt_tokens": 100,
                "completion_tokens": 2,
                "x_mlx_dspark": {"prompt_work_mode": "sparse"},
            },
            raw_chunks=1,
        )

        record = _record(
            args, "cold", 1, result, "XENON", "fixture", {}, {}, 0, 0, 0
        )

        required = {
            "specprefill_enabled", "specprefill_draft_model",
            "specprefill_draft_revision", "specprefill_keep_pct",
            "specprefill_threshold", "specprefill_selected_tokens",
            "specprefill_scored_tokens", "specprefill_draft_ms",
            "specprefill_target_ms", "static_prefix_cached_tokens",
            "ane_prefill_enabled", "ane_prefill_tuned",
            "ane_compiled_mlp_layers", "ane_compiled_gdn_layers",
            "prompt_work_mode", "speculation_mode", "drafter_id",
            "drafter_revision", "draft_cap_policy", "draft_cap_resolved",
            "drafted_tokens", "accepted_tokens", "accept_length",
            "verification_steps", "decode_speedup_vs_baseline",
            "machine_roofline_tps", "decode_roofline_ratio",
        }
        self.assertEqual(record["schema_version"], 3)
        self.assertTrue(required.issubset(record))
        self.assertEqual(record["prompt_work_mode"], "sparse")
        self.assertIsNone(record["specprefill_selected_tokens"])
        self.assertEqual(record["runtime_revision"], "v0.6.3rc2")
        self.assertEqual(record["max_tokens"], 4096)
        self.assertEqual(record["concurrency"], 1)
        self.assertEqual(record["warmup_id"], "cache-probe-independent-v2")
        self.assertTrue(record["prompt_identity"])
        self.assertIn("10", record["needle_verdicts"])

    def test_in_stream_error_finish_reason_is_flagged_as_stream_error(self):
        """A stream that ends with finish_reason "error" completes without any
        HTTPError/URLError -- it never goes through RequestFailure/
        _error_record -- so it used to report error=None and get scored as a
        plain wrong answer. It must be flagged explicitly instead."""
        args = SimpleNamespace(
            arm="M", context=16384, session_id="session", runtime="oMLX",
            runtime_revision="v0.6.3rc2", model="awq5", model_revision="target",
            cache_enabled=True, mtp_enabled=True, specprefill=None,
            specprefill_keep_pct=None, specprefill_threshold=None,
            ane_prefill_enabled=False,
        )
        result = StreamResult(
            text="", reasoning_text="", finish_reason="error", ttft_ms=10.0,
            e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 0},
            raw_chunks=1,
        )

        record = _record(
            args, "cold", 1, result, "XENON", "fixture", {}, {}, 0, 0, 0
        )

        self.assertTrue(record["error"].startswith("stream_error:"))
        self.assertEqual(record["error"], "stream_error:error")
        self.assertEqual(record["error_stage"], "measured")
        self.assertFalse(record["correct"])

    def test_missing_finish_reason_with_no_content_is_stream_error_none(self):
        """finish_reason None (no finish_reason chunk ever arrived) must be
        named "stream_error:none", not the Python-ism "stream_error:None"."""
        args = SimpleNamespace(
            arm="M", context=16384, session_id="session", runtime="oMLX",
            runtime_revision="v0.6.3rc2", model="awq5", model_revision="target",
            cache_enabled=True, mtp_enabled=True, specprefill=None,
            specprefill_keep_pct=None, specprefill_threshold=None,
            ane_prefill_enabled=False,
        )
        result = StreamResult(
            text="", reasoning_text="", finish_reason=None, ttft_ms=10.0,
            e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 0},
            raw_chunks=0,
        )

        record = _record(
            args, "cold", 1, result, "XENON", "fixture", {}, {}, 0, 0, 0
        )

        self.assertEqual(record["error"], "stream_error:none")
        self.assertEqual(record["error_stage"], "measured")

    def test_normal_stop_and_length_are_not_flagged_as_stream_errors(self):
        """Regression guard for the two fix above: a clean stop and a clean
        max_tokens truncation must keep their existing error/error_stage
        contract untouched."""
        args = SimpleNamespace(
            arm="M", context=16384, session_id="session", runtime="oMLX",
            runtime_revision="v0.6.3rc2", model="awq5", model_revision="target",
            cache_enabled=True, mtp_enabled=True, specprefill=None,
            specprefill_keep_pct=None, specprefill_threshold=None,
            ane_prefill_enabled=False,
        )
        stop_result = StreamResult(
            text="XENON", reasoning_text="", finish_reason="stop", ttft_ms=10.0,
            e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 1},
            raw_chunks=1,
        )
        length_result = StreamResult(
            text="XENON", reasoning_text="", finish_reason="length", ttft_ms=10.0,
            e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 4096},
            raw_chunks=1,
        )

        stop_record = _record(args, "cold", 1, stop_result, "XENON", "fixture", {}, {}, 0, 0, 0)
        length_record = _record(args, "cold", 1, length_result, "XENON", "fixture", {}, {}, 0, 0, 0)

        self.assertIsNone(stop_record["error"])
        self.assertIsNone(stop_record["error_stage"])
        self.assertEqual(length_record["error"], "finish_reason:length")
        self.assertIsNone(length_record["error_stage"])

    def test_cache_probe_record_has_wall_clock_and_concurrency(self):
        args = SimpleNamespace(
            arm="w1c2", context=32768, session_id="s1", runtime="mlx-serve",
            runtime_revision="v26.10.1", model="swift", model_revision="13839b7",
            cache_enabled=True, mtp_enabled=True, specprefill=None,
            specprefill_keep_pct=None, specprefill_threshold=None,
            ane_prefill_enabled=False, concurrency=2,
        )
        result = StreamResult(
            text="XENON", reasoning_text="", finish_reason="stop", ttft_ms=10.0,
            e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 1},
            raw_chunks=1,
        )
        rec = _record(args, "append", 1, result, "XENON", "fixture", {}, {}, 0, 0, 0,
                      wall_start=100.0, wall_end=103.5)
        self.assertEqual(rec["wall_start"], 100.0)
        self.assertEqual(rec["wall_end"], 103.5)
        self.assertEqual(rec["concurrency"], 2)

    def test_record_keeps_client_ttft_and_first_token_wall_clock(self):
        args = SimpleNamespace(
            arm="w1c2", context=32768, session_id="s1", runtime="mlx-serve",
            runtime_revision="v26.10.1", model="swift", model_revision="13839b7",
            cache_enabled=True, mtp_enabled=True, specprefill=None,
            specprefill_keep_pct=None, specprefill_threshold=None,
            ane_prefill_enabled=False, concurrency=2,
        )
        result = StreamResult(
            text="XENON", reasoning_text="", finish_reason="stop", ttft_ms=1500.0,
            e2e_ms=4000.0, usage={"prompt_tokens": 100, "completion_tokens": 1},
            raw_chunks=1,
        )
        rec = _record(args, "append", 1, result, "XENON", "fixture", {}, {}, 0, 0, 0,
                      wall_start=100.0, wall_end=104.0)
        self.assertEqual(rec["client_ttft_ms"], 1500.0)
        self.assertEqual(rec["wall_first_token"], 101.5)
        plain = _record(args, "cold", 1, result, "XENON", "fixture", {}, {}, 0, 0, 0)
        self.assertIsNone(plain["wall_first_token"])

    def test_record_defaults_to_concurrency_one_without_wall_clock(self):
        args = SimpleNamespace(
            arm="w1", context=32768, session_id="s1", runtime="mlx-serve",
            runtime_revision="v26.10.1", model="swift", model_revision="13839b7",
            cache_enabled=True, mtp_enabled=True, specprefill=None,
            specprefill_keep_pct=None, specprefill_threshold=None,
            ane_prefill_enabled=False,
        )
        result = StreamResult(
            text="XENON", reasoning_text="", finish_reason="stop", ttft_ms=10.0,
            e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 1},
            raw_chunks=1,
        )
        rec = _record(args, "cold", 1, result, "XENON", "fixture", {}, {}, 0, 0, 0)
        self.assertEqual(rec["concurrency"], 1)
        self.assertIsNone(rec["wall_start"])
        self.assertIsNone(rec["wall_end"])

    def test_prompt_salt_changes_the_system_prefix_but_keeps_prime_and_measure_aligned(self):
        plain = _base_messages("fixture", repeat=1)
        salted = _base_messages("fixture", repeat=1, salt="s3")
        self.assertEqual(plain[0]["content"], "You are a deterministic audit retrieval assistant. Cache probe trial 001.")
        self.assertNotEqual(plain[0]["content"], salted[0]["content"])
        self.assertIn("s3", salted[0]["content"])
        prime = _priming_messages("fixture", 1, salt="s3")
        measured = _messages_for_scenario("append", "fixture", "mutated", "suffix", 1, salt="s3")
        self.assertEqual(prime[0], measured[0])
        self.assertEqual(prime[1], measured[1])

    def test_parser_accepts_prompt_salt(self):
        base = ["--base-url", "http://x/v1", "--model", "m", "--runtime", "r",
                "--runtime-revision", "v", "--model-revision", "mr", "--arm", "a",
                "--session-id", "s", "--context", "32768", "--output", "/tmp/o.jsonl"]
        parser = cache_probe.build_parser()
        self.assertEqual(parser.parse_args(base).prompt_salt, "")
        self.assertEqual(parser.parse_args(base + ["--prompt-salt", "s3"]).prompt_salt, "s3")

    def test_parser_accepts_concurrency(self):
        base = ["--base-url", "http://x/v1", "--model", "m", "--runtime", "r",
                "--runtime-revision", "v", "--model-revision", "mr", "--arm", "a",
                "--session-id", "s", "--context", "32768", "--output", "/tmp/o.jsonl"]
        parser = cache_probe.build_parser()
        self.assertEqual(parser.parse_args(base).concurrency, 1)
        self.assertEqual(parser.parse_args(base + ["--concurrency", "2"]).concurrency, 2)

    def test_specprefill_request_options_are_sent_exactly(self):
        """Dropping a request override must make the runtime profile unobservable."""
        payload = _payload(
            "model", [{"role": "user", "content": "probe"}],
            specprefill=True, specprefill_keep_pct=0.40,
            specprefill_threshold=8192,
        )

        self.assertTrue(payload["specprefill"])
        self.assertEqual(payload["specprefill_keep_pct"], 0.40)
        self.assertEqual(payload["specprefill_threshold"], 8192)
    def test_warmup_is_bounded_but_keeps_xhigh(self):
        payload = _warmup_payload("model", "warmup fixture")

        self.assertEqual(payload["reasoning_effort"], "xhigh")
        self.assertEqual(payload["max_tokens"], 64)
        self.assertEqual(payload["messages"][-1]["content"], "warmup fixture")

    def test_cold_repeats_change_the_leading_system_prefix(self):
        first = _messages_for_scenario("cold", "fixture", "mutated", "suffix", 1)
        second = _messages_for_scenario("cold", "fixture", "mutated", "suffix", 2)

        self.assertNotEqual(first[0]["content"], second[0]["content"])
        self.assertEqual(first[1:], second[1:])

    def test_hot_repeats_are_independent_but_share_their_primed_prefix(self):
        first_prime = _priming_messages("fixture", 1)
        second_prime = _priming_messages("fixture", 2)
        first_append = _messages_for_scenario(
            "append", "fixture", "mutated", "suffix", 1
        )
        second_append = _messages_for_scenario(
            "append", "fixture", "mutated", "suffix", 2
        )

        self.assertNotEqual(first_prime[0]["content"], second_prime[0]["content"])
        self.assertEqual(first_append[: len(first_prime)], first_prime)
        self.assertEqual(second_append[: len(second_prime)], second_prime)

    def test_wrong_answer_keeps_the_head_of_the_answer_and_the_tail_of_the_reasoning(self):
        args = SimpleNamespace(
            arm="M", context=16384, session_id="session", runtime="oMLX",
            runtime_revision="v0.6.3rc2", model="awq5", model_revision="target",
            cache_enabled=True, mtp_enabled=True, specprefill=None,
            specprefill_keep_pct=None, specprefill_threshold=None,
            ane_prefill_enabled=False,
        )
        wrong = StreamResult(
            text="ARGON " + "x" * 900, reasoning_text="r" * 900 + "END", finish_reason="stop",
            ttft_ms=10.0, e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 300},
            raw_chunks=1,
        )
        right = StreamResult(
            text="XENON", reasoning_text="think", finish_reason="stop", ttft_ms=10.0,
            e2e_ms=20.0, usage={"prompt_tokens": 100, "completion_tokens": 1}, raw_chunks=1,
        )

        bad = _record(args, "cold", 1, wrong, "XENON", "fixture", {}, {}, 0, 0, 0)
        good = _record(args, "cold", 1, right, "XENON", "fixture", {}, {}, 0, 0, 0)

        self.assertFalse(bad["correct"])
        self.assertEqual(bad["content_head"], ("ARGON " + "x" * 900)[:500])
        self.assertEqual(bad["reasoning_tail"], ("r" * 900 + "END")[-300:])
        self.assertIsNone(good["content_head"])
        self.assertIsNone(good["reasoning_tail"])

    def test_max_tokens_option_sets_payload_record_and_fixture_reserve(self):
        with patch.object(cache_probe, "MAX_TOKENS", 8192):
            payload = _payload("model", [{"role": "user", "content": "probe"}])
            self.assertEqual(payload["max_tokens"], 8192)
            self.assertEqual(fixture_token_target(32768), 32768 - 8192 - 1536)
        self.assertEqual(fixture_token_target(32768), 27136)

    def test_max_tokens_flag_defaults_to_4096(self):
        self.assertEqual(cache_probe.build_parser().parse_args(
            ["--base-url", "u", "--model", "m", "--runtime", "r", "--runtime-revision", "v",
             "--model-revision", "m", "--arm", "A", "--session-id", "s", "--context", "32768",
             "--output", "o.jsonl"]).max_tokens, 4096)

    def test_prime_is_bounded_to_one_token_and_keeps_vendor_controls(self):
        payload = _prime_payload("model", _priming_messages("fixture", 1))

        self.assertEqual(payload["max_tokens"], 1)
        self.assertEqual(payload["reasoning_effort"], "xhigh")
        self.assertEqual(payload["temperature"], 0)

    def test_fixture_target_reserves_template_and_generation_headroom(self):
        self.assertEqual(fixture_token_target(8192), 2560)
        self.assertEqual(fixture_token_target(32768), 27136)

    def test_diagnostic_payload_keeps_vendor_reasoning_effort(self):
        payload = _payload("model", [{"role": "user", "content": "probe"}])

        self.assertEqual(payload["temperature"], 0)
        self.assertEqual(payload["reasoning_effort"], "xhigh")
        self.assertEqual(payload["max_tokens"], 4096)

    def test_performance_payload_accepts_the_official_vendor_sampling(self):
        """Ignoring a stage's sampling profile would invalidate performance data."""
        controls = {
            **cache_probe.SAMPLING_CONTROLS,
            "temperature": 1.0,
        }

        payload = _payload(
            "model",
            [{"role": "user", "content": "probe"}],
            sampling_controls=controls,
        )

        self.assertEqual(payload["temperature"], 1.0)
        self.assertEqual(payload["top_p"], 0.95)
        self.assertEqual(payload["top_k"], 20)
        self.assertEqual(payload["reasoning_effort"], "xhigh")

    def test_correctness_requires_visible_non_truncated_answer(self):
        hidden_only = StreamResult(
            text="",
            reasoning_text="the key is XENON",
            finish_reason="length",
            ttft_ms=1.0,
            e2e_ms=2.0,
            usage={},
            raw_chunks=2,
        )
        visible = StreamResult(
            text="XENON",
            reasoning_text="checked",
            finish_reason="stop",
            ttft_ms=1.0,
            e2e_ms=2.0,
            usage={},
            raw_chunks=2,
        )

        self.assertFalse(result_correct(hidden_only, "XENON"))
        self.assertTrue(result_correct(visible, "XENON"))

    def test_cache_ratio_is_bounded_and_handles_empty_prompt(self):
        self.assertEqual(cache_hit_ratio(900, 1000), 0.9)
        self.assertEqual(cache_hit_ratio(1200, 1000), 1.0)
        self.assertEqual(cache_hit_ratio(-10, 1000), 0.0)
        self.assertEqual(cache_hit_ratio(10, 0), 0.0)

    def test_append_keeps_existing_messages_unchanged(self):
        base = [{"role": "user", "content": "base"}]

        updated = scenario_messages("append", base, "suffix")

        self.assertEqual(updated[:1], base)
        self.assertEqual(updated[-1], {"role": "user", "content": "suffix"})
        self.assertEqual(base, [{"role": "user", "content": "base"}])

    def test_tool_turn_appends_matching_call_and_result_ids(self):
        updated = scenario_messages(
            "tool_turn", [{"role": "user", "content": "base"}], "value"
        )

        call_id = updated[-2]["tool_calls"][0]["id"]
        self.assertEqual(updated[-1]["tool_call_id"], call_id)
        self.assertEqual(updated[-1]["content"], "value")

    def test_cached_tokens_uses_openai_prompt_details(self):
        usage = {"prompt_tokens_details": {"cached_tokens": 31744}}

        self.assertEqual(cached_tokens_from_usage(usage), 31744)
        self.assertEqual(cached_tokens_from_usage({}), 0)

    def test_tokenizer_response_rejects_non_integer_tokens(self):
        self.assertEqual(token_ids_from_response({"tokens": [1, 2, 3]}), [1, 2, 3])

        with self.assertRaisesRegex(ValueError, "integer token IDs"):
            token_ids_from_response({"tokens": [1, "2", 3]})

    def test_missing_optional_metrics_endpoint_returns_empty_snapshot(self):
        error = HTTPError("http://example.test/metrics", 404, "Not Found", {}, None)
        with patch.object(cache_probe, "urlopen", side_effect=error):
            self.assertEqual(cache_probe._metrics_snapshot("http://example.test/metrics"), {})

    def test_mtplx_metrics_snapshot_normalizes_the_official_json_shape(self):
        """Treating MTPLX JSON as Prometheus would silently drop MTP telemetry."""
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return (
                    b'{"latest":{"drafted_tokens":20,"accepted_drafts":12,'
                    b'"verify_calls":7,"decode_tok_s":46.8}}'
                )

        with patch.object(cache_probe, "urlopen", return_value=Response()):
            metrics = cache_probe._metrics_snapshot(
                "http://127.0.0.1:8000/metrics", runtime="MTPLX"
            )

        self.assertEqual(metrics["mtplx.drafted_tokens"], 20)
        self.assertEqual(metrics["mtplx.accepted_tokens"], 12)
        self.assertEqual(metrics["mtplx.verification_steps"], 7)

    def test_mtp_acceptance_uses_request_delta_not_process_lifetime_totals(self):
        before = {
            "qwen_draft_tokens_accepted_total": 100.0,
            "qwen_draft_tokens_generated_total": 200.0,
        }
        after = {
            "qwen_draft_tokens_accepted_total": 112.0,
            "qwen_draft_tokens_generated_total": 220.0,
        }

        self.assertEqual(mtp_acceptance_from_snapshots(before, after), 0.6)

    def test_code_workload_has_a_deterministic_prompt_and_verifiable_result(self):
        encode = lambda text: text.split()
        fixture = build_code_fixture(80, encode)
        messages = _base_messages(fixture.text, fixture.question)

        self.assertIn("def rolling_checksum", fixture.text)
        self.assertNotIn("CODE-RESULT", fixture.text)
        self.assertNotIn(str(fixture.expected_result), messages[-1]["content"])
        self.assertIn('"rolling_checksum"', messages[-1]["content"])
        self.assertEqual(fixture.needles, ())

    def test_code_result_requires_the_derived_structured_value_not_an_echo(self):
        """The MTP code gate must parse a result, not find a disclosed marker."""
        good = StreamResult(
            text='{"rolling_checksum": 32896}', reasoning_text="", finish_reason="stop",
            ttft_ms=1.0, e2e_ms=2.0, usage={}, raw_chunks=1,
        )
        echo = StreamResult(
            text="CODE-RESULT-32896", reasoning_text="", finish_reason="stop",
            ttft_ms=1.0, e2e_ms=2.0, usage={}, raw_chunks=1,
        )

        self.assertEqual(code_result_verdict(good, 32896), (True, 32896))
        self.assertEqual(code_result_verdict(echo, 32896), (False, None))

    def test_main_code_mode_constructs_suffix_and_measurement_records_without_audit_needles(self):
        """K/L's real main path must not index an empty audit-needle tuple."""
        class Tokenizer:
            def __call__(self, text):
                return list(range(len(text.split())))

        response = StreamResult(
            text='{"rolling_checksum": 32896}', reasoning_text="", finish_reason="stop",
            ttft_ms=1.0, e2e_ms=2.0,
            usage={"prompt_tokens": 100, "completion_tokens": 1}, raw_chunks=1,
        )
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "code.jsonl"
            argv = [
                "cache_probe.py", "--base-url", "http://example.test/v1",
                "--model", "awq5", "--runtime", "oMLX",
                "--runtime-revision", "v0.6.3rc2", "--model-revision", "target",
                "--arm", "L", "--session-id", "code-session", "--context", "8192",
                "--content-class", "code", "--repeat", "1", "--output", str(output),
                "--tokenizer-path", "/models/awq5",
                "--api-model", "local-awq5-revision",
            ]
            with patch.object(cache_probe, "LocalTokenizer", return_value=Tokenizer()) as local_tokenizer, \
                patch.object(cache_probe, "stream_chat", return_value=response) as chat, \
                patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cache_probe.main(), 0)
                local_tokenizer.assert_called_once_with(Path("/models/awq5"), False)
                self.assertTrue(all(call.args[1]["model"] == "local-awq5-revision" for call in chat.call_args_list))
                self.assertEqual(chat.call_count, 10)

            records = [json.loads(line) for line in output.read_text().splitlines()]
        self.assertEqual(len(records), 5)
        self.assertTrue(all(record["model_id"] == "awq5" for record in records))
        self.assertTrue(all(record["code_result_verdict"] for record in records))


    def _run_main_capturing_chat(self, extra_argv):
        class Tokenizer:
            def __call__(self, text):
                return list(range(len(text.split())))

        response = StreamResult(
            text='{"rolling_checksum": 32896}', reasoning_text="", finish_reason="stop",
            ttft_ms=1.0, e2e_ms=2.0,
            usage={"prompt_tokens": 100, "completion_tokens": 1}, raw_chunks=1,
        )
        with tempfile.TemporaryDirectory() as directory:
            argv = [
                "cache_probe.py", "--base-url", "http://example.test/v1",
                "--model", "m", "--runtime", "MTPLX",
                "--runtime-revision", "v", "--model-revision", "r",
                "--arm", "m1h", "--session-id", "run1", "--context", "8192",
                "--content-class", "code", "--repeat", "1",
                "--output", str(Path(directory) / "o.jsonl"),
                "--tokenizer-path", "/models/m", *extra_argv,
            ]
            with patch.object(cache_probe, "LocalTokenizer", return_value=Tokenizer()), \
                patch.object(cache_probe, "stream_chat", return_value=response) as chat, \
                patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cache_probe.main(), 0)
        return chat.call_args_list

    def test_session_header_is_per_conversation_and_shared_by_prime_and_measured(self):
        calls = self._run_main_capturing_chat(["--session-header", "x-mtplx-session-id"])
        sent = [(call.kwargs.get("headers") or {}).get("x-mtplx-session-id") for call in calls]
        # The warmup has no header; cold is 1 request; the other scenarios are a prime and a measured request.
        self.assertIsNone(sent[0])
        self.assertEqual(sent[1], "run1-cold-1")
        self.assertEqual(sent[2], sent[3])
        self.assertTrue(sent[2].startswith("run1-") and sent[2].endswith("-1"))
        self.assertEqual(len(set(sent[1:])), 5)

    def test_no_session_header_by_default(self):
        calls = self._run_main_capturing_chat([])
        self.assertTrue(all(not call.kwargs.get("headers") for call in calls))


    def test_prime_max_tokens_defaults_to_one(self):
        calls = self._run_main_capturing_chat([])
        # The calls: warmup, cold, then (prime, measured) per scenario.
        self.assertEqual(calls[2].args[1]["max_tokens"], 1)

    def test_prime_max_tokens_flag_changes_only_the_prime(self):
        calls = self._run_main_capturing_chat(["--prime-max-tokens", "64"])
        self.assertEqual(calls[2].args[1]["max_tokens"], 64)
        self.assertNotEqual(calls[3].args[1]["max_tokens"], 64)


    def _run_main_records(self, extra_argv):
        class Tokenizer:
            def __call__(self, text):
                return list(range(len(text.split())))

        response = StreamResult(
            text='{"rolling_checksum": 32896}', reasoning_text="", finish_reason="stop",
            ttft_ms=1.0, e2e_ms=2.0,
            usage={"prompt_tokens": 100, "completion_tokens": 1}, raw_chunks=1,
        )
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "o.jsonl"
            argv = [
                "cache_probe.py", "--base-url", "http://example.test/v1",
                "--model", "m", "--runtime", "MTPLX",
                "--runtime-revision", "v", "--model-revision", "r",
                "--arm", "m1", "--session-id", "run1", "--context", "8192",
                "--content-class", "code", "--repeat", "1",
                "--output", str(output), "--tokenizer-path", "/models/m", *extra_argv,
            ]
            with patch.object(cache_probe, "LocalTokenizer", return_value=Tokenizer()), \
                patch.object(cache_probe, "stream_chat", return_value=response), \
                patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cache_probe.main(), 0)
            return [json.loads(line) for line in output.read_text().splitlines()]

    def test_records_carry_prime_max_tokens(self):
        self.assertTrue(all(r["prime_max_tokens"] == 1 for r in self._run_main_records([])))
        records = self._run_main_records(["--prime-max-tokens", "64"])
        self.assertTrue(all(r["prime_max_tokens"] == 64 for r in records))


if __name__ == "__main__":
    unittest.main()


class ParserHelpTest(unittest.TestCase):
    def test_help_strings_format(self):
        # Python 3.14 argparse rejects a bare "%" in a help string at add_argument time.
        self.assertIn("--scenario-repeats", cache_probe.build_parser().format_help())


def test_wait_for_start_marks_ready_then_waits_for_the_start_file(tmp_path):
    # Review finding: a 256K stream built its fixture for 221 s while the 32K stream ran alone.
    import threading
    import time
    from cache_probe import wait_for_start

    ready, start = tmp_path / "s1.ready", tmp_path / "start"
    seen = {}

    def opener():
        while not ready.exists():
            time.sleep(0.01)
        seen["ready_before_start"] = not start.exists()
        start.touch()

    threading.Thread(target=opener).start()
    assert wait_for_start(ready, start, timeout=5, poll=0.01) is True
    assert seen["ready_before_start"] is True


def test_wait_for_start_gives_up_after_timeout(tmp_path):
    from cache_probe import wait_for_start

    assert wait_for_start(tmp_path / "r", tmp_path / "never", timeout=0.05, poll=0.01) is False


def test_parser_accepts_start_barrier_files():
    base = ["--base-url", "http://x/v1", "--model", "m", "--runtime", "r",
            "--runtime-revision", "v", "--model-revision", "mr", "--arm", "a",
            "--session-id", "s", "--context", "32768", "--output", "/tmp/o.jsonl"]
    args = cache_probe.build_parser().parse_args(base + ["--ready-file", "/tmp/r", "--start-file", "/tmp/s"])
    assert str(args.ready_file) == "/tmp/r" and str(args.start_file) == "/tmp/s"

def test_the_tokenizer_runs_no_code_of_the_model_by_default(monkeypatch, tmp_path):
    seen = []

    class AutoTokenizer:
        @staticmethod
        def from_pretrained(path, **options):
            seen.append(options["trust_remote_code"])

    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(AutoTokenizer=AutoTokenizer))
    cache_probe.LocalTokenizer(tmp_path)
    cache_probe.LocalTokenizer(tmp_path, trust_remote_code=True)
    assert seen == [False, True]


def run_and_record_parts(monkeypatch, tmp_path, answers, *options):
    """main() with a fake model, and the parts that it announces. `answers` gives the result of each request, or raises it."""
    events, build = [], cache_probe.build_code_fixture
    monkeypatch.setattr(cache_probe, "announce", lambda key, **part: events.append((key, part)))
    monkeypatch.setattr(cache_probe, "build_code_fixture", lambda *a: (events.append("fixture"), build(*a))[1])
    monkeypatch.setattr(cache_probe, "LocalTokenizer", lambda *a: lambda text: list(range(len(text.split()))))
    monkeypatch.setattr(cache_probe, "stream_chat", answers)
    monkeypatch.setattr(sys, "argv", [
        "cache_probe.py", "--base-url", "http://x/v1", "--model", "m", "--runtime", "r", "--runtime-revision", "v",
        "--model-revision", "w", "--arm", "a", "--session-id", "s1", "--context", "8192", "--content-class", "code",
        "--repeat", "1", "--output", str(tmp_path / "o.jsonl"), "--tokenizer-path", "/m", *options])
    code = cache_probe.main()
    return events, code


ANSWER = StreamResult(text='{"rolling_checksum": 32896}', reasoning_text="", finish_reason="stop", ttft_ms=1.0, e2e_ms=2.0,
                      usage={"prompt_tokens": 100, "completion_tokens": 1}, raw_chunks=1)


def test_each_scenario_and_repeat_is_a_part(monkeypatch, tmp_path):
    events, code = run_and_record_parts(monkeypatch, tmp_path, lambda *a, **k: ANSWER,
                                        "--scenarios", "cold,append", "--scenario-repeats", "append=2")
    assert code == 0 and events == [
        ("s1", {"plan": ["cold", "append", "append"], "current": None, "done": 0}), "fixture",  # the prompts can take minutes
        ("s1", {"current": "cold", "done": 0}), ("s1", {"current": "append", "done": 1}),
        ("s1", {"current": "append", "done": 2}), ("s1", {"current": None, "done": 3})]


def test_a_lost_server_ends_the_parts(monkeypatch, tmp_path):
    from urllib.error import URLError
    answers = iter([ANSWER])

    def stream_chat(*_, **__):
        try:
            return next(answers)  # the warmup
        except StopIteration:
            raise URLError("refused") from None

    events, code = run_and_record_parts(monkeypatch, tmp_path, stream_chat, "--scenarios", "cold,append")
    assert code == 3 and events[-1] == ("s1", {"current": None, "done": 1})


def test_the_probe_writes_its_parts_in_the_run_index(monkeypatch, tmp_path):
    import state
    monkeypatch.setenv("BENCH_STATE", str(tmp_path / "camp/logs/state.json"))
    monkeypatch.setenv("BENCH_STEP", "p1-a")
    announce = cache_probe.announce
    assert announce is state.announce
    events, _ = run_and_record_parts(monkeypatch, tmp_path, lambda *a, **k: ANSWER, "--scenarios", "cold")
    for event in events:
        if event != "fixture":
            announce(event[0], **event[1])
    index = json.loads((tmp_path / "camp/logs/state.json").read_text())
    assert index["steps"][0]["parts"] == {"s1": {"plan": ["cold"], "current": None, "done": 1}}

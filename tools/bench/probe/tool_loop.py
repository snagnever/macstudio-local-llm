#!/usr/bin/env python3
"""One session of tool calls: read, search, test and record, in turns. One JSONL record per turn, then a "verdict" record.

A turn is right when the model sends a valid call. The verdict also needs every tool and the final values. The session stops at
the first wrong turn, and the full reply goes to logs/tool-loop/ beside the results folder. Exit 2 when the verdict is wrong.
With --turns 4, a session is one full cycle, the form that the campaigns use.

usage: tool_loop.py --help. Run it through ../with_server.py (../README.md).
"""
import argparse
import json
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cache_probe import (
    SAMPLING_CONTROLS,
    _quant_label,
    announce,
    cache_hit_ratio,
    cached_tokens_from_usage,
)
from metrics import normalize_server_measurements, parse_prometheus
from sse_client import resolve_timeout


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_fixture",
            "description": "Read a deterministic campaign fixture.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_fixture",
            "description": "Search the deterministic campaign fixture.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_fixture_test",
            "description": "Run a named deterministic fixture test.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_result",
            "description": "Record one deterministic result.",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {"type": "string"},
                    "value": {"type": "string"},
                },
                "required": ["key", "value"],
                "additionalProperties": False,
            },
        },
    },
]

REQUIRED_ARGUMENTS = {
    "read_fixture": ("path",),
    "search_fixture": ("query",),
    "run_fixture_test": ("name",),
    "record_result": ("key", "value"),
}

EXPECTED_FINAL_VALUES = (
    "XENON-7592-FALCON",
    "ARGON-1844-EMBER",
    "NEON-6301-ORBIT",
    "RECORDED",
)


def build_tools() -> list[dict[str, Any]]:
    return deepcopy(TOOLS)


def append_tool_exchange(
    messages: list[dict[str, Any]],
    assistant_message: dict[str, Any],
    tool_result: str,
) -> list[dict[str, Any]]:
    updated = deepcopy(messages)
    preserved = deepcopy(assistant_message)
    updated.append(preserved)
    tool_call = preserved["tool_calls"][0]
    updated.append(
        {
            "role": "tool",
            "tool_call_id": tool_call["id"],
            "content": tool_result,
        }
    )
    return updated


def parse_tool_arguments(name: str, raw_arguments: str) -> dict[str, str]:
    try:
        arguments = json.loads(raw_arguments)
    except json.JSONDecodeError as error:
        raise ValueError("tool arguments must be a valid JSON object") from error
    if not isinstance(arguments, dict):
        raise ValueError("tool arguments must be a valid JSON object")

    required = REQUIRED_ARGUMENTS.get(name)
    if required is None:
        raise ValueError(f"unknown tool: {name}")
    missing = [key for key in required if key not in arguments]
    if missing:
        raise ValueError(f"{name} requires: {', '.join(missing)}")
    unexpected = sorted(set(arguments) - set(required))
    if unexpected:
        raise ValueError(f"unexpected arguments: {', '.join(unexpected)}")
    if not all(isinstance(arguments[key], str) for key in required):
        raise ValueError("tool argument values must be strings")
    return arguments


def execute_fixture_tool(name: str, arguments: dict[str, str], turn: int) -> str:
    if name == "read_fixture":
        return f"read:{arguments['path']}:XENON-7592-FALCON:turn-{turn:02d}"
    if name == "search_fixture":
        return f"search:{arguments['query']}:ARGON-1844-EMBER:turn-{turn:02d}"
    if name == "run_fixture_test":
        return f"test:{arguments['name']}:NEON-6301-ORBIT:PASS:turn-{turn:02d}"
    if name == "record_result":
        return (
            f"RECORDED:{arguments['key']}={arguments['value']}:turn-{turn:02d}"
        )
    raise ValueError(f"unknown tool: {name}")


def _chat_once(
    base_url: str, payload: dict[str, Any], timeout_s: int
) -> tuple[dict[str, Any], dict[str, Any], Optional[str]]:
    request = Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=timeout_s) as response:
        body = json.load(response)
    choices = body.get("choices") or []
    if not choices or not isinstance(choices[0].get("message"), dict):
        raise ValueError("chat response must contain choices[0].message")
    return choices[0]["message"], body.get("usage") or {}, choices[0].get("finish_reason")


def _flatten_json_metrics(
    value: Any, *, prefix: str, result: dict[str, float]
) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _flatten_json_metrics(
                child, prefix=f"{prefix}.{key}" if prefix else key, result=result
            )
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        result[prefix] = float(value)


def _metrics_snapshot(
    url: Optional[str], runtime: Optional[str] = None
) -> dict[str, float]:
    if not url:
        return {}
    try:
        with urlopen(url, timeout=10) as response:
            text = response.read().decode("utf-8")
    except HTTPError as error:
        if error.code in (404, 405):
            return {}
        raise
    if runtime in {"mlx-dspark", "MTPLX"}:
        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise ValueError(f"{runtime} /metrics must return a JSON object")
        if runtime == "MTPLX":
            payload = payload.get("latest") or {}
            if not isinstance(payload, dict):
                raise ValueError("MTPLX /metrics latest must be a JSON object")
        result: dict[str, float] = {}
        prefix = "mlx_dspark" if runtime == "mlx-dspark" else "mtplx"
        _flatten_json_metrics(payload, prefix=prefix, result=result)
        if runtime == "MTPLX":
            aliases = {
                "accepted_drafts": "accepted_tokens",
                "verify_calls": "verification_steps",
            }
            for source, target in aliases.items():
                value = payload.get(source)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    result[f"mtplx.{target}"] = float(value)
        return result
    return parse_prometheus(text)


def _initial_messages() -> list[dict[str, Any]]:
    return [
        {
            "role": "system",
            "content": (
                "You are running a deterministic 20-turn tool protocol. "
                "Call exactly one tool per turn. Cycle in this exact order: "
                "read_fixture, search_fixture, run_fixture_test, record_result. "
                "Use short string arguments and never call the same tool twice in a row. "
                "Preserve all prior reasoning and tool results."
            ),
        },
        {
            "role": "user",
            "content": (
                "Begin the protocol. Use audit.txt, query verified key, test cache, "
                "and record key=cache with value=pass."
            ),
        },
    ]


def _tool_payload(
    model: str,
    messages: list[dict[str, Any]],
    *,
    specprefill: Optional[bool] = None,
    specprefill_keep_pct: Optional[float] = None,
    specprefill_threshold: Optional[int] = None,
    sampling_controls: Optional[dict[str, Any]] = None,
    max_tokens: int = 512,
) -> dict[str, Any]:
    payload = {
        "model": model,
        "messages": messages,
        "tools": build_tools(),
        "tool_choice": "required",
        "max_tokens": max_tokens,
        **(sampling_controls or SAMPLING_CONTROLS),
    }
    if specprefill is not None:
        payload["specprefill"] = specprefill
    if specprefill_keep_pct is not None:
        payload["specprefill_keep_pct"] = specprefill_keep_pct
    if specprefill_threshold is not None:
        payload["specprefill_threshold"] = specprefill_threshold
    return payload


def _final_payload(
    model: str,
    messages: list[dict[str, Any]],
    *,
    specprefill: Optional[bool] = None,
    specprefill_keep_pct: Optional[float] = None,
    specprefill_threshold: Optional[int] = None,
    sampling_controls: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    final_messages = deepcopy(messages)
    final_messages.append(
        {
            "role": "user",
            "content": (
                "Finish without calling a tool. Quote each of the four observed result "
                "markers by its complete identifier, exactly and verbatim as it appeared "
                "in the tool results: the full XENON, ARGON, and NEON identifiers "
                "(each with its number-and-word suffix) and the RECORDED marker. Do not "
                "abbreviate them to the short names, summarize, or write 'all passed'."
            ),
        }
    )
    # With 1024, the reasoning at effort xhigh left no room: the model had the right IDs, but the content was
    # cut before it wrote them.
    payload = {
        "model": model,
        "messages": final_messages,
        "max_tokens": 4096,
        **(sampling_controls or SAMPLING_CONTROLS),
    }
    if specprefill is not None:
        payload["specprefill"] = specprefill
    if specprefill_keep_pct is not None:
        payload["specprefill_keep_pct"] = specprefill_keep_pct
    if specprefill_threshold is not None:
        payload["specprefill_threshold"] = specprefill_threshold
    return payload


def _dump_debug(output: Path, name: str, data: dict[str, Any]) -> None:
    try:
        debug_dir = output.parent.parent / "logs" / "tool-loop"
        debug_dir.mkdir(parents=True, exist_ok=True)
        (debug_dir / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def _write_record(output, record: dict[str, Any]) -> None:
    serialized = json.dumps(record, sort_keys=True)
    output.write(serialized + "\n")
    output.flush()
    print(serialized, flush=True)


def sampling_record_fields(controls: dict[str, Any]) -> dict[str, Any]:
    return {
        key: controls.get(key)
        for key in (
            "temperature",
            "top_p",
            "top_k",
            "min_p",
            "presence_penalty",
            "frequency_penalty",
            "repetition_penalty",
            "reasoning_effort",
        )
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run one session of the deterministic tool protocol."
    )
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--api-model")
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--runtime-revision", required=True)
    parser.add_argument("--model-revision", required=True)
    parser.add_argument("--arm", required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--metrics-url")
    parser.add_argument("--turns", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=resolve_timeout(None))
    # Per tool turn. 512 is the historical probe cap; a long reasoning turn can stop at it before the call.
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--cache-enabled", action="store_true")
    parser.add_argument("--mtp-enabled", action="store_true")
    parser.add_argument("--specprefill", type=lambda value: value.lower() == "true")
    parser.add_argument("--specprefill-keep-pct", type=float)
    parser.add_argument("--specprefill-threshold", type=int)
    parser.add_argument("--specprefill-draft-model")
    parser.add_argument("--specprefill-draft-revision")
    parser.add_argument("--context", type=int, default=65536)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--warmup-id", default="tool-loop-warmup-v1")
    parser.add_argument(
        "--temperature", type=float, default=SAMPLING_CONTROLS["temperature"]
    )
    parser.add_argument("--top-p", type=float, default=SAMPLING_CONTROLS["top_p"])
    parser.add_argument("--top-k", type=int, default=SAMPLING_CONTROLS["top_k"])
    parser.add_argument(
        "--reasoning-effort", default=SAMPLING_CONTROLS["reasoning_effort"]
    )
    # Some agent harnesses (Crush) send frequency_penalty 1; mlx-serve 26.10.2 mapped it wrongly (#912).
    parser.add_argument(
        "--frequency-penalty", type=float, default=SAMPLING_CONTROLS["frequency_penalty"]
    )
    # Left out, these keep the SAMPLING_CONTROLS value of the request; given, they replace it.
    parser.add_argument("--min-p", type=float, default=None)
    parser.add_argument("--presence-penalty", type=float, default=None)
    parser.add_argument("--repetition-penalty", type=float, default=None)
    return parser


def sampling_controls_from_args(args: argparse.Namespace) -> dict[str, Any]:
    controls = {
        **SAMPLING_CONTROLS,
        "temperature": args.temperature,
        "top_p": args.top_p,
        "top_k": args.top_k,
        "frequency_penalty": args.frequency_penalty,
        "reasoning_effort": args.reasoning_effort,
    }
    for key in ("min_p", "presence_penalty", "repetition_penalty"):
        if getattr(args, key) is not None:
            controls[key] = getattr(args, key)
    return controls


def main() -> int:
    args = build_parser().parse_args()
    if args.turns <= 0:
        raise SystemExit("--turns must be positive")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    api_model = args.api_model or args.model
    sampling_controls = sampling_controls_from_args(args)

    messages = _initial_messages()
    last_tool: Optional[str] = None
    consecutive = 0
    seen_tools: set[str] = set()
    run_failed = False
    finished = 0
    announce(args.session_id, plan=[*(f"turn {n}" for n in range(1, args.turns + 1)), "final"], current=None, done=0)

    with args.output.open("a", encoding="utf-8") as output:
        for turn in range(1, args.turns + 1):
            announce(args.session_id, current=f"turn {turn}", done=finished)
            before = _metrics_snapshot(args.metrics_url, args.runtime)
            started = time.perf_counter()
            wall_start = time.time()
            error: Optional[str] = None
            assistant_message: dict[str, Any] = {}
            usage: dict[str, Any] = {}
            arguments_valid = False
            reasoning_preserved = False
            tool_name: Optional[str] = None
            finish_reason: Optional[str] = None

            try:
                assistant_message, usage, finish_reason = _chat_once(
                    args.base_url,
                    _tool_payload(
                        api_model,
                        messages,
                        specprefill=args.specprefill,
                        specprefill_keep_pct=args.specprefill_keep_pct,
                        specprefill_threshold=args.specprefill_threshold,
                        sampling_controls=sampling_controls,
                        max_tokens=args.max_tokens,
                    ),
                    args.timeout,
                )
                tool_calls = assistant_message.get("tool_calls") or []
                if len(tool_calls) < 1:
                    raise ValueError("each turn must contain at least one tool call")
                # Accept extra tool calls or interleaved text at temperature=1.0: keep
                # the first call and drop the rest so the conversation stays well-formed
                # (one tool result per retained call).
                if len(tool_calls) > 1:
                    assistant_message = {**assistant_message, "tool_calls": [tool_calls[0]]}
                function = tool_calls[0].get("function") or {}
                tool_name = function.get("name")
                if not isinstance(tool_name, str):
                    raise ValueError("tool call must contain a function name")
                arguments = parse_tool_arguments(
                    tool_name, function.get("arguments") or ""
                )
                arguments_valid = True
                tool_result = execute_fixture_tool(tool_name, arguments, turn)
                updated = append_tool_exchange(messages, assistant_message, tool_result)
                reasoning_preserved = (
                    updated[-2].get("reasoning_content")
                    == assistant_message.get("reasoning_content")
                )
                messages = updated
            except Exception as caught:
                error = f"{type(caught).__name__}: {caught}"

            elapsed_ms = (time.perf_counter() - started) * 1000
            after = _metrics_snapshot(args.metrics_url, args.runtime)
            server = normalize_server_measurements(usage, before, after)
            prompt_tokens = int(usage.get("prompt_tokens") or 0)
            cached_tokens = cached_tokens_from_usage(usage)
            if tool_name == last_tool:
                consecutive += 1
            elif tool_name:
                consecutive = 1
            else:
                consecutive = 0
            if tool_name:
                seen_tools.add(tool_name)
            last_tool = tool_name
            response_empty = not (
                assistant_message.get("content")
                or assistant_message.get("reasoning_content")
                or assistant_message.get("tool_calls")
            )
            correct = (
                error is None
                and arguments_valid
                and reasoning_preserved
                and not response_empty
                and consecutive <= 3
            )
            record = {
                "schema_version": 3,
                "record_type": "tool_turn",
                "run_id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                "session_id": args.session_id,
                "runtime": args.runtime,
                "runtime_revision": args.runtime_revision,
                "model_id": args.model,
                "model_revision": args.model_revision,
                "quant": _quant_label(args.model),
                "arm": args.arm,
                "context_target": args.context,
                "cache_enabled": args.cache_enabled,
                "mtp_enabled": args.mtp_enabled,
                "specprefill_enabled": bool(args.specprefill),
                "specprefill_draft_model": args.specprefill_draft_model,
                "specprefill_draft_revision": args.specprefill_draft_revision,
                "specprefill_keep_pct": args.specprefill_keep_pct,
                "specprefill_threshold": args.specprefill_threshold,
                "specprefill_selected_tokens": server["specprefill_selected_tokens"],
                "specprefill_scored_tokens": server["specprefill_scored_tokens"],
                "specprefill_draft_ms": server["specprefill_draft_ms"],
                "specprefill_target_ms": server["specprefill_target_ms"],
                "static_prefix_cached_tokens": server["static_prefix_cached_tokens"],
                "ane_prefill_enabled": False,
                "ane_prefill_tuned": server["ane_prefill_tuned"],
                "content_class": "tool_loop",
                "prompt_identity": "tool-loop-v1",
                "concurrency": args.concurrency,
                "warmup_id": args.warmup_id,
                **sampling_record_fields(sampling_controls),
                "turn": turn,
                "tool_name": tool_name,
                "tool_arguments_valid": arguments_valid,
                "consecutive_same_tool": consecutive,
                "prompt_tokens": prompt_tokens,
                "cached_tokens": cached_tokens,
                "cache_hit_ratio": cache_hit_ratio(cached_tokens, prompt_tokens),
                "elapsed_ms": elapsed_ms,
                "wall_start": wall_start,
                "wall_end": wall_start + elapsed_ms / 1000,
                "reasoning_preserved": reasoning_preserved,
                "response_empty": response_empty,
                "correct": correct,
                "finish_reason": finish_reason,
                "completion_tokens": int(usage.get("completion_tokens") or 0),
                "metrics_available": bool(before),
                "ane_compiled_mlp_layers": server["ane_compiled_mlp_layers"],
                "ane_compiled_gdn_layers": server["ane_compiled_gdn_layers"],
                "ane_executed_operations": server["ane_executed_operations"],
                "prompt_work_mode": server["prompt_work_mode"],
                "speculation_mode": server["speculation_mode"],
                "drafter_id": server["drafter_id"],
                "drafter_revision": server["drafter_revision"],
                "draft_cap_policy": server["draft_cap_policy"],
                "draft_cap_resolved": server["draft_cap_resolved"],
                "drafted_tokens": server["drafted_tokens"],
                "accepted_tokens": server["accepted_tokens"],
                "accept_length": server["accept_length"],
                "verification_steps": server["verification_steps"],
                "decode_speedup_vs_baseline": None,
                "machine_roofline_tps": server["machine_roofline_tps"],
                "decode_roofline_ratio": server["decode_roofline_ratio"],
                "ram_peak_gb": None,
                "swap_delta_gb": None,
                "gpu_temp_start_c": None,
                "gpu_temp_peak_c": None,
                "error": error,
            }
            _write_record(output, record)
            finished += 1
            if not correct:
                # Diagnostic dump of the failed turn (logs/, never results/): shows whether the
                # model answered in text, stopped at max_tokens inside its reasoning, or sent a
                # malformed call.
                _dump_debug(
                    args.output,
                    f"{args.session_id}-turn{turn}-fail.json",
                    {"finish_reason": finish_reason, "usage": usage, "error": error,
                     "message": assistant_message},
                )
                run_failed = True
                break

        if not run_failed:
            announce(args.session_id, current="final", done=finished)
        final_text = ""
        final_usage: dict[str, Any] = {}
        final_start = time.time()
        final_error: Optional[str] = None
        if not run_failed:
            try:
                final_message, final_usage, _ = _chat_once(
                    args.base_url,
                    _final_payload(
                        api_model,
                        messages,
                        specprefill=args.specprefill,
                        specprefill_keep_pct=args.specprefill_keep_pct,
                        specprefill_threshold=args.specprefill_threshold,
                        sampling_controls=sampling_controls,
                    ),
                    args.timeout,
                )
                # The IDs count in the content and in the reasoning: at effort xhigh the model sometimes ends them in
                # the reasoning and the content is cut. Reading only the content would fail a right answer.
                final_text = "\n".join(
                    part for part in (
                        final_message.get("content"),
                        final_message.get("reasoning_content"),
                    ) if part
                )
                # Diagnostic dump: full final message (content and reasoning) goes to
                # logs/, never to results/. Lets us see whether missing final values
                # landed in reasoning_content vs content vs were truly absent.
                try:
                    debug_dir = args.output.parent.parent / "logs" / "tool-loop"
                    debug_dir.mkdir(parents=True, exist_ok=True)
                    (debug_dir / f"{args.session_id}-final.json").write_text(
                        json.dumps(final_message, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                except OSError:
                    pass
            except Exception as caught:
                final_error = f"{type(caught).__name__}: {caught}"

        missing_values = [
            value for value in EXPECTED_FINAL_VALUES if value not in final_text
        ]
        missing_tools = sorted(set(REQUIRED_ARGUMENTS) - seen_tools)
        verdict_passed = not run_failed and not final_error and not missing_values and not missing_tools
        verdict = {
            "schema_version": 3,
            "record_type": "verdict",
            "session_id": args.session_id,
            "runtime": args.runtime,
            "runtime_revision": args.runtime_revision,
            "model_id": args.model,
            "model_revision": args.model_revision,
            "quant": _quant_label(args.model),
            "arm": args.arm,
            "context_target": args.context,
            "mtp_enabled": args.mtp_enabled,
            "specprefill_enabled": bool(args.specprefill),
            "specprefill_draft_model": args.specprefill_draft_model,
            "specprefill_draft_revision": args.specprefill_draft_revision,
            "specprefill_keep_pct": args.specprefill_keep_pct,
            "specprefill_threshold": args.specprefill_threshold,
            "specprefill_selected_tokens": None,
            "specprefill_scored_tokens": None,
            "specprefill_draft_ms": None,
            "specprefill_target_ms": None,
            "static_prefix_cached_tokens": None,
            "ane_prefill_enabled": False,
            "ane_prefill_tuned": None,
            "ane_compiled_mlp_layers": None,
            "ane_compiled_gdn_layers": None,
            "ane_executed_operations": None,
            "prompt_work_mode": None,
            "speculation_mode": None,
            "drafter_id": None,
            "drafter_revision": None,
            "draft_cap_policy": None,
            "draft_cap_resolved": None,
            "drafted_tokens": None,
            "accepted_tokens": None,
            "accept_length": None,
            "verification_steps": None,
            "decode_speedup_vs_baseline": None,
            "machine_roofline_tps": None,
            "decode_roofline_ratio": None,
            "content_class": "tool_loop",
            "prompt_identity": "tool-loop-v1",
            "concurrency": args.concurrency,
            "warmup_id": args.warmup_id,
            **sampling_record_fields(sampling_controls),
            "ram_peak_gb": None,
            "swap_delta_gb": None,
            "gpu_temp_start_c": None,
            "gpu_temp_peak_c": None,
            "turns_requested": args.turns,
            # The time and the tokens of the final request only: each turn has its own record.
            "wall_start": final_start,
            "wall_end": time.time(),
            "prompt_tokens": int(final_usage.get("prompt_tokens") or 0),
            "completion_tokens": int(final_usage.get("completion_tokens") or 0),
            "tools_seen": sorted(seen_tools),
            "missing_tools": missing_tools,
            "missing_final_values": missing_values,
            "correct": verdict_passed,
            "error": final_error,
        }
        _write_record(output, verdict)
    announce(args.session_id, current=None, done=finished if run_failed else finished + 1)

    return 0 if verdict_passed else 2


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Generate isolated, versioned oMLX state for the Qwen3.8 campaign."""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
from pathlib import Path
from typing import Any


GLOBAL_SETTINGS_VERSION = "1.0"
MODEL_SETTINGS_VERSION = 1
# model_settings.json schema version ({"version": N, "models": {...}}) that
# each oMLX release line reads back, keyed by the release's "major.minor".
# Verified 2026-09-13 by loading a generated model_settings.json (version 1,
# per-model "qwen4_ple_ssd_offload") straight into each release's own
# omlx.model_settings.ModelSettingsManager: 0.6.4 and 0.7.0.dev2 both read
# SETTINGS_VERSION = 1 and the same per-model key/shape (see
# bench/qwen38-flashnext-daily-driver-2026-09/results/c3-dev2-ple-config.md).
# An oMLX line not listed here has not been checked against this generator's
# output -- fail loudly instead of silently writing a file that line's
# ModelSettingsManager might refuse or misread.
MODEL_SETTINGS_VERSION_BY_OMLX_LINE = {
    "0.6": 1,
    "0.7": 1,
    # Read 2026-12-22 from omlx/model_settings.py at tag v0.8.8: SETTINGS_VERSION = 4,
    # same {"version", "models"} envelope. A file below 4 loses the DFlash values on
    # load (bench/nemochonk-omlx-2026-12/results/etapa0-omlx-08-schema.md).
    "0.8": 4,
}


def model_settings_version_for(omlx_version: str | None) -> int:
    """Resolve the model_settings.json "version" int for a target oMLX release.

    ``omlx_version`` is the free-form version string reported by
    ``omlx --version`` / pinned in config (e.g. "v0.6.3rc2", "0.7.0.dev2").
    Returns the default MODEL_SETTINGS_VERSION when no version is known
    (preserves prior behavior for callers that don't pass one); raises when
    a version IS given but its release line has not been verified above.
    """
    if not omlx_version:
        return MODEL_SETTINGS_VERSION
    normalized = omlx_version.strip().lstrip("vV")
    line = ".".join(normalized.split(".")[:2])
    try:
        return MODEL_SETTINGS_VERSION_BY_OMLX_LINE[line]
    except KeyError as exc:
        raise ValueError(
            f"omlx_config.py has not verified the model_settings.json schema "
            f"for oMLX {omlx_version!r} (release line {line!r}); confirm the "
            "schema against that release's omlx.model_settings before adding "
            "it to MODEL_SETTINGS_VERSION_BY_OMLX_LINE"
        ) from exc


ANE_BOOL_FIELDS = frozenset(
    {
        "qwen35_ane_prefill_enabled",
        "qwen35_ane_prefill_dual_ane",
        "qwen35_ane_prefill_gdn",
        "qwen35_ane_prefill_cpu_enabled",
        "qwen35_ane_prefill_cpu_shared_resource",
    }
)
ANE_INT_RANGES = {
    "qwen35_ane_prefill_sequence_length": (1024, None),
    "qwen35_ane_prefill_max_layers": (1, None),
    "qwen35_ane_prefill_gdn_max_layers": (0, None),
    "qwen35_ane_prefill_cpu_threads": (0, 64),
}
ANE_FLOAT_RANGES = {
    "qwen35_ane_prefill_fraction": (0.05, 0.90),
    "qwen35_ane_prefill_gdn_fraction": (0.05, 0.90),
    "qwen35_ane_prefill_cpu_fraction": (0.0, 0.25),
    "qwen35_ane_prefill_cpu_down_fraction": (0.0, 0.50),
    "qwen35_ane_prefill_cpu_gdn_fraction": (0.0, 0.50),
}
ANE_FIELDS = frozenset(ANE_BOOL_FIELDS | ANE_INT_RANGES.keys() | ANE_FLOAT_RANGES.keys())


def load_arm(path: Path, arm: str) -> dict:
    """Load one declared arm and resolve its target model metadata."""
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        declared = data["arms"][arm]
    except KeyError as exc:
        raise ValueError(f"unknown arm: {arm}") from exc

    profile = copy.deepcopy(declared)
    model_key = profile.pop("model_key")
    try:
        profile["model"] = copy.deepcopy(data["models"][model_key])
    except KeyError as exc:
        raise ValueError(f"arm {arm} references unknown model: {model_key}") from exc
    profile["model"]["key"] = model_key
    profile["arm"] = arm
    return profile


def _config_omlx_version(path: Path) -> str | None:
    """Read the campaign-wide oMLX pin from the arms config's top level.

    This is the same "omlx_version" field run-omlx.sh reads for its own
    version-pin gate; it is the last fallback here (behind an explicit
    --omlx-version and $QWEN38_OMLX_EXPECTED_VERSION) because it reflects
    the static campaign default, not necessarily the release actually
    driving the current process.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    version = data.get("omlx_version")
    return version if isinstance(version, str) else None


def _read_ane_profile(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid ANE tuner profile: {path}") from exc
    if not isinstance(data, dict) or not data:
        raise ValueError(f"invalid ANE tuner profile: {path}")
    invalid_keys = [key for key in data if key not in ANE_FIELDS]
    if invalid_keys:
        raise ValueError("ANE tuner profile contains unknown settings")
    for key, value in data.items():
        if key in ANE_BOOL_FIELDS:
            if not isinstance(value, bool):
                raise ValueError(f"ANE tuner profile {key} must be boolean")
        elif key in ANE_INT_RANGES:
            minimum, maximum = ANE_INT_RANGES[key]
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"ANE tuner profile {key} must be an integer")
            if value < minimum or (maximum is not None and value > maximum):
                raise ValueError(f"ANE tuner profile {key} is outside its allowed range")
            if key == "qwen35_ane_prefill_sequence_length" and value % 64:
                raise ValueError("ANE tuner profile sequence length must be a multiple of 64")
        else:
            minimum, maximum = ANE_FLOAT_RANGES[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"ANE tuner profile {key} must be numeric")
            if not math.isfinite(value) or not minimum <= value <= maximum:
                raise ValueError(f"ANE tuner profile {key} is outside its allowed range")
    return data


def _target_model_dir(profile: dict, model_root: Path) -> Path:
    model = profile["model"]
    directory_name = f"{model['repository'].replace('/', '-')}-{model['revision']}"
    exact = model_root / directory_name
    if exact.is_dir():
        return exact
    # Packs fetched by fetch_pack.py end in the full 40-character revision while the
    # arms config may pin a short one: accept exactly one directory extending it.
    matches = sorted(p for p in model_root.glob(directory_name + "*") if p.is_dir()) if model_root.is_dir() else []
    return matches[0] if len(matches) == 1 else exact


def validate_arm(profile: dict, model_paths: dict[str, Path]) -> None:
    """Check optional per-arm local inputs before any state is written."""
    model_root = model_paths.get("model_root")
    if model_root is None or not model_root.is_dir():
        raise ValueError("model_root local directory is required")
    target_dir = _target_model_dir(profile, model_root)
    if not target_dir.is_dir():
        raise ValueError(f"target model directory is required: {target_dir.name}")

    draft_key = profile.get("draft_key")
    if draft_key:
        draft_path = model_paths.get(draft_key)
        if draft_path is None or not draft_path.is_dir():
            raise ValueError(f"{draft_key} local draft path is required")

    dflash_draft_key = profile.get("dflash_draft_key")
    if dflash_draft_key:
        draft_path = model_paths.get(dflash_draft_key)
        if draft_path is None or not draft_path.is_dir():
            raise ValueError(f"{dflash_draft_key} local draft path is required")

    if profile.get("ane_profile_required"):
        profile_path = model_paths.get("ane_profile")
        if profile_path is None or not profile_path.is_file():
            raise ValueError("ANE tuner profile is required")
        _read_ane_profile(profile_path)


def _resolved_model_settings(profile: dict, model_paths: dict[str, Path]) -> dict:
    """Return the persisted model settings, including local-only inputs."""
    settings = copy.deepcopy(profile["model_settings"])
    if profile.get("max_context_window") is not None:
        settings["max_context_window"] = profile["max_context_window"]
    draft_key = profile.get("draft_key")
    if draft_key:
        settings["specprefill_draft_model"] = str(model_paths[draft_key])
    dflash_draft_key = profile.get("dflash_draft_key")
    if dflash_draft_key:
        settings["dflash_draft_model"] = str(model_paths[dflash_draft_key])
    if profile.get("ane_profile_required"):
        settings.update(_read_ane_profile(model_paths["ane_profile"]))
        settings["qwen35_ane_prefill_enabled"] = True
    return settings


def write_omlx_state(
    base_path: Path,
    profile: dict,
    model_paths: dict[str, Path],
    *,
    skip_auth: bool = False,
    omlx_version: str | None = None,
) -> None:
    """Write the oMLX global and per-model state envelopes.

    ``omlx_version`` selects the model_settings.json schema version via
    ``model_settings_version_for``; omit it (default) to keep the prior,
    version-agnostic behavior (always MODEL_SETTINGS_VERSION). Both the
    0.6.x driver and 0.7.0.dev2 read schema version 1 with an identical
    per-model shape, so passing either version today writes byte-identical
    output -- see MODEL_SETTINGS_VERSION_BY_OMLX_LINE above.
    """
    validate_arm(profile, model_paths)
    model_root = model_paths["model_root"]
    target_dir = _target_model_dir(profile, model_root)

    model_settings = _resolved_model_settings(profile, model_paths)
    model_settings_version = model_settings_version_for(omlx_version)

    global_state = {
        "version": GLOBAL_SETTINGS_VERSION,
        "server": {"port": 8000},
        "model": {"model_dirs": [str(model_root)]},
        "cache": {"enabled": profile["cache_enabled"]},
    }
    if skip_auth:
        global_state["auth"] = {
            "api_key": None,
            "skip_api_key_verification": True,
        }
    per_model_state = {
        "version": model_settings_version,
        "models": {target_dir.name: model_settings},
    }

    base_path.mkdir(parents=True, exist_ok=True)
    (base_path / "settings.json").write_text(
        json.dumps(global_state, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (base_path / "model_settings.json").write_text(
        json.dumps(per_model_state, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--arm", required=True)
    parser.add_argument("--base-path", type=Path, required=True)
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument("--draft-2b-path", type=Path)
    parser.add_argument("--draft-08b-path", type=Path)
    parser.add_argument("--dflash2-path", type=Path)
    parser.add_argument("--ane-profile", type=Path)
    parser.add_argument("--skip-auth", action="store_true")
    parser.add_argument(
        "--max-context-window",
        type=int,
        help="per-model max_context_window (oMLX 0.8+); the global default is 32768",
    )
    parser.add_argument("--print-profile", action="store_true")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "resolve and print the profile only: no local path checks and no state "
            "written (used by run-omlx.sh --print on hosts without the packs)"
        ),
    )
    parser.add_argument(
        "--omlx-version",
        help=(
            "oMLX release actually being driven (e.g. 0.7.0.dev2); defaults to "
            "$QWEN38_OMLX_EXPECTED_VERSION, then the config file's own "
            "omlx_version pin. Selects the model_settings.json schema version "
            "via model_settings_version_for()."
        ),
    )
    args = parser.parse_args()

    profile = load_arm(args.config, args.arm)
    if args.max_context_window is not None:
        if args.max_context_window <= 0:
            parser.error("--max-context-window must be positive")
        profile["max_context_window"] = args.max_context_window
    omlx_version = (
        args.omlx_version
        or os.environ.get("QWEN38_OMLX_EXPECTED_VERSION")
        or _config_omlx_version(args.config)
    )
    model_paths = {
        "model_root": args.model_root,
        "draft-2b": args.draft_2b_path,
        "draft-08b": args.draft_08b_path,
        "draft-dflash2": args.dflash2_path,
        "ane_profile": args.ane_profile,
    }
    model_paths = {key: value for key, value in model_paths.items() if value is not None}
    if args.dry_run:
        resolved = copy.deepcopy(profile)
        resolved["model_settings"] = copy.deepcopy(profile["model_settings"])
        if args.max_context_window is not None:
            resolved["model_settings"]["max_context_window"] = args.max_context_window
        resolved["model_dir"] = str(_target_model_dir(profile, args.model_root))
        resolved["omlx_version"] = omlx_version
        resolved["dry_run"] = True
        print(json.dumps(resolved, sort_keys=True))
        return
    validate_arm(profile, model_paths)
    write_omlx_state(
        args.base_path,
        profile,
        model_paths,
        skip_auth=args.skip_auth,
        omlx_version=omlx_version,
    )
    if args.print_profile:
        resolved = copy.deepcopy(profile)
        resolved["model_settings"] = _resolved_model_settings(profile, model_paths)
        resolved["omlx_version"] = omlx_version
        print(json.dumps(resolved, sort_keys=True))


if __name__ == "__main__":
    main()

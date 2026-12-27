# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write the model lists of Hermes from config.yaml of the router, or compare them with the config.yaml of Hermes.

Hermes has a fixed list of these models. The context in that list wins over /v1/models of the router, and Hermes does not read
the image support from /v1/models at all.

usage: uv run hermes_models.py                  print the `models` of the two providers, to copy into ~/.hermes/config.yaml
       uv run hermes_models.py --check [FILE]   compare with FILE (default ~/.hermes/config.yaml; - is the standard input)

It changes no file. --check prints only model names, their context and their image support. Other keys of a model, such as
reasoning_efforts, are the choice of the user, and --check ignores them.
Exit 1: a difference; 64: unknown argument; 66: a file that cannot be read.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parent / "config.yaml"
PER_USE, EXACT = "rig-router", "rig-router-exact"       # the names of the providers in Hermes (README.md, "Apps")


def router_models(config: dict) -> dict[str, dict[str, dict]]:
    """The models of each provider. The id of a route tells its group: `<model>@<name>` is a name per use, and an id equal to
    the name is one model. Other routes are internal (qwen4-max4), or Hermes does not have them (embed, terra)."""
    models: dict[str, dict[str, dict]] = {PER_USE: {}, EXACT: {}}
    for route in config["model_list"]:
        name, info = route["model_name"], route["model_info"]
        provider = PER_USE if info["id"].endswith(f"@{name}") else EXACT if info["id"] == name else None
        if provider:
            models[provider][name] = {"context_length": info["max_input_tokens"],
                                      "supports_vision": info.get("supports_vision", False)}
    return models


def differences(expected: dict[str, dict[str, dict]], hermes: dict) -> list[str]:
    found = []
    for provider, models in expected.items():
        actual = ((hermes.get("providers") or {}).get(provider) or {}).get("models") or {}
        if isinstance(actual, list):        # Hermes accepts a list of names too
            actual = dict.fromkeys(actual)
        for name, values in models.items():
            if name not in actual:
                found.append(f"{provider}: {name} is missing")
                continue
            for key, value in values.items():
                has = (actual[name] or {}).get(key)
                if has != value:
                    found.append(f"{provider}: {name} has {f'no {key}' if has is None else f'{key} {has}'}, "
                                 f"and the router has {value}")
        found += [f"{provider}: {name} is not a name of the router" for name in actual if name not in models]
    return found


def block(expected: dict[str, dict[str, dict]]) -> str:
    lines = ["providers:"]
    for provider, models in expected.items():
        lines += [f"  {provider}:", "    models:"]
        lines += [f"      {name}: {{context_length: {m['context_length']}, supports_vision: {str(m['supports_vision']).lower()}}}"
                  for name, m in models.items()]
    return "\n".join(lines)


class Parser(argparse.ArgumentParser):
    def error(self, message: str):
        self.print_usage(sys.stderr)
        self.exit(64, f"hermes_models: {message}\n")


def main() -> int:
    parser = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", nargs="?", const=str(Path.home() / ".hermes/config.yaml"), metavar="FILE")
    args = parser.parse_args()
    expected = router_models(yaml.safe_load(CONFIG.read_text()))
    if args.check is None:
        print(block(expected))
        return 0
    try:
        hermes = yaml.safe_load(sys.stdin.read() if args.check == "-" else Path(args.check).read_text())
    except OSError as error:
        print(f"hermes_models: {error}", file=sys.stderr)
        return 66
    except yaml.YAMLError:      # the message of the parser can quote a line with a key
        print("hermes_models: the configuration of Hermes is not valid YAML", file=sys.stderr)
        return 66
    found = differences(expected, hermes or {})
    print("\n".join(found) or "the model lists of Hermes agree with the router")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

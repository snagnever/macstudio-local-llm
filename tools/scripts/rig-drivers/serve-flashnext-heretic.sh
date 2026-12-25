#!/usr/bin/env bash
# The older name of `serve-flashnext.sh uncensored-concise`: slot 3/uc of Flash-Next, port 8586, no safety behavior.
set -euo pipefail
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/serve-flashnext.sh" uncensored-concise "$@"

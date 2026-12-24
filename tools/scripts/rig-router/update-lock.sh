#!/usr/bin/env bash
# Write requirements.lock again for the version of requirements.in. Dependencies are at least 7 days old; the LiteLLM
# packages may be newer, because a security fix may need them sooner. Run audit.py after it.
# usage: update-lock.sh        needs uv; changes requirements.lock only
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
CUTOFF="$(date -u -v-7d +%Y-%m-%dT00:00:00Z)"; NOW="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
uv pip compile requirements.in --override overrides.txt --no-config --python-version 3.14 \
  --python-platform aarch64-apple-darwin --only-binary :all: --generate-hashes --no-header \
  --default-index https://pypi.org/simple --exclude-newer "$CUTOFF" \
  --exclude-newer-package "litellm=$NOW" --exclude-newer-package "litellm-enterprise=$NOW" \
  --exclude-newer-package "litellm-proxy-extras=$NOW" --exclude-newer-package "litellm-proxy=$NOW" \
  --upgrade --quiet -o requirements.lock
echo "requirements.lock: $(grep -cE '^[A-Za-z0-9_.-]+(\[.*\])?==' requirements.lock) packages. Next: python3 -I audit.py"

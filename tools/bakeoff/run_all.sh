#!/usr/bin/env bash
# Run the whole bake-off on your GPU machine (WSL2), then build the blind listening page.
#   bash tools/bakeoff/run_all.sh
# Each Engine gets its own environment (.venv-<engine>) because their dependencies clash.
# Breeze runs only if its server is already up (see tools/bakeoff/README.md).
set -uo pipefail
cd "$(dirname "$0")/../.."

declare -A VOICES=(
  [f5]="bakeoff-f5"
  [chatterbox]="bakeoff-chatterbox bakeoff-chatterbox-lively"
  [qwen3]="bakeoff-qwen3"
)
status=0
for engine in f5 chatterbox qwen3; do
  echo "=== $engine ==="
  export UV_PROJECT_ENVIRONMENT=".venv-$engine"
  uv sync --extra "$engine" || { echo "!!! install failed for $engine"; status=1; continue; }
  # shellcheck disable=SC2086
  uv run --no-sync python tools/bakeoff/run.py ${VOICES[$engine]} || status=1
done
unset UV_PROJECT_ENVIRONMENT

BREEZE_URL="${BREEZE_URL:-http://127.0.0.1:7860}"
if curl -s -o /dev/null --max-time 3 "$BREEZE_URL"; then
  echo "=== breeze ==="
  uv run python tools/bakeoff/run.py bakeoff-breeze || status=1
else
  echo "=== breeze: skipped (no server at $BREEZE_URL) ==="
fi

uv run python tools/bakeoff/page.py && echo "Open it with:  explorer.exe bakeoff-out\\index.html"
exit $status

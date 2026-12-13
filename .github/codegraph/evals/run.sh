#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${CLAUDE_CODE_OAUTH_TOKEN:?export CLAUDE_CODE_OAUTH_TOKEN (claude setup-token)}"
export CLAUDE_FORCE_OAUTH=1
exec harbor run -p "$HERE/tasks" -a claude-code -m "${EVAL_MODEL:-anthropic/claude-opus-5-5}" \
  -n 1 -o "${EVAL_JOBS_DIR:-$HERE/jobs}" -y "$@"

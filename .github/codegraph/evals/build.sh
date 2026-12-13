#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
DATA="${CODEGRAPH_EVAL_DATA:-$HERE/../data}"
CTX="$(mktemp -d)"
trap 'rm -rf "$CTX"' EXIT
mkdir -p "$CTX/repo" "$CTX/data"
git -C "$REPO" ls-files -co --exclude-standard -z \
  | grep -zv '^\.github/codegraph/evals/' \
  | tar -C "$REPO" --null -T - -cf - | tar -C "$CTX/repo" -xf -
for db in NetGuard NetGuard-ui; do
  python3 -c 'import sqlite3,sys; sqlite3.connect(sys.argv[1]).backup(sqlite3.connect(sys.argv[2]))' \
    "$DATA/$db.db" "$CTX/data/$db.db"
done
cp "$HERE/check.py" "$CTX/check.py"
docker build -t netguard-codegraph-eval:latest -f "$HERE/image/Dockerfile" "$CTX"

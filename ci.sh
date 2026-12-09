#!/usr/bin/env bash
#
# The gate for this repo: the GitHub workflow runs this script and nothing
# else, so a local pass is a CI pass. Run it before committing.
#
# Usage: ./ci.sh
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

step() { printf '\n=== %s ===\n' "$1"; shift; "$@"; }

step "uv sync (locked)" uv sync --all-groups --locked
step "ruff check" uv run ruff check --no-fix .
step "ruff format --check" uv run ruff format --check .
# -P keeps the snapshot folder off sys.path: run from inside it, its
# `types/` package would shadow the standard library's.
step "sema snapshot staging check" uv run python -P \
  src/gwpf/sema/check_staging.py src/gwpf/sema_seed_request.yaml \
  --deploy-branch main
step "tests" uv run pytest -q

printf '\nAll checks passed.\n'

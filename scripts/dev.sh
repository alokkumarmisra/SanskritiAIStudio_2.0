#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/scripts/backend.sh" & BPID=$!
trap 'kill "$BPID" 2>/dev/null || true' EXIT
"$ROOT/scripts/frontend.sh"

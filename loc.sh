#!/usr/bin/env bash
# Lines of code (cloc "code" column: blank lines and comments excluded).
#   results/loc.txt           current go/pool.go and python/pool.py (with experiment switches)
#   results/loc_baseline.txt  baseline-only versions, read from the git commit that first added go/pool.go
set -euo pipefail
cd "$(dirname "$0")"

cloc --quiet --by-file go/pool.go python/pool.py > results/loc.txt

base=$(git log --diff-filter=A --format=%H -- go/pool.go | tail -1)
tmp=$(mktemp -d)
git show "$base:go/pool.go" > "$tmp/pool.go"
git show "$base:python/pool.py" > "$tmp/pool.py"
{
  echo "Baseline-only versions from commit $base (first commit containing go/pool.go)"
  (cd "$tmp" && cloc --quiet --by-file pool.go pool.py)
} > results/loc_baseline.txt
rm -rf "$tmp"

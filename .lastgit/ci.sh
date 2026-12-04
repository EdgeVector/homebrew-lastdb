#!/usr/bin/env bash
# Merge gate for the public LastDB Homebrew tap (run by .github/workflows/ci-required.yml).
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== shell syntax =="
for f in .lastgit/*.sh; do
  [ -e "$f" ] || continue
  echo "bash -n $f"
  bash -n "$f"
done

echo "== formula syntax =="
for f in Formula/*.rb; do
  [ -e "$f" ] || continue
  echo "ruby -c $f"
  ruby -c "$f"
done

echo "== public tap asset invariants =="
grep -R "github.com/EdgeVector/homebrew-lastdb/releases" Formula >/dev/null
grep -R "lastdb-aarch64-apple-darwin.tar.gz" Formula/lastdb.rb Formula/folddb.rb >/dev/null

echo "== shared website guide pin =="
workflow=.github/workflows/ci-required.yml
guide_pin=2c416c161ae77679df9465440e8e03ffc08b74a9
test "$(grep -Fc "ref: $guide_pin" "$workflow")" -eq 2
grep -Fq "uses: EdgeVector/fold_db_website/.github/workflows/dev-operations.yml@$guide_pin" "$workflow"
grep -Fq "guide_sha: $guide_pin" "$workflow"
if grep -E '^[[:space:]]*ref: [0-9a-f]{40}$|^[[:space:]]*uses: EdgeVector/fold_db_website/.github/workflows/dev-operations.yml@[0-9a-f]{40}$|^[[:space:]]*guide_sha: [0-9a-f]{40}$' "$workflow" | grep -vF "$guide_pin" >/dev/null; then
  echo "workflow guide refs must all use the merged website #355 commit $guide_pin" >&2
  exit 1
fi

echo "lastgit ci gate PASSED"

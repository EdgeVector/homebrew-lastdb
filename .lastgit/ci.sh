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

echo "== shared website workflow pins =="
workflow=.github/workflows/ci-required.yml
guide_pin=2c416c161ae77679df9465440e8e03ffc08b74a9
qualification_pin=9d90af6a403f347780b9fb2541cd760f797efd47
test "$(grep -Fc "ref: $guide_pin" "$workflow")" -eq 2
grep -Fq "uses: EdgeVector/fold_db_website/.github/workflows/dev-qualification.yml@$qualification_pin" "$workflow"
test "$(grep -Fc "guide_sha: $qualification_pin" "$workflow")" -eq 1
if grep -E '^[[:space:]]*ref: [0-9a-f]{40}$|^[[:space:]]*uses: EdgeVector/fold_db_website/.github/workflows/[^@]+@[0-9a-f]{40}$|^[[:space:]]*guide_sha: [0-9a-f]{40}
 "$workflow" | grep -Ev "$guide_pin|$qualification_pin" >/dev/null; then
  echo "workflow contains an unexpected website workflow pin" >&2
  exit 1
fi
promotion=.github/workflows/post-promotion-qualification.yml
grep -Fq "uses: EdgeVector/fold_db_website/.github/workflows/dev-qualification.yml@$qualification_pin" "$promotion"
grep -Fq "guide_sha: $qualification_pin" "$promotion"

echo "lastgit ci gate PASSED"

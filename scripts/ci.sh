#!/usr/bin/env bash
# Merge gate for the public LastDB Homebrew tap (run by .github/workflows/ci-required.yml).
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== shell syntax =="
for f in scripts/*.sh public-guide/scripts/*.sh; do
  [ -e "$f" ] || continue
  echo "bash -n $f"
  bash -n "$f"
done

echo "== python syntax =="
python3 -c 'import ast, pathlib, sys
for p in sorted([*pathlib.Path("scripts").glob("*.py"), *pathlib.Path("public-guide/scripts").glob("*.py")]):
    print(f"ast.parse {p}")
    ast.parse(p.read_text(encoding="utf-8"), filename=str(p))'

echo "== formula syntax =="
for f in Formula/*.rb; do
  [ -e "$f" ] || continue
  echo "ruby -c $f"
  ruby -c "$f"
done

echo "== public tap asset invariants =="
grep -R "github.com/EdgeVector/homebrew-lastdb/releases" Formula >/dev/null
grep -R "lastdb-aarch64-apple-darwin.tar.gz" Formula/lastdb.rb Formula/folddb.rb >/dev/null

echo "== self-contained qualification workflows and guide =="
website_repo="EdgeVector""/fold_db_website"
if grep -rn --exclude=README.md --exclude=ci.sh "fold_db_website" .github scripts public-guide >/dev/null; then
  echo "qualification workflows and scripts must not depend on $website_repo" >&2
  exit 1
fi

workflow=.github/workflows/ci-required.yml
promotion=.github/workflows/post-promotion-qualification.yml
grep -Fq "uses: ./.github/workflows/dev-qualification.yml" "$workflow"
grep -Fq "uses: ./.github/workflows/dev-qualification.yml" "$promotion"
grep -Fq "uses: ./.github/workflows/two-mac-synthetic.yml" .github/workflows/dev-qualification.yml
grep -Fq "uses: ./.github/actions/released-mac" .github/workflows/dev-qualification.yml
grep -Fq "uses: ./.github/actions/released-mac" .github/workflows/two-mac-synthetic.yml

for required in \
  .github/actions/released-mac/action.yml \
  .github/workflows/dev-qualification.yml \
  .github/workflows/two-mac-synthetic.yml \
  public-guide/package.json \
  public-guide/src/content/apiExamples.js \
  public-guide/src/content/operations.js \
  public-guide/scripts/quickstart-record.sh \
  public-guide/scripts/stable-upgrade.sh \
  public-guide/scripts/install-proof.sh \
  public-guide/scripts/verify-live-quickstart.py \
  public-guide/scripts/interrupted-mac.py \
  public-guide/scripts/released-synthetic-relay.py \
  public-guide/scripts/two-mac-synthetic.py \
  public-guide/scripts/dev-mac-handoff.sh \
  public-guide/scripts/signed-consumer.mjs
do
  test -f "$required"
done

if command -v node >/dev/null 2>&1; then
  node --check public-guide/scripts/signed-consumer.mjs
  (
    cd public-guide
    node --input-type=module -e '
      import * as api from "./src/content/apiExamples.js";
      import { QUICKSTART, OPERATION_COMMANDS } from "./src/content/operations.js";
      if (!api.SCHEMA_DECLARE || !api.WRITE_CREATE || !api.READ_ONE || !api.CLI_READ_ONE) process.exit(1);
      if (!QUICKSTART.install || !QUICKSTART.app || !OPERATION_COMMANDS.stopFreshServices) process.exit(1);
    '
  )
fi

echo "homebrew-lastdb ci gate PASSED"

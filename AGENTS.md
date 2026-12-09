<!-- last-stack:generated-evidence:start (managed by last-stack setup; edits inside are overwritten) -->
## Keep raw output outside Git (Tom, 2026-10-23)

- Do not commit raw logs, samples, request/reply dumps, generated receipts, or compressed copies.
- Use the CI summary and artifacts as the validation record. Link the run in the PR.
- Do not create a separate report or `artifact.json` for routine CI. This rule replaces older proof-file requirements.
- Keep useful source scripts and durable design conclusions in Git. Optional evidence files have a cap of 10 files and 100,000 bytes per PR.
- CI keeps raw output in the runner's temporary directory. Other output uses a unique directory outside Git. Use `LAST_STACK_EVIDENCE_ROOT`, or `${XDG_STATE_HOME:-$HOME/.local/state}/last-stack/artifacts/<repo>/`.
- CI records the source revision, download URL, checksum, and expiration. Archive selected results when long retention is necessary.
- Keep secrets out of all output. Verify retained output before cleanup.
- Keep the required `generated-evidence` check and output ignores. Do not evade the check. Product-data exceptions require an exact path and reason in the accepted base policy.

Policy: https://github.com/EdgeVector/.github/tree/main/generated-evidence.
<!-- last-stack:generated-evidence:end -->

# homebrew-lastdb repository instructions

## No tests or test coverage requirements (Tom, 2026-10-09)

Situation: `no-tests-all-repos-20261009`.

- Do not write, restore, or run tests in this repository.
- Remove test files, test commands, and test coverage requirements when you find them.
- Remove test requirements from linters and CI.
- Keep product build, format, lint, syntax, and deploy checks.
- This rule supersedes prior test, fixture, and mutation-probe requirements.

## Homebrew promotion

Before promoting a LastDB package, install the proposed formula on a clean hosted
Apple Silicon Mac. Verify the daemon version and the documented first-use path
against the signed artifact. This deployment qualification belongs in the
required promotion check for formula or installer changes.

Stable publication is split at the repository boundary. Native LastDB creates
the immutable signed candidate and uses Git-only credentials to push its tag
and `stable/X.Y.Z` formula branch. `stable-publisher.yml` runs the strict
`scripts/receive-stable.py` bootstrap, which executes the native receiver only
from accepted LastDB main ancestry. Per Tom's 2026-12-09 directive (restoring
automatic stable promotion), `stable-publisher.yml` passes org `GH_PAT` as a
scoped `TAP_PR_TOKEN` exclusively to the verified receiver step (stripped from
all Git commands in `scripts/receive-stable.py`), where it is used strictly
after full attestation, signature, smoke-proof, and formula-byte verification
for the one-shot formula PR creation and GraphQL auto-merge arming (because
`GITHUB_TOKEN` cannot open PRs under org Actions policy and does not trigger
`pull_request` `ci-required`, matching `EdgeVector/lastdb-infra`'s
`fold-bump.yml`). All tap polling, gate checks, release writes, asset uploads,
and post-promotion reads remain on the tap's own `github.token`. Keep
organization and repository bot-PR policy unchanged, and preserve the normal
`ci-required`, `generated-evidence`, and post-promotion qualification gates;
when `TAP_PR_TOKEN` is absent, the receiver falls back to reporting the compare
URL and waiting. It must never report a completed release while the normal PR
or gates are missing. The post-promotion workflow only reads release state and
runs product operations. Keep its token read-only. The native receiver alone
marks the exact release stable after the merged formula and final qualification
receipt both pass.

## Keep generated output out of Git

- Do not commit raw logs, samples, request/reply dumps, generated receipts, or build artifacts.
- The CI summary and artifacts are the validation record. Link the run in the PR.
- Keep secrets out of all output.
- The required `generated-evidence` check enforces this
  ([policy](https://github.com/EdgeVector/.github/tree/main/generated-evidence)).

# homebrew-lastdb repository instructions

## No tests

This repository has no test suite. Do not write, add, or restore tests or test
coverage requirements. Keep the product build, format, lint, syntax, and deploy checks.

## Homebrew promotion

Before promoting a LastDB package, install the proposed formula on a clean hosted
Apple Silicon Mac. Verify the daemon version and the tap's own first-use
commands in `public-guide/` against the signed artifact. The tap does not read
the website; the website proves the commands it publishes. This deployment qualification belongs in the
required promotion check for formula or installer changes.

Stable publication is split at the repository boundary. Native LastDB creates
the immutable signed candidate and uses Git-only credentials to push its tag
and `stable/X.Y.Z` formula branch. `stable-publisher.yml` runs the strict
`scripts/receive-stable.py` bootstrap, which executes the native receiver only
from accepted LastDB main ancestry. To keep stable promotion automatic (since
2026-12-09), `stable-publisher.yml` passes org `GH_PAT` as a
scoped `TAP_PR_TOKEN` exclusively to the verified receiver step (stripped from
all Git commands in `scripts/receive-stable.py`), where it is used strictly
after full attestation, signature, smoke-proof, and formula-byte verification
for the one-shot formula PR creation and GraphQL auto-merge arming (because
`GITHUB_TOKEN` cannot open PRs under org Actions policy and does not trigger
`pull_request` `ci-required`). All tap polling, gate checks, release writes, asset uploads,
and post-promotion reads remain on the tap's own `github.token`. Keep
organization and repository bot-PR policy unchanged, and preserve the normal
`ci-required`, `generated-evidence`, and post-promotion qualification gates;
when `TAP_PR_TOKEN` is absent, the receiver falls back to reporting the compare
URL and waiting. It must never report a completed release while the normal PR
or gates are missing. The post-promotion workflow only reads release state and
runs product operations. Keep its token read-only. The native receiver alone
marks the exact release stable after the merged formula and final qualification
receipt both pass.

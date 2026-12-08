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
`.lastgit/receive-stable.py` bootstrap, which executes the native receiver only
from accepted LastDB main ancestry. All tap REST calls use the tap's own
`github.token`; do not add a personal-token REST fallback. Preserve the normal
required, generated-evidence and post-promotion qualifications, including their
explicit dispatches when bot-authored events do not trigger another workflow.
Keep organization and repository bot-PR policy unchanged. The release owner
opens and arms the exact formula-branch PR outside CI; the receiver reuses it
or reports the compare URL and waits. It must not attempt bot PR creation or
report a completed release while the normal PR/gates are missing.
The post-promotion workflow only reads release state and runs product operations.
Keep its token read-only. The native receiver alone marks the exact release
stable after the merged formula and final qualification receipt both pass.

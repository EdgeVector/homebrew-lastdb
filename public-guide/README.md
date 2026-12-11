# Vendored Public Qualification Guide & Scripts

These qualification scripts, content modules, and SDK examples are vendored directly
inside `EdgeVector/homebrew-lastdb` (a public repository) so it runs every candidate
and post-promotion qualification leg self-contained without checking out or invoking
external reusable workflows.

## Provenance

Vendored into `public-guide/` and `.github/` on 2026-12-07:

- Qualification scripts and workflows:
  - `scripts/quickstart-record.sh`
  - `scripts/stable-upgrade.sh`
  - `scripts/interrupted-mac.py`
  - `scripts/released-synthetic-relay.py`
  - `scripts/two-mac-synthetic.py`
  - `scripts/dev-mac-handoff.sh`
  - `public/examples/shared-notes.mjs`
  - `.github/actions/released-mac/action.yml` (placed at `.github/actions/released-mac/action.yml`)
  - `.github/workflows/dev-qualification.yml` (adapted in `.github/workflows/dev-qualification.yml`)
  - `.github/workflows/two-mac-synthetic.yml` (adapted in `.github/workflows/two-mac-synthetic.yml`)
- Public install and verification scripts:
  - `scripts/install-proof.sh`
  - `scripts/verify-live-quickstart.py`
  - `src/content/apiExamples.js`
  - `src/content/operations.js`

`package.json` declares `"type": "module"` so Node ESM imports of
`./src/content/*.js` resolve cleanly without installing website npm packages.

## Per-stage outcome record

`scripts/install-proof.sh` writes a bounded per-stage record with
`scripts/stage-outcome.sh` (contract `lastdb.operation.stages/v1`). Post-promotion
qualification uploads it as the `public-install-stages` artifact, also after a
failure or cancellation, so readers such as a service dashboard get the result
of each stage instead of one aggregate job conclusion.

- Every expected stage starts as `not_started` before the operation runs.
- A stage ends `passed`, `failed` or `cancelled`. Stages after a failure are
  `blocked`. A stage that was not requested keeps `not_started` with a reason.
- `outcome` is `running` until the record is finalized; a reader must treat an
  unfinalized record as unknown. When the runner cancels the job before the
  script can finalize, an `if: cancelled()` step marks the running stage and the
  outcome `cancelled`.
- `producer` names the repository, workflow ref and SHA, run id, run attempt and
  job; `target` names the frozen version, source, formula blob, formula commit
  (the promotion commit that last changed `Formula/lastdb.rb`), archive, manifest,
  the installed build and each app revision. A reader verifies the producer
  fields against the provider's own run and artifact metadata; the record cannot
  authenticate itself.
- The record holds no credentials, command output or logs.

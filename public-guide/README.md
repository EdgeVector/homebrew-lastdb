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

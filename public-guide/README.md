# Vendored Public Qualification Guide & Scripts

These qualification scripts, content modules, and SDK examples are vendored from
`EdgeVector/fold_db_website` so `EdgeVector/homebrew-lastdb` (a public repository)
runs every candidate and post-promotion qualification leg self-contained without
checking out or invoking reusable workflows from `EdgeVector/fold_db_website`.

## Provenance

Extracted from `EdgeVector/fold_db_website` on 2026-12-07:

- `fcf199ea2f44ac4bccdc546d791e465d42059db4` (matching `2c416c161ae77679df9465440e8e03ffc08b74a9` for shared tap scripts):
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
- `50a664073b7b694101d8361ff6294fd881381daa` (`main`):
  - `scripts/install-proof.sh` (includes transient tap clone retry from PR #370)
  - `scripts/verify-live-quickstart.py` (uses primary `https://lastdb.com` URL from PR #375)
  - `src/content/apiExamples.js`
  - `src/content/operations.js`

`package.json` declares `"type": "module"` so Node ESM imports of
`./src/content/*.js` resolve cleanly without installing website npm packages.

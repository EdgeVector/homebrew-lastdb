# Homebrew Tap for LastDB

This is the official [Homebrew](https://brew.sh) tap for LastDB (formerly
FoldDB), a local-first database you build your own tool stack on — one local
database under all your tools, owned by you.

> **Repository workflow:** GitHub `EdgeVector/homebrew-lastdb` is the source
> of truth for review, CI, and merges, and it is the public Homebrew tap and
> release-asset surface (`brew tap edgevector/lastdb`). Open pull requests on
> GitHub. The required check is `ci-required` (`.github/workflows/ci-required.yml`,
> which runs `.lastgit/ci.sh`).

> **Homebrew installs LastDB Mini.** `brew services start lastdb` runs
> `lastdbd`: the semantic daemon — schema declare/query/
> mutate, app-identity, native search, and cloud sync (dormant until
> `lastdbd connect`) — served over a Unix socket at
> `~/.lastdb/data/folddb.sock`. No web UI, no ingestion, no discovery. Apps
> like fbrain and fkanban connect straight to the socket. The tarball ships
> only `lastdb` and `lastdbd`; install LastDB Desktop for the full UI and
> ingestion workflows.

> **Renamed + consolidated:** FoldDB → **LastDB** (rebrand, 2026-06). The old
> `EdgeVector/homebrew-folddb` tap is **archived** (2026-07-05): release
> assets are published here, and this repo's formulas are the only maintained
> ones. If you still have the old tap: `brew untap edgevector/folddb` after
> migrating (see below).

## Installation

```bash
brew tap edgevector/lastdb
brew install lastdb
```

Or in a single command:

```bash
brew install edgevector/lastdb/lastdb
```

### Migrating from `folddb`

The old formula still resolves for back-compat:

```bash
brew install edgevector/folddb/folddb   # still works (alias of lastdb)
```

Both install the same LastDB Mini tarball, which ships `lastdb` and `lastdbd`;
the `folddb` command name remains as a compatibility symlink to
`lastdb`. The formulas intentionally conflict because they own the same
commands; uninstall the old formula before installing the new one so `lastdb`
links cleanly and is not shadowed by an existing `folddb` keg:

```bash
brew uninstall edgevector/folddb/folddb
brew install edgevector/lastdb/lastdb
```

## Upgrade

```bash
brew upgrade lastdb
```

## Included Binaries

- `lastdb` -- tiny socket/control CLI for inspecting request ops, status, and
  cloud connection state
- `lastdbd` -- LastDB Mini semantic daemon served over the owner Unix socket

For back-compat, the `folddb` command name is also available, symlinked to
`lastdb`.

This tap also ships a second, separate formula: `folddb-dev`, the developer
node (a dev/test tool for building LastDB apps — not the end-user daemon). It
keeps the `folddb-dev` name until its source repo and assets are renamed:

```bash
brew install edgevector/lastdb/folddb-dev
```

## Formula bumps

Both formulas are bot-maintained. **Do not hand-edit the
`version`/`url`/`sha256` lines of either** — they are regenerated on the
next release of the formula's source repo. Release assets continue to be
published on GitHub because Homebrew consumers need anonymous HTTPS asset
URLs, but formula changes land through GitHub pull requests.

## Repository venue

GitHub `EdgeVector/homebrew-lastdb` is the source of truth. It is also the
public Homebrew tap, the release object host, and the end-user install
surface. Changes land by pull request. The required check is `ci-required`.

`.lastgit/ci.sh` is the body of the gate. It checks formula Ruby syntax
and verifies that formula URLs still point at this public tap's release assets.

### `Formula/lastdb.rb` (and the `folddb.rb` back-compat alias)

The [LastDB stable release workflow](https://github.com/EdgeVector/lastdb/actions/workflows/stable-release.yml)
opens a promotion PR for the smoke-checked, signed Apple Silicon binaries.
The bundle is a prerelease until the protected formula change merges.

The required [tap workflow](.github/workflows/ci-required.yml) installs the exact
candidate from a local tap on macOS 15 and 26. Both must return the sample
and a unique record in under one minute. It also requires populated upgrade
and rollback, interrupted setup, writes and upgrade, refusal of the 0.23.62
layout, the shared notes SDK example, new-Mac restore and sharing on two Macs.
Cloud operations use generated data on DEV. The grant expiry check covers
new relay requests. It cannot erase copies a reader already received.

For a failed promotion, leave the previous formula in place. Inspect the first
failed operation and compare the version and source against the bundle manifest.
Rerun the complete two-Mac operation together if its handoff fails. Qualification
scripts and reusable workflows are vendored in `public-guide/` and `.github/`
so this public tap does not depend on external repository checkouts. Daily
website operations also run against the current published package and guide.

Withdrawal is rehearsed by restoring the previous formula inside a disposable
tap and installing it from scratch. A separate dry run checks the signed DEV
list for the currently published stable version. Neither exercise changes a
public formula, a signed list or an existing installation. Withdrawing a live
release requires a separate decision. An installed user's rollback requires
compatible home formats.

> **Release shape:** since `v0.21.6`, the main formula is intentionally
> LastDB Mini: no `lastdb_server`, no `folddb_server`, no web UI bundle, and no
> ingestion CLI in the Homebrew artifact.

### `Formula/folddb-dev.rb`

Updated automatically on each `folddb-dev-v*` release of the
[`EdgeVector/fold`](https://github.com/EdgeVector/fold) monorepo (which
contains `fold_dev_node` as the workspace members
`fold_dev_node/crates/{core,bin}`). The `fold_dev_node` repo was archived
and folded into `fold` (fold#911, 2026-06-20); its release pipeline now
lives in the monorepo on its own `folddb-dev-v*` tag line, separate from
`fold`'s `v*` tags that ship `folddb`/`lastdb`.

- **Source**: `EdgeVector/fold` workflow [`.github/workflows/folddb-dev-release.yml`](https://github.com/EdgeVector/fold/blob/main/.github/workflows/folddb-dev-release.yml), job `bump-tap` — a sibling of `release.yml`'s job, same surgical-edit pattern (it runs `scripts/release/bump-homebrew-formula-dev.rb`).
- **Trigger**: push of a release tag matching `folddb-dev-v*` to `fold` (e.g. `folddb-dev-v0.3.1`). Prerelease tags (a `-` in the version, e.g. `folddb-dev-v0.3.1-dev.1`) skip the bump; `workflow_dispatch` is a build-only dry run that publishes nothing.
- **Assets**: because the source repo is private, the release job first mirrors the tarballs (+ `SHA256SUMS.txt` and `developer-onboarding.md`) to a public release tagged `folddb-dev-v${VERSION}` **on this tap repo** — that's what the formula's `url`s point at. The `folddb-dev-` tag prefix and `--latest=false` keep these mirror releases from colliding with the main `folddb`/`lastdb` formula's `v*` releases that share this repo.
- **Mechanism**: the workflow regenerates `Formula/folddb-dev.rb` (version + per-platform sha256s), pushes a branch named `auto-bump/folddb-dev-v${VERSION}`, opens a LastGit CR titled `bump: folddb-dev → v${VERSION}`, and lets the LastGit `ci-required` gate merge it before the public GitHub mirror updates.
- **Hand-edits**: not safe for `version`/`url`/`sha256` lines (overwritten on the next release). Structural edits (caveats, install block) are allowed — the bump is surgical and the workflow fails loudly if its diff touches anything beyond version/url/sha256 lines.

## Links

- [LastDB Website](https://thelastdb.com)
- [GitHub](https://github.com/EdgeVector/fold)
- [Documentation](https://edgevector.com/docs)

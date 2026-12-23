# Homebrew Tap for LastDB

This is the official [Homebrew](https://brew.sh) tap for LastDB (formerly
FoldDB). **Build collaborative apps. Don't run infrastructure.** LastDB is a
local, multi-user NoSQL database: each person's data lives on their own Mac,
and LastDB handles sync, encryption, backup, and who can read or change what.
See [lastdb.com](https://lastdb.com/).

> **Repository workflow:** GitHub `EdgeVector/homebrew-lastdb` is the source
> of truth for review, CI, and merges, and it is the public Homebrew tap and
> release-asset surface (`brew tap edgevector/lastdb`). Open pull requests on
> GitHub. The required check is `ci-required` (`.github/workflows/ci-required.yml`,
> which runs `scripts/ci.sh`).

> **Homebrew installs LastDB Mini.** `brew services start lastdb` runs
> `lastdbd`. On LastDB 0.24 the owner CLI uses `owner.sock` in the node home
> (`$LASTDB_HOME`, normally `~/.lastdb`). The shared app socket, `apps.sock`,
> serves only app routes. Launch installed apps with their normal commands.
> The launcher supplies a per-app socket through `LASTDB_SOCKET_PATH`.
> The tarball includes `lastdb` and `lastdbd`. Install LastDB Desktop for
> the full UI and ingestion workflows.

> **Renamed + consolidated:** FoldDB → **LastDB** (rebrand, 2026-06). Release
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

`scripts/ci.sh` is the body of the gate. It checks formula Ruby syntax
and verifies that formula URLs still point at this public tap's release assets.

### `Formula/lastdb.rb` (and the `folddb.rb` back-compat alias)

The [LastDB stable release workflow](https://github.com/EdgeVector/lastdb/actions/workflows/stable-release.yml)
uploads an immutable signed candidate in its own repository, then uses Git to
push the version tag and formula branch here. The tap's
[stable publisher](.github/workflows/stable-publisher.yml) verifies that branch's
protocol, formula-only change and accepted parent, then runs the candidate's
receiver only after proving its exact LastDB source belongs to accepted main
history. The receiver verifies the original signed assets and qualification
records before using this repository's own workflow token to publish the bundle.
The release owner opens and arms the ordinary promotion PR outside CI. The
receiver reuses only the PR for the exact formula branch; while it is absent,
it reports the compare URL and waits rather than trying a forbidden bot PR
creation. Organization and repository token policy stays unchanged. Personal
source credentials are used only by Git in CI.
The bundle stays a prerelease until the protected formula change merges and
post-promotion qualification succeeds. Only the native receiver then marks
that exact qualified release stable; the qualification workflow is read-only.

The publisher explicitly dispatches the existing required and generated-evidence
checks for that PR. After merge it also dispatches the existing
post-promotion qualification; bot-authored GitHub events are not assumed to start
another workflow. A manual retry selects an existing `stable/X.Y.Z` branch from
the publisher workflow on main. If merge already deleted that branch, the
bootstrap requires exactly one merged same-repository PR with that head and
main as its base, then fetches its pull head and verifies the exact recorded
SHA before applying the same protocol/source checks. It never recreates the
branch or selects another candidate. The same immutable candidate and ordinary
gates are reused; a failure leaves the previous formula in place.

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
so this public tap does not depend on external repository checkouts or on the
deployed website. The website proves the commands it publishes against the
current published package in its own repository.

The tap signs its own notes consumer and installs it through a disposable
local DEV catalog on the hosted Mac. The probe, pinned receipt and revision
must survive upgrade and rollback. The release SDK also runs a fresh starter
against a local development node. The personal and shared relay operations
and two-Mac checks use the released pair. Each production app owns its
separate installation journey, including the organization preset.

Withdrawal is rehearsed by restoring the previous formula inside a disposable
tap and installing it from scratch. A separate dry run checks the signed DEV
list for the currently published stable version. Neither exercise changes a
public formula, a signed list or an existing installation. Withdrawing a live
release requires a separate decision. An installed user's rollback requires
compatible home formats.

> **Release shape:** since `v0.21.6`, the main formula is intentionally
> LastDB Mini: no `lastdb_server`, no `folddb_server`, no web UI bundle, and no
> ingestion CLI in the Homebrew artifact.

## Links

- [LastDB Website](https://lastdb.com)
- [GitHub](https://github.com/EdgeVector/lastdb)
- [Documentation](https://lastdb.com/docs)

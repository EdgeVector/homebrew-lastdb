# Back-compat alias of the `lastdb` formula. FoldDB was renamed to LastDB
# (2026-06-20); new installs should use `brew install edgevector/lastdb/lastdb`.
class Folddb < Formula
  desc "LastDB Mini local-first database daemon (renamed to lastdb)"
  homepage "https://lastdb.com"
  # Apple Silicon macOS only (Tom, 2026-11-29): the release pipeline builds
  # only aarch64-apple-darwin. Keep url/sha256 at the top level so `brew tap`
  # and `brew info` load cleanly on every platform, while `depends_on` refuses
  # Intel Macs and Linux with Homebrew's native architecture/OS errors.
  url "https://github.com/EdgeVector/homebrew-lastdb/releases/download/v0.24.1/lastdb-aarch64-apple-darwin.tar.gz"
  version "0.24.1"
  sha256 "1d33e47bb1a203e0b85762520ef7e677b6eef870599562554e7a07537b947976"
  license "Apache-2.0"

  depends_on arch: :arm64
  depends_on :macos

  conflicts_with "edgevector/lastdb/lastdb",
                 because: "both formulas install lastdb, lastdbd, and the folddb compatibility command"

  def install
    bin.install "lastdb"
    bin.install "lastdbd"

    # Back-compat: keep the old `folddb` command name working for anyone
    # migrating from `edgevector/folddb/folddb`.
    bin.install_symlink "lastdb" => "folddb"
  end

  def caveats
    <<~EOS
      Already running LastDB 0.23? Keep that service and its backup.
      Moving to the new storage format requires a separate, verified copy.
      Read https://github.com/EdgeVector/lastdb/tree/main/scripts/one-time
      before changing an existing installation.

      For a new installation, set LastDB up as a login service:
           lastdb setup --non-interactive --json

      See compatible apps with lastdb app list. Pick a name from the first column. For example:
           lastdb setup --app lastsecrets --non-interactive --json

      If LastDB already runs through `brew services`, stop that job first.
      This formula has no service block. The home and its data stay:
           brew services stop lastdb
           lastdb setup --non-interactive --json
      After that, do not use `brew services` for LastDB.

      After that, LastDB updates itself. Check for an update, or install one
      now, with:
           lastdb upgrade --check
           lastdb upgrade

      `brew upgrade folddb` only refreshes the installer copy in the Homebrew
      Cellar. It does not restart or replace the running service. Run
      `lastdb status` to see the running version and the upgrade state.

      Keep your recovery phrase safe. Use `lastdb cloud --help` in the
      installed lastdb CLI to connect to LastDB Cloud and restore into a fresh
      home (`lastdb cloud connect`, `lastdb cloud restore`).

      The old `folddb` command name still works (symlinked to `lastdb`).
      If you have the old `edgevector/folddb/folddb` formula installed,
      uninstall it first; both formulas own the same command names:
           brew uninstall edgevector/folddb/folddb
           brew install edgevector/lastdb/lastdb

      This formula ships LastDB Mini only: `lastdbd` + `lastdb` over the owner
      Unix socket. There is no web UI or full-node HTTP server.
    EOS
  end
end

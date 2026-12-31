"""Qualify the Homebrew release on real macOS binaries with synthetic relay state."""
import argparse
import os
import sys
from pathlib import Path
from types import SimpleNamespace

from released_operation_identity import operation_version_arguments
from released_relay import direct_sync_proofs, prepare_relay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--operation", choices=("personal", "shared"), help="Run both when omitted")
    args = parser.parse_args()
    engine, prefix, output = args.engine.resolve(), args.prefix.resolve(), args.output.resolve()
    binary = engine / "target" / "debug" / "reference_relay"
    cli, daemon = prefix / "bin" / "lastdb", prefix / "bin" / "lastdbd"
    revision = os.environ["RELEASE_SHA"]
    version = os.environ["RELEASE_VERSION"]
    if not cli.is_file() or not daemon.is_file():
        raise FileNotFoundError("release binaries are missing")
    prepare_relay(engine, revision, binary)
    print(f"Selected release version={version} source={revision}", flush=True)
    output.mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(engine / "scripts" / "operations"), str(engine / "scripts")]
    common = ["--daemon", str(daemon), "--cli", str(cli), "--revision", revision]
    if args.operation in (None, "personal"):
        run_personal(engine, binary, output, common, version)
    if args.operation in (None, "shared"):
        if direct_sync_proofs(engine):
            run_shared_direct(binary, output, cli, daemon, revision, version)
        else:
            run_shared(engine, binary, output, common, version)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        completed = args.operation or "personal and shared"
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(
                f"Homebrew {version} ({revision}) passed {completed} database "
                "operations with release-matched binaries and local synthetic relay state.\n"
            )


def run_personal(engine, binary, output, common, version):
    # This proof owns and starts its reference_relay processes. It uses the exact
    # installed Homebrew binaries and the matching LastDB source revision.
    import personal_database_proof as personal

    # `merge`: backup, restore, edits on several devices, files. `load`: kills under write load.
    parts = ("merge", "load") if direct_sync_proofs(engine) else ("devices",)
    version_arguments = operation_version_arguments(personal, "Device", version)
    for part in parts:
        sys.argv = [
            str(engine / "scripts/operations/personal_database_proof.py"),
            *common, "--relay-bin", str(binary), "--output", str(output / "personal" / part),
            "--part", part, *version_arguments,
        ]
        personal.main()


def run_shared_direct(binary, output, cli, daemon, revision, version):
    # An owner and three members on real nodes: grants, proposals, refusals, reads after a restart.
    # The case starts and stops its own relay and nodes.
    import app_contract_shared as shared

    proven = shared.run(SimpleNamespace(
        cli=cli, daemon=daemon, relay_bin=binary, revision=revision, version_marker=version, output=output))
    print(f"Shared database behaviors passed: {', '.join(proven)}", flush=True)


def run_shared(engine, binary, output, common, version):
    # The shared proof needs to inspect local relay data as well as its HTTP routes.
    # Keep this separate relay and every proof home under the caller's temporary root.
    shared_root = output / "shared"
    shared_root.mkdir()
    import shared_database_proof as shared
    from personal_proof_nodes import Relay

    version_arguments = operation_version_arguments(shared, "Member", version)
    relay = Relay(binary, shared_root)
    try:
        relay.start()
        sys.argv = [
            str(engine / "scripts/operations/shared_database_proof.py"),
            *common, "--relay-url", relay.url, "--relay-data", str(relay.data),
            "--output", str(shared_root / "proof"),
            *version_arguments,
        ]
        shared.main()
    finally:
        relay.stop()


if __name__ == "__main__":
    main()

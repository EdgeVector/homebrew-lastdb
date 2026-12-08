"""Qualify the Homebrew release on real macOS binaries with synthetic relay state."""
from pathlib import Path
import os
import sys

from released_operation_identity import operation_version_arguments


def main():
    engine, prefix, output = map(Path, sys.argv[1:])
    engine, prefix, output = engine.resolve(), prefix.resolve(), output.resolve()
    binary = engine / "target" / "debug" / "reference_relay"
    cli, daemon = prefix / "bin" / "lastdb", prefix / "bin" / "lastdbd"
    revision = os.environ["RELEASE_SHA"]
    version = os.environ["RELEASE_VERSION"]
    if not binary.is_file() or not cli.is_file() or not daemon.is_file():
        raise FileNotFoundError("release binaries or reference_relay are missing")
    if len(revision) != 40:
        raise ValueError("invalid source revision")
    print(f"Selected release version={version} source={revision}", flush=True)
    output.mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(engine / "scripts" / "operations"), str(engine / "scripts")]

    # This proof owns and starts its reference_relay processes. It uses the exact
    # installed Homebrew binaries and the matching LastDB source revision.
    import personal_database_proof as personal

    sys.argv = [
        str(engine / "scripts/operations/personal_database_proof.py"),
        "--daemon", str(daemon), "--cli", str(cli), "--relay-bin", str(binary),
        "--revision", revision, "--output", str(output / "personal"),
        "--part", "devices",
        *operation_version_arguments(personal, "Device", version),
    ]
    personal.main()

    # The shared proof needs to inspect local relay data as well as its HTTP routes.
    # Keep this separate relay and every proof home under the caller's temporary root.
    shared_root = output / "shared"
    shared_root.mkdir()
    import shared_database_proof as shared
    from personal_proof_nodes import Relay

    version_arguments = operation_version_arguments(shared, "Member", version)
    relay = Relay(binary, shared_root)
    relay.start()
    try:
        sys.argv = [
            str(engine / "scripts/operations/shared_database_proof.py"),
            "--daemon", str(daemon), "--cli", str(cli), "--relay-url", relay.url,
            "--relay-data", str(relay.data), "--revision", revision,
            "--output", str(shared_root / "proof"),
            *version_arguments,
        ]
        shared.main()
    finally:
        relay.stop()

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(
                f"Homebrew {version} ({revision}) passed personal and shared database "
                "operations with release-matched binaries and local synthetic relay state.\n"
            )


if __name__ == "__main__":
    main()

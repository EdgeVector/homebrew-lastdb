"""Verify the Direct Sync reference relay and proofs from the release's own source checkout."""
import subprocess


def prepare_relay(engine, revision, binary):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=engine, text=True).strip()
    if head != revision:
        raise RuntimeError("Relay source differs from the installed release manifest")
    target = engine / "target" / "debug"
    if not binary.is_file() or binary.resolve() != (target / "reference_relay").resolve():
        raise RuntimeError("Expected the reference relay built from the release checkout")
    if not (engine / "scripts" / "operations" / "member_node.py").is_file():
        raise RuntimeError("Expected Direct Sync operation proofs in the release checkout")

"""Select the relay protocol and signing tool from the package's own source checkout."""
import json
import os
import subprocess


def direct_sync_proofs(engine):
    """The release proves its databases through Direct Sync. Releases up to 0.24.8 used the relay log."""
    return (engine / "scripts/operations/member_node.py").is_file()


def prepare_relay(engine, revision, binary):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=engine, text=True).strip()
    if head != revision:
        raise RuntimeError("Relay source differs from the installed release manifest")
    target = engine / "target" / "debug"
    if not binary.is_file() or binary.resolve() != (target / "reference_relay").resolve():
        raise RuntimeError("Expected the reference relay built from the release checkout")
    spec = json.loads((engine / "contracts/snapshots/lastdb-cloud-relay.openapi.json").read_text())
    read_path, = [path for path, methods in spec["paths"].items()
                  if methods.get("post", {}).get("operationId") == "logRead"]
    if read_path == "/relay/v1/log/read":
        # The 0.23 operation source implements its own signed log requests.
        return read_path
    if read_path != "/relay/v5/log/read":
        raise RuntimeError("Unknown signed log read contract for the released relay")
    # Frame signatures, including those made by relay_post, belong to this exact
    # release. Never select an unrelated tool from the runner's environment.
    tool = target / "frame-tool"
    if not tool.is_file() or not os.access(tool, os.X_OK):
        raise RuntimeError("Missing release-matched frame-tool")
    os.environ["LASTDB_FRAME_TOOL"] = str(tool)
    return read_path

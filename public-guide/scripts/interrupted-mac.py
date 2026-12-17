"""Use only the synthetic notes on a disposable hosted runner."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
    raise SystemExit("Hosted Actions runner required")

home = Path.home() / ".lastdb"
sample = Path(os.environ["RUNNER_TEMP"]).resolve() / "sample.bin"
schema = "notes/Note"


def setup():
    if home.exists():
        raise RuntimeError("Refusing an existing home")
    args = ["lastdb", "setup", "--non-interactive", "--json"]
    with subprocess.Popen(args) as running:
        end = time.monotonic() + 90
        while not (home / "upgrade/setup-pending").exists():
            if running.poll() is not None or time.monotonic() >= end:
                raise RuntimeError("Setup never reached its durable pending marker")
            time.sleep(.002)
        running.kill()
        if running.wait() != -9:
            raise RuntimeError("Setup finished before interruption")
    if not json.loads(subprocess.check_output(args))["ready"]:
        raise RuntimeError("Setup did not resume")
    print("Setup resumed from its pending marker.")


def call(operation, body, interrupt=False):
    status = json.loads(subprocess.check_output(["lastdb", "status", "--json"]))
    if not status["running"]:
        raise RuntimeError("No running LastDB service")
    version = status["daemon_build"]
    if version.startswith("0.23."):
        prefix = "/v1/"
    elif version.startswith("0.24."):
        prefix = "/app/v6/"
        if operation == "read":
            body = {"reads": [dict(row, kind="key") for row in body["reads"]]}
    else:
        raise RuntimeError(f"Unreviewed LastDB build: {version}")
    c = http.client.HTTPConnection("localhost", timeout=30)
    c.sock = socket.socket(socket.AF_UNIX)
    c.sock.settimeout(30)
    c.sock.connect(status["socket"])
    try:
        c.request("POST", prefix + operation, json.dumps(body), {"Content-Type": "application/json"})
        if interrupt:
            subprocess.run(["launchctl", "kill", "SIGKILL", f"gui/{os.getuid()}/com.edgevector.lastdbd"],
                           check=True)
        response = c.getresponse()
        if response.status != 200:
            raise RuntimeError(f"{operation} returned {response.status}: {response.read()[:200]}")
        return json.loads(response.read())
    finally:
        c.close()


def item(key, value):
    return {"schema": schema, "key": {"hash": key}, "op": "create",
            "record": {"id": key, "title": "Continuity", "body": value}}


def file_record():
    return item("file", hashlib.sha256(sample.read_bytes()).hexdigest())


def seed():
    with sample.open("xb") as out:
        out.write(os.urandom(65536))
    row = file_record()
    row["file"] = {"path": str(sample), "name": "sample.bin", "media_type": "application/octet-stream"}
    assert call("write", {"mutations": [row]})["written"] == 1


def verify():
    row = file_record()
    read = {"schema": schema, "key": row["key"], "file": True}
    record, = call("read", {"reads": [read]})["results"][0]["records"]
    assert record["record"] == row["record"]
    assert hashlib.sha256(Path(record["file"]["path"]).read_bytes()).hexdigest() == row["record"]["body"]
    print("Sample record and linked file match.")


def crash():
    seed()
    committed = [item(f"ack-{i}", os.urandom(32).hex()) for i in range(16)]
    assert call("write", {"mutations": committed})["written"] == len(committed)
    batch = [item(f"flight-{i}", os.urandom(8192).hex()) for i in range(48)]
    try:
        answer = call("write", {"mutations": batch}, interrupt=True)
    except (http.client.RemoteDisconnected, http.client.IncompleteRead, ConnectionResetError):
        answer = None
    if answer is not None:
        assert answer["written"] == len(batch)
    subprocess.run(["launchctl", "kickstart", f"gui/{os.getuid()}/com.edgevector.lastdbd"], check=True)
    for _ in range(60):
        result = subprocess.run(["lastdb", "status", "--json"], capture_output=True)
        if result.returncode == 0 and json.loads(result.stdout)["running"]:
            break
        time.sleep(1)
    verify()
    for rows, required in [(committed, True), (batch, answer is not None)]:
        found = call("read", {"reads": [{"schema": schema, "key": r["key"]} for r in rows]})["results"]
        assert len(found) == len(rows)
        if not required and all(r.get("records") == [] for r in found):
            continue
        for result, expected in zip(found, rows):
            record, = result["records"]
            assert record["record"] == expected["record"]
    print("Every acknowledged write survived. The interrupted batch is whole or absent.")


{"setup": setup, "seed": seed, "verify": verify, "crash": crash}[sys.argv[1]]()

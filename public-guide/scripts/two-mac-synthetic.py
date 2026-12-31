"""Two hosted Macs exchange bounded synthetic relay snapshots through Actions artifacts."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time
from types import SimpleNamespace

from released_operation_identity import legacy_member_version
from released_relay import direct_sync_proofs, prepare_relay
from stage_outcome import StageRecord

# Stage ids and the criteria each evaluates (contract lastdb.operation.stages/v1).
STAGES = {
    "publisher": (
        ("start-node", ["synthetic relay and released publisher node start on this Mac"]),
        ("publish-invite", ["recipient runs the same Homebrew version", "database, schema and first record written",
                            "read grant and share link sent as an age-encrypted invitation"]),
        ("initial-snapshot", ["first relay entry exists", "bounded relay snapshot packed with its checksum"]),
        ("later-edit", ["recipient acknowledged it is offline", "edit written and reaches a later relay entry"]),
        ("latest-snapshot", ["updated bounded relay snapshot packed", "commit marker sent"]),
        ("recipient-caught-up", ["recipient acknowledged its final catch-up"]),
    ),
    "recipient": (
        ("start-node", ["synthetic relay and released recipient node start on this Mac", "contact sent"]),
        ("accept-invite", ["invitation decrypted", "initial snapshot checksum verified and imported",
                           "invite opens the same database", "first record read"]),
        ("stay-offline", ["relay stopped and offline acknowledged", "value unchanged while offline"]),
        ("catch-up", ["updated snapshot checksum verified and imported", "publisher's edit read after reconnect"]),
    ),
}

PAIR_PORT = 42137
MAX_ARCHIVE_BYTES = 8 * 1024 * 1024
MAX_STATE_BYTES = 16 * 1024 * 1024


def atomic_json(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value), encoding="utf-8")
    temp.replace(path)


def wait_file(path, label, timeout=600):
    path, deadline = Path(path), time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file():
            return path
        time.sleep(2)
    raise TimeoutError(f"timed out waiting for {label}")


def age(arguments, data):
    return subprocess.run(["age", *arguments], input=data, capture_output=True,
                          check=True, timeout=30).stdout


def configure_relay(binary, root):
    from personal_proof_nodes import Relay
    relay = Relay(binary, root)
    relay.port = PAIR_PORT
    relay.url = f"http://127.0.0.1:{PAIR_PORT}"
    return relay


def stop(relay):
    relay.stop()


def pack_snapshot(relay, archive):
    relay.stop()
    try:
        with tarfile.open(archive, "w:gz") as bundle:
            bundle.add(relay.data, arcname="relay-data")
        if archive.stat().st_size > MAX_ARCHIVE_BYTES:
            raise RuntimeError("synthetic relay snapshot exceeded the 8 MiB artifact limit")
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        archive.with_suffix(archive.suffix + ".sha256").write_text(digest + "\n", encoding="ascii")
    finally:
        relay.start()


def import_snapshot(relay, archive, replace):
    """Unpack the publisher's relay state. `replace` drops the state this relay holds; without it the
    two are merged: each owner's files have names of their own, and this Mac's node owns some."""
    archive = Path(archive)
    checksum = archive.with_suffix(archive.suffix + ".sha256")
    expected = checksum.read_text(encoding="ascii").strip()
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()
    if len(expected) != 64 or actual != expected:
        raise RuntimeError("synthetic relay snapshot checksum mismatch")
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        raise RuntimeError("synthetic relay snapshot exceeded the 8 MiB artifact limit")
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        total = sum(member.size for member in members if member.isfile())
        if total > MAX_STATE_BYTES:
            raise RuntimeError("synthetic relay state exceeded the 16 MiB unpacked limit")
        for member in members:
            if (member.name != "relay-data" and not member.name.startswith("relay-data/")) or member.issym() or member.islnk():
                raise RuntimeError("synthetic relay snapshot contains an unsafe path or link")
            target = (relay.data.parent / member.name).resolve()
            if relay.data.parent.resolve() not in target.parents:
                raise RuntimeError("synthetic relay snapshot escaped its temporary root")
        if replace and relay.data.exists():
            shutil.rmtree(relay.data)
        bundle.extractall(relay.data.parent, filter="data")


def on_relay(home, database):
    """The relay holds the first snapshot of `database` and every access grant this node gave for it.

    The node counts the writes of a new database as sent once it cuts that snapshot, before the relay
    has it. It keeps `ready.json` after the snapshot is up, and a file for each grant until the relay
    confirms it.
    """
    place = home / "direct-r2" / database
    return ((place / "ready.json").is_file() and not (place / "bundle.json").exists()
            and not list((place / "grants").glob("*.json")))


def download_handoff(root, filename):
    path = wait_file(Path(root) / filename, filename)
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    role = sys.argv[1]
    root, prefix, version, revision, binary = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5], Path(sys.argv[6])
    stages = StageRecord(os.environ.get("STAGE_OUTCOME_FILE") or None, "two-mac-synthetic-" + role, STAGES[role],
                         "ephemeral hosted runner; synthetic relay and homes are temporary")
    stages.cleanup("not_applicable", "ephemeral hosted runner; synthetic relay and homes are temporary")
    stages.target("version", version)
    stages.target("source", revision)
    stages.target("formula_commit", os.environ.get("FORMULA_COMMIT", ""))
    stages.begin("start-node")
    try:
        run(role, root, prefix, version, revision, binary, stages)
    except BaseException as error:
        stages.finish("failed", 1, "stopped: " + type(error).__name__)
        raise
    stages.finish("passed", 0)


def run(role, root, prefix, version, revision, binary, stages):
    root, prefix, binary = root.resolve(), prefix.resolve(), binary.resolve()
    root.mkdir(parents=True, exist_ok=True)
    engine = (Path(os.environ["GITHUB_WORKSPACE"]) / "engine").resolve()
    log_read = prepare_relay(engine, revision, binary)
    legacy = log_read == "/relay/v1/log/read"
    direct = direct_sync_proofs(engine)
    sys.path[:0] = [str(engine / "scripts" / "operations"), str(engine / "scripts")]
    import v1_records as v1
    if direct:
        import member_node as shared
    else:
        import shared_database_proof as shared
        from shared_proof_relay import node_hex, relay_post, signer, stream_head

    args = SimpleNamespace(cli=prefix / "bin/lastdb", daemon=prefix / "bin/lastdbd",
                           revision=revision, version_marker=version,
                           relay_url=f"http://127.0.0.1:{PAIR_PORT}")
    relay_root = root / "local-relay"
    relay_root.mkdir()
    relay = configure_relay(binary, relay_root)
    peer = None

    def member(name):
        if direct:
            return shared.Member(name, args, root, relay)
        created = shared.Member(name, args, root)
        legacy_member_version(created, version)
        return created

    def sent(previous=0):
        """The relay holds every write of the database, and more than `previous` writes."""
        if direct:
            return shared.uploaded(peer.node, peer.db) and on_relay(peer.node.home, peer.db)
        return stream_head(relay, peer, peer.db) > previous

    def write(item):
        if legacy:
            return peer.post("/v1/write", {"mutations": [item]})
        # The current contract moves the database from the item to the request.
        return peer.post(v1.contract.route("write")["path"], v1.contract.write_request([item]))

    def current():
        try:
            row = peer.row("sample")
        except (FileNotFoundError, ConnectionError):
            return None
        return hashlib.sha256(row["record"]["note"].encode()).hexdigest() if row else None

    try:
        if role == "publisher":
            relay.start()
            # Member enables local relay publication only for the release's owner role.
            peer = member("publisher" if legacy else "owner")
            peer.start()
            stages.passed("start-node")
            stages.begin("publish-invite")
            contact = download_handoff(root, "contact.json")
            if contact["version"] != version or contact["source"] != revision:
                raise RuntimeError("Homebrew release changed between the two runners")
            peer.db = peer.act(action="create", name="synthetic-two-mac")["database"]["id"]
            schema = shared.definition(shared.SCHEMA, "Hash", ["id", "note"])
            schema.pop("source", None)
            peer.act(action="declare_schema", database=peer.db, schema=schema)
            first, second = os.urandom(32).hex(), os.urandom(32).hex()
            item = v1.create_item(shared.SCHEMA, {"hash": "sample"},
                                  {"id": "sample", "note": first}, database=peer.db)
            status, reply = write(item)
            shared.require(status == 200 and reply.get("written") == 1, "publisher sample write failed")
            expires = int(time.time() * 1000) + 900_000
            grant = peer.act(action="grant", database=peer.db, grantee=contact["key"], role="read",
                             until_ms=expires)
            link = peer.act(action="share_link", database=peer.db)["link"]
            stream = {} if direct else {"publisher": node_hex(peer), "device": signer(peer, peer.db).device_id()}
            envelope = json.dumps({
                "link": link, "db": peer.db, **stream, "expires": expires,
                "initial": hashlib.sha256(first.encode()).hexdigest(),
                "final": hashlib.sha256(second.encode()).hexdigest(),
            }).encode()
            (root / "invite.age").write_bytes(age(["-r", contact["address"]], envelope))
            stages.passed("publish-invite")
            stages.begin("initial-snapshot")
            if not legacy:
                # A nonzero stream head alone could belong to an earlier schema or data entry.
                shared.wait("read grant published to the relay", lambda: peer.act(
                    action="publication_status", database=peer.db, entry_id=grant["entry_id"],
                    seq=grant["seq"])["status"] == "published")
            shared.wait("publisher's first relay entry", sent)
            pack_snapshot(relay, root / "relay-initial.tar.gz")
            stages.passed("initial-snapshot")
            stages.begin("later-edit")

            wait_file(root / "offline.json", "recipient offline acknowledgement")
            previous = 0 if direct else stream_head(relay, peer, peer.db)
            row = peer.row("sample")
            edited = v1.replace_item(shared.SCHEMA, {"hash": "sample"},
                                     {"id": "sample", "note": second}, row["revision"], database=peer.db)
            status, reply = write(edited)
            shared.require(status == 200 and reply.get("written") == 1, "publisher edit failed")
            shared.wait("publisher's later relay entry", lambda: sent(previous))
            shared.wait("publisher's final local value",
                        lambda: current() == hashlib.sha256(second.encode()).hexdigest())
            stages.passed("later-edit")
            stages.begin("latest-snapshot")
            pack_snapshot(relay, root / "relay-latest.tar.gz")
            atomic_json(root / "committed.json", {"committed": True})
            stages.passed("latest-snapshot")
            stages.begin("recipient-caught-up")
            wait_file(root / "recipient-done.json", "recipient final catch-up acknowledgement")
            stages.passed("recipient-caught-up")
            print("Two physical Macs exchanged initial and updated encrypted relay snapshots.", flush=True)

        elif role == "recipient":
            private_key = root / "transport-key"
            subprocess.run(["age-keygen", "-o", str(private_key)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            address = subprocess.check_output(["age-keygen", "-y", str(private_key)], text=True).strip()
            relay.start()
            peer = member("recipient")
            peer.start()
            atomic_json(root / "contact.json", {"key": peer.key, "address": address,
                                                "version": version, "source": revision})
            stages.passed("start-node")
            stages.begin("accept-invite")
            wait_file(root / "invite.age", "encrypted invitation")
            envelope = json.loads(age(["-d", "-i", str(private_key)], (root / "invite.age").read_bytes()))
            wait_file(root / "relay-initial.tar.gz", "initial synthetic relay state")
            wait_file(root / "relay-initial.tar.gz.sha256", "initial relay checksum")
            relay.stop()
            import_snapshot(relay, root / "relay-initial.tar.gz", replace=not direct)
            relay.start()
            peer.db = envelope["db"]
            accepted = peer.act(action="accept", link=envelope["link"])["database"]["id"]
            shared.require(accepted == peer.db, "invite opened a different synthetic database")
            shared.wait("first record on recipient Mac", lambda: current() == envelope["initial"])
            if not direct:
                stream = ({"writer_key": envelope["publisher"], "device_id": envelope["device"]} if legacy
                          else {"signer": envelope["publisher"], "stream": envelope["device"]})
                status, answer = relay_post(relay, signer(peer, peer.db), peer.db, node_hex(peer), log_read,
                                            {"database_id": peer.db, **stream, "from_seq": 1, "limit": 1})
                shared.require(status == 200, f"initial publisher log read returned HTTP {status}")
                shared.require(answer.get("entries"), "initial publisher log was empty")
            stages.passed("accept-invite")
            stages.begin("stay-offline")
            relay.stop()
            atomic_json(root / "offline.json", {"offline": True})
            wait_file(root / "relay-latest.tar.gz", "updated synthetic relay state")
            wait_file(root / "relay-latest.tar.gz.sha256", "updated relay checksum")
            wait_file(root / "committed.json", "publisher commit marker")
            shared.require(current() == envelope["initial"], "offline recipient changed before reconnect")
            stages.passed("stay-offline")
            stages.begin("catch-up")
            import_snapshot(relay, root / "relay-latest.tar.gz", replace=not direct)
            relay.start()
            shared.wait("publisher's edit after reconnect", lambda: current() == envelope["final"])
            stages.passed("catch-up")
            atomic_json(root / "recipient-done.json", {"caught_up": True})
            print("Recipient Mac stayed offline, then caught up from the publisher's newer relay snapshot.",
                  flush=True)
        else:
            raise ValueError(f"unknown role: {role}")
    except Exception:
        if direct and peer is not None:
            shared.dump([peer])
        raise
    finally:
        try:
            if peer is not None:
                peer.node.close()
        finally:
            relay.stop()


if __name__ == "__main__":
    main()

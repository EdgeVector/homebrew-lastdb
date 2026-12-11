"""Versioned per-stage outcome record for a qualification operation.

Contract lastdb.operation.stages/v1, the Python form of stage-outcome.sh for
operations written in Python (the two-Mac synthetic participants).
The record is bounded metadata only: stage ids, statuses, times, the criteria
each stage evaluated, the exact target identity and the cleanup outcome. It
never contains credentials, invitation material, provider bodies or logs.

Every expected stage is written as not_started before the operation begins.
A stage that is running when the operation stops is failed, or cancelled when
the runner interrupted it. Stages after a failure are blocked; stages after a
cancellation stay not_started. A record whose outcome is still "running" was
never finalized, and a reader must treat it as unknown.

A reader binds the record to the provider's own run metadata; nothing inside
the record authenticates its producer.
"""

from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import re
import sys

CONTRACT = "lastdb.operation.stages/v1"
CLEANUP_STATUSES = ("not_applicable", "pending", "passed", "failed", "unknown")
_SAFE = re.compile(r"[A-Za-z0-9_.:/@+-]{1,200}")


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _detail(text):
    text = str(text or "")
    return text[:200] or None


class StageRecord:
    """Writes the record atomically after every transition. A path of None disables it."""

    def __init__(self, path, operation, stages, cleanup_detail):
        self.path = Path(path) if path else None
        self.current = None
        self.final = False
        self.record = {
            "contract": CONTRACT,
            "producer": {
                "repository": os.environ.get("GITHUB_REPOSITORY", ""),
                "workflow_ref": os.environ.get("GITHUB_WORKFLOW_REF", ""),
                "workflow_sha": os.environ.get("GITHUB_WORKFLOW_SHA", ""),
                "sha": os.environ.get("GITHUB_SHA", ""),
                "run_id": os.environ.get("GITHUB_RUN_ID", ""),
                "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT", ""),
                "job": os.environ.get("GITHUB_JOB", ""),
                "operation": operation,
            },
            "target": {},
            "started_at": _now(), "completed_at": None, "outcome": "running", "exit_code": None,
            "stages": [{"id": stage_id, "criteria": list(criteria), "status": "not_started",
                        "started_at": None, "completed_at": None, "detail": None}
                       for stage_id, criteria in stages],
            "cleanup": {"status": "pending", "detail": _detail(cleanup_detail)},
        }
        self._write()

    def _write(self):
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(json.dumps(self.record, indent=1, sort_keys=True) + "\n")
        os.replace(temporary, self.path)

    def _stage(self, stage_id):
        for stage in self.record["stages"]:
            if stage["id"] == stage_id:
                return stage
        raise KeyError(stage_id)

    def status(self, stage_id):
        return self._stage(stage_id)["status"]

    def target(self, key, value):
        """Bind one target identity value. Only plain identifiers are recorded."""
        value = str(value or "")
        if value and _SAFE.fullmatch(value):
            self.record["target"][key] = value
            self._write()

    def begin(self, stage_id):
        stage = self._stage(stage_id)
        stage.update(status="running", started_at=_now())
        self.current = stage_id
        self._write()

    def end(self, stage_id, status, detail=None):
        """End a stage as passed, failed or cancelled."""
        stage = self._stage(stage_id)
        stage.update(status=status, completed_at=_now(), detail=_detail(detail))
        if self.current == stage_id:
            self.current = None
        self._write()

    def passed(self, stage_id, detail=None):
        self.end(stage_id, "passed", detail)

    def cleanup(self, status, detail):
        if status not in CLEANUP_STATUSES:
            status = "unknown"
        self.record["cleanup"] = {"status": status, "detail": _detail(detail)}
        self._write()

    def finish(self, outcome, exit_code, detail=None):
        """Finalize once. outcome is passed, failed or cancelled."""
        if self.final:
            return
        self.final = True
        at = _now()
        stages = self.record["stages"]
        if outcome == "passed" and any(stage["status"] != "passed" for stage in stages):
            outcome = "failed"
        seen = False
        for stage in stages:
            if stage["id"] == self.current:
                seen = True
                stage.update(status="cancelled" if outcome == "cancelled" else "failed", completed_at=at,
                             detail=_detail(detail or "stopped with exit code %d" % exit_code))
            elif stage["status"] == "not_started" and seen and outcome == "failed":
                stage.update(status="blocked", detail="blocked by the failed stage " + str(self.current))
        if self.record["cleanup"]["status"] == "pending":
            self.record["cleanup"] = {"status": "unknown", "detail": "cleanup did not report an outcome"}
        self.record.update(completed_at=at, outcome=outcome, exit_code=exit_code)
        self._write()
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary and self.path:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write("Stage outcome (%s): %s. %s. Cleanup: %s.\n" % (
                    CONTRACT, outcome, ", ".join("%s=%s" % (s["id"], s["status"]) for s in stages),
                    self.record["cleanup"]["status"]))


def finalize_unfinished(path, outcome="cancelled"):
    """The producer stopped before it finalized: mark its running stage and outcome.

    Runs from an `if: failure() || cancelled()` workflow step with outcome failed or
    cancelled. A finalized record is left alone.
    """
    path = Path(path)
    if not path.is_file():
        return
    record = json.loads(path.read_text())
    if record.get("contract") != CONTRACT or record.get("outcome") != "running":
        return
    at = _now()
    outcome = "failed" if outcome == "failed" else "cancelled"
    seen = False
    for stage in record["stages"]:
        if stage["status"] == "running":
            seen = True
            stage.update(status=outcome, completed_at=at, detail="the job stopped before this stage finished")
        elif stage["status"] == "not_started" and seen and outcome == "failed":
            stage.update(status="blocked", detail="blocked by an unfinished stage")
    if record["cleanup"]["status"] == "pending":
        record["cleanup"] = {"status": "unknown", "detail": "the job stopped before cleanup reported"}
    record.update(completed_at=at, outcome=outcome, exit_code=None)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
    os.replace(temporary, path)


if __name__ == "__main__":
    # python3 stage_outcome.py finalize <file> failed|cancelled
    if len(sys.argv) == 4 and sys.argv[1] == "finalize":
        finalize_unfinished(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit("usage: stage_outcome.py finalize <file> failed|cancelled")

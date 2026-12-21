#!/usr/bin/env python3
"""Resume the qualified formula's original publisher, without new release bytes."""

import json
import os
from pathlib import Path
import re
import subprocess


def gh(path, payload=None):
    command = ["gh", "api", path]
    if payload is not None:
        command += ["--method", "POST", "--input", "-"]
    result = subprocess.run(command, input=json.dumps(payload) if payload else None,
                            text=True, capture_output=True, timeout=45)
    if result.returncode:
        raise RuntimeError("GitHub recovery request failed")
    return json.loads(result.stdout or "null")


def rows(path, key):
    collected = []
    for page in range(1, 21):
        result = gh(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        batch = result[key]
        collected.extend(batch)
        if len(batch) < 100:
            if result.get("total_count", len(collected)) != len(collected):
                raise RuntimeError("Recovery inventory is incomplete")
            return collected
    raise RuntimeError("Recovery inventory exceeds its bounded history")


def main():
    repository = os.environ["GITHUB_REPOSITORY"]
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise RuntimeError("Recovery requires accepted main")
    root = Path(__file__).resolve().parents[1]
    formula = (root / "Formula/lastdb.rb").read_text()
    version = re.search(r'^  version "(\d+\.\d+\.\d+)"$', formula, re.M)
    if not version:
        raise RuntimeError("The accepted formula has no stable version")
    version = version[1]
    prefix = f"repos/{repository}/"
    release = gh(prefix + f"releases/tags/v{version}")
    if release.get("draft") or release.get("author", {}).get("login") != "github-actions[bot]":
        raise RuntimeError("The formula release is not a published workflow candidate")
    if release.get("prerelease") is False:
        print(f"Stable {version} is already finalized; no recovery needed.")
        return
    runs = rows(prefix + "actions/workflows/post-promotion-qualification.yml/runs?branch=main", "workflow_runs")
    qualified = []
    for run in runs:
        if (run.get("event") in ("push", "workflow_dispatch") and run.get("status") == "completed"
                and run.get("conclusion") == "success"
                and run.get("path") == ".github/workflows/post-promotion-qualification.yml"
                and run.get("head_repository", {}).get("full_name") == repository):
            result = subprocess.run(["git", "show", run["head_sha"] + ":Formula/lastdb.rb"],
                                    cwd=root, capture_output=True, text=True, timeout=30)
            if result.returncode == 0 and result.stdout == formula:
                qualified.append(run)
    if not qualified:
        raise RuntimeError("The exact accepted formula has no successful operational qualification")
    publishers = rows(prefix + "actions/workflows/stable-publisher.yml/runs", "workflow_runs")
    if any(run.get("status") != "completed" for run in publishers):
        print("The original publisher is still active; recovery leaves it in control.")
        return
    title = f"Recover stable/{version}"
    attempts = [run for run in publishers if run.get("display_title") == title]
    if len(attempts) >= 3:
        raise RuntimeError("Three qualified recovery attempts failed; operator diagnosis is required")
    # The original receiver rechecks signatures, exact native source, merged PR,
    # required checks, and fresh accepted-main product qualification before finalizing.
    # repo-layer-check-ok: Dispatch only this repository's original signed publisher.
    gh(prefix + "actions/workflows/stable-publisher.yml/dispatches",
       {"ref": "main", "inputs": {"branch": f"stable/{version}", "recover": "true"}})
    print(f"Dispatched {title} through the original strict receiver; completion is pending.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        message = str(error) if type(error) is RuntimeError else "Stable recovery failed"
        print("::error::" + message)
        raise SystemExit(1) from None

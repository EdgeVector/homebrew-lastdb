#!/usr/bin/env python3
"""Bootstrap a stable publisher only from accepted LastDB source history."""

import os
from pathlib import Path
import re
import subprocess
import tempfile


TAP = "EdgeVector/homebrew-lastdb"
NATIVE = "https://github.com/EdgeVector/lastdb.git"
VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
FIELDS = ("LastDB-Publisher", "Source", "Validation", "Candidate")


def require(value, label):
    if not value:
        raise RuntimeError("stable publisher " + label)


def git(environment, root, *arguments, stage):
    result = subprocess.run(["git", "-C", str(root), *arguments], env=environment,
                            capture_output=True, text=True, timeout=120)
    require(result.returncode == 0, stage + " failed")
    return result.stdout.strip()


def metadata(message, version):
    lines = message.splitlines()
    require(len(lines) == 6 and lines[0] == "Promote smoke-tested LastDB " + version
            and lines[1] == "", "commit metadata is invalid")
    result = {}
    for expected, line in zip(FIELDS, lines[2:]):
        key, separator, value = line.partition(": ")
        require(separator and key == expected, "commit metadata is invalid")
        result[key] = value
    require(result["LastDB-Publisher"] == "v1", "protocol is unsupported")
    return result


def main():
    event = os.environ.get("GITHUB_EVENT_NAME")
    branch = os.environ.get("STABLE_BRANCH", "")
    match = re.fullmatch("stable/(" + VERSION + ")", branch)
    require(os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_REPOSITORY") == TAP
            and match is not None, "context is invalid")
    require((event == "push" and os.environ.get("GITHUB_REF") == "refs/heads/" + branch)
            or (event == "workflow_dispatch" and os.environ.get("GITHUB_REF") == "refs/heads/main"),
            "event is invalid")
    require(bool(os.environ.get("GH_TOKEN")), "repository token is missing")
    version = match[1]
    root = (Path(os.environ["GITHUB_WORKSPACE"]) / "candidate").resolve(strict=True)
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith(("GIT_CONFIG", "GIT_TRACE", "GIT_CURL_VERBOSE"))}
    environment.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                        "GIT_TERMINAL_PROMPT": "0"})
    head = git(environment, root, "rev-parse", "HEAD", stage="tap checkout")
    if event == "push":
        require(head == os.environ.get("GITHUB_SHA"), "push checkout differs")
    parents = git(environment, root, "rev-list", "--parents", "-n", "1", "HEAD", stage="tap parent").split()
    require(len(parents) == 2, "formula commit must have one parent")
    parent = parents[1]
    git(environment, root, "fetch", "--no-tags", "https://github.com/" + TAP + ".git",
        "refs/heads/main:refs/remotes/origin/main", stage="accepted tap history")
    git(environment, root, "merge-base", "--is-ancestor", parent, "origin/main", stage="accepted tap parent")
    changed = git(environment, root, "diff", "--name-only", "-z", parent, head, stage="formula paths")
    paths = set(changed.rstrip("\0").split("\0"))
    require(bool(paths) and paths <= {"Formula/lastdb.rb", "Formula/folddb.rb"}, "formula paths differ")
    for path in paths:
        entry = git(environment, root, "ls-tree", head, "--", path, stage="formula mode")
        require(entry.startswith("100644 blob "), "formula must be a regular file")
    tag_parent = git(environment, root, "rev-parse", "refs/tags/v" + version + "^{commit}", stage="version tag")
    require(tag_parent == parent, "version tag differs from formula parent")
    fields = metadata(git(environment, root, "log", "-1", "--format=%B", stage="commit metadata"), version)
    source = fields["Source"]
    require(re.fullmatch(r"[0-9a-f]{40}", source) and source != "0" * 40, "source is invalid")
    validation = re.fullmatch(r"https://github\.com/EdgeVector/lastdb/actions/runs/([1-9][0-9]*)",
                              fields["Validation"])
    require(validation is not None, "validation URL is invalid")
    candidate = "stable-candidate-" + version + "-" + source[:9] + "-" + validation[1]
    require(fields["Candidate"] == candidate, "candidate identity differs")
    with tempfile.TemporaryDirectory(prefix="lastdb-stable-source-", dir=os.environ["RUNNER_TEMP"]) as temporary:
        native = Path(temporary) / "lastdb"
        git(environment, root, "clone", "--filter=blob:none", "--single-branch", "--branch", "main",
            "--no-checkout", NATIVE, str(native), stage="accepted native history")
        git(environment, native, "merge-base", "--is-ancestor", source, "HEAD", stage="accepted native source")
        git(environment, native, "checkout", "--detach", source, stage="native checkout")
        require(git(environment, native, "rev-parse", "HEAD", stage="native identity") == source,
                "native checkout differs")
        receiver = native / "scripts/release/stable_receive.py"
        require(receiver.is_file(), "accepted native receiver is missing")
        result = subprocess.run(["python3", str(receiver), "--tap-root", str(root), "--source", source,
                                 "--validation-url", fields["Validation"], "--candidate", candidate,
                                 "--version", version], env=environment, check=False)
        require(result.returncode == 0, "native receiver failed")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Git/provider diagnostics can contain authentication context. Our
        # own failures use closed labels, and unexpected errors stay opaque.
        message = str(error) if type(error) is RuntimeError else "stable publisher operation failed"
        print("::error::" + message)
        raise SystemExit(1) from None

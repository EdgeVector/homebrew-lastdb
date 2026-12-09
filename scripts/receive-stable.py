#!/usr/bin/env python3
"""Bootstrap a stable publisher only from accepted LastDB source history."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request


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


def context():
    event = os.environ.get("GITHUB_EVENT_NAME")
    branch = os.environ.get("STABLE_BRANCH", "")
    match = re.fullmatch("stable/(" + VERSION + ")", branch)
    require(os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_REPOSITORY") == TAP
            and match is not None, "context is invalid")
    require((event == "push" and os.environ.get("GITHUB_REF") == "refs/heads/" + branch)
            or (event == "workflow_dispatch" and os.environ.get("GITHUB_REF") == "refs/heads/main"),
            "event is invalid")
    require(bool(os.environ.get("GH_TOKEN")), "repository token is missing")
    return event, branch, match[1]


def git_environment():
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith(("GIT_CONFIG", "GIT_TRACE", "GIT_CURL_VERBOSE"))
                   and key != "TAP_PR_TOKEN"}
    environment.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                        "GIT_TERMINAL_PROMPT": "0"})
    return environment


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def merged_pull_head(branch):
    query = urllib.parse.urlencode({"state": "all", "head": "EdgeVector:" + branch,
                                    "base": "main", "per_page": 100})
    request = urllib.request.Request("https://api.github.com/repos/" + TAP + "/pulls?" + query,
                                     headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                                              "Accept": "application/vnd.github+json",
                                              "User-Agent": "lastdb-tap-stable-publisher"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
        raw = response.read(1048577)
        require(len(raw) <= 1048576 and 'rel="next"' not in response.headers.get("Link", ""),
                "promotion PR lookup is incomplete")
    pulls = json.loads(raw)
    require(isinstance(pulls, list) and len(pulls) == 1, "promotion PR identity is ambiguous")
    pull = pulls[0]
    head, base = pull.get("head") or {}, pull.get("base") or {}
    number, sha = pull.get("number"), head.get("sha", "")
    require(type(number) is int and number > 0 and pull.get("state") == "closed"
            and isinstance(pull.get("merged_at"), str) and bool(pull["merged_at"])
            and head.get("ref") == branch and (head.get("repo") or {}).get("full_name") == TAP
            and base.get("ref") == "main" and (base.get("repo") or {}).get("full_name") == TAP
            and re.fullmatch(r"[0-9a-f]{40}", sha) and sha != "0" * 40,
            "merged promotion PR differs")
    return "refs/pull/" + str(number) + "/head", sha


def resolve_ref():
    event, branch, _ = context()
    if event == "push":
        ref = sha = os.environ.get("GITHUB_SHA", "")
    else:
        root = Path(os.environ["GITHUB_WORKSPACE"]) / "publisher"
        remote_ref = "refs/heads/" + branch
        raw = git(git_environment(), root, "ls-remote", "https://github.com/" + TAP + ".git",
                  remote_ref, stage="candidate branch lookup")
        if raw:
            parts = raw.split()
            require(len(parts) == 2 and parts[1] == remote_ref, "candidate branch response is invalid")
            ref = sha = parts[0]
        else:
            ref, sha = merged_pull_head(branch)
    require(re.fullmatch(r"[0-9a-f]{40}", sha) and sha != "0" * 40, "candidate SHA is invalid")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write("ref=" + ref + "\nsha=" + sha + "\n")
    print("Resolved the exact stable candidate checkout.")


def main():
    event, _, version = context()
    root = (Path(os.environ["GITHUB_WORKSPACE"]) / "candidate").resolve(strict=True)
    environment = git_environment()
    head = git(environment, root, "rev-parse", "HEAD", stage="tap checkout")
    require(head == os.environ.get("STABLE_CANDIDATE_SHA"), "resolved candidate checkout differs")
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
        receiver_env = dict(environment)
        if os.environ.get("TAP_PR_TOKEN"):
            receiver_env["TAP_PR_TOKEN"] = os.environ["TAP_PR_TOKEN"]
        result = subprocess.run(["python3", str(receiver), "--tap-root", str(root), "--source", source,
                                 "--validation-url", fields["Validation"], "--candidate", candidate,
                                 "--version", version], env=receiver_env, check=False)
        require(result.returncode == 0, "native receiver failed")


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--resolve-ref", action="store_true")
        arguments = parser.parse_args()
        resolve_ref() if arguments.resolve_ref else main()
    except Exception as error:
        # Git/provider diagnostics can contain authentication context. Our
        # own failures use closed labels, and unexpected errors stay opaque.
        message = str(error) if type(error) is RuntimeError else "stable publisher operation failed"
        print("::error::" + message)
        raise SystemExit(1) from None

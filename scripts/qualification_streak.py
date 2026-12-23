"""Count adjacent formula promotions with protected CI and public qualification."""
import json
import os
import re
import subprocess

REPO = "EdgeVector/homebrew-lastdb"
FORMULA = "Formula/lastdb.rb"
POST = "post-promotion-qualification.yml"
REQUIRED = {
    "ci-required", "tap-checks", "First record on macos-15", "First record on macos-26",
    "upgrade (interim)", "upgrade (interrupted)", "upgrade (withdrawal)", "upgrade (upgrade)",
    "dev / synthetic", "dev / local", "dev / two-mac-synthetic / participant (recipient)",
    "dev / two-mac-synthetic / participant (publisher)",
}


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"], text=True))


def version(sha):
    matches = re.findall(r'^  version "(\d+\.\d+\.\d+)"$', git("show", f"{sha}:{FORMULA}"), re.M)
    if len(matches) != 1:
        raise ValueError("Cannot identify promoted version")
    return tuple(map(int, matches[0].split(".")))


def candidate(sha, source):
    prs = [p for p in api(f"commits/{sha}/pulls")
           if p["merged_at"] and p["merge_commit_sha"] == sha and p["base"]["ref"] == "main"]
    if len(prs) != 1:
        raise ValueError("Expected one protected formula promotion")
    pr = prs[0]
    head = pr["head"]["sha"]
    if (f"Source: {source}" not in pr["body"].splitlines()
            or api(f"contents/{FORMULA}?ref={head}")["sha"] != git("rev-parse", f"{sha}:{FORMULA}")):
        raise ValueError("Candidate formula or source differs from promotion")
    runs = api(f"actions/workflows/ci-required.yml/runs?event=pull_request&head_sha={head}&per_page=100")
    matching = [r for r in runs["workflow_runs"] if r["head_branch"] == pr["head"]["ref"]
                and r["created_at"] <= pr["merged_at"]]
    if not matching:
        raise ValueError("Missing protected candidate run")
    run = max(matching, key=lambda r: r["id"])
    jobs = api(f"actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
    if (run["conclusion"] != "success" or not REQUIRED.issubset(j["name"] for j in jobs)
            or any(j["conclusion"] != "success" or j["completed_at"] > pr["merged_at"] for j in jobs)):
        raise ValueError("Full Mac and DEV checks must finish before promotion")
    return run["html_url"]


def promotion(rev):
    """The commit that put the formula version of `rev` on main. A later commit that edits the
    formula is not a promotion."""
    text = ".".join(map(str, version(rev)))
    found = git("log", "--first-parent", "--format=%H", "-1", f'-S  version "{text}"', rev, "--", FORMULA)
    if not found:
        raise ValueError("Cannot identify the promotion of this version")
    return found


def main():
    current = promotion("HEAD")
    # Main must still hold the bytes that the promotion qualified.
    if git("rev-parse", f"{current}:{FORMULA}") != git("rev-parse", f"HEAD:{FORMULA}"):
        raise ValueError("The formula on main differs from its promotion")
    older = git("log", "--first-parent", "--format=%H", "-1", f"{current}^", "--", FORMULA)
    history = [current] + ([promotion(older)] if older else [])
    version_now = version(current)
    if version_now <= (0, 23, 66):
        print("0/2. This release predates protected candidate qualification.")
        return
    print(f"Candidate checks: {candidate(current, os.environ['SOURCE'])}")
    if len(history) > 1 and (0, 23, 66) < version(history[1]) < version_now:
        # Also accept a dispatch on main while the previous formula was still current.
        valid_heads = set(git("rev-list", "--first-parent", f"{history[1]}^..{current}^").splitlines())
        runs = api(f"actions/workflows/{POST}/runs?branch=main&per_page=100")["workflow_runs"]
        prior = [r for r in runs if r["event"] in ("push", "workflow_dispatch")
                 and r["head_sha"] in valid_heads]
        if prior:
            latest = max(prior, key=lambda r: r["id"])
            if latest["conclusion"] == "success":
                print(f"2/2 consecutive stable releases. Previous qualification: {latest['html_url']}")
                return
    print("1/2 consecutive stable releases. No qualifying adjacent predecessor.")


if __name__ == "__main__":
    main()

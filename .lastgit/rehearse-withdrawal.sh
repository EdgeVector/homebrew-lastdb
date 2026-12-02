#!/usr/bin/env bash
# Only replace the formula in the runner's clone. Never push or edit a live release.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
formula=Formula/lastdb.rb
version() { awk -F'"' '/^  version "/ {print $2}' "$1"; }
candidate="$(version "$formula")"
[[ -n "$candidate" ]]
while read -r previous; do
    git show "$previous:$formula" > "$RUNNER_TEMP/fallback.rb"
    fallback="$(version "$RUNNER_TEMP/fallback.rb")"
    if [[ -n "$fallback" && "$fallback" != "$candidate" ]]; then
        cp "$RUNNER_TEMP/fallback.rb" "$formula"
        git add "$formula"
        git -c user.name=Actions -c user.email=actions@users.noreply.github.com commit -m "Local withdrawal"
        bash .lastgit/qualify-formula.sh
        echo "Withdrew $candidate in an isolated tap. Fresh installation of $fallback passed." >> "$GITHUB_STEP_SUMMARY"
        exit 0
    fi
done < <(git log --first-parent -n 30 --format=%H HEAD -- "$formula")
echo "::error::No previous formula found"
exit 1

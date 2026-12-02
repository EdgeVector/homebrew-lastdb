#!/usr/bin/env bash
# Run the candidate formula on an ephemeral Apple Silicon Actions host.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && $(uname -m) == arm64 && ! -e "$HOME/.lastdb" ]]
export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1
exec </dev/null
started=$SECONDS
brew tap edgevector/lastdb "$GITHUB_WORKSPACE"
tap="$(brew --repository edgevector/lastdb)"
cmp Formula/lastdb.rb "$tap/Formula/lastdb.rb"
brew install edgevector/lastdb/lastdb </dev/null
version="$(awk -F'"' '/^  version "/ {print $2}' Formula/lastdb.rb)"
[[ -n "$version" ]]
previous="$(git show "${BASE:-HEAD}:Formula/lastdb.rb" 2>/dev/null || true)"
if [[ "$previous" == *"lastdb setup --"* ]] || grep -q 'lastdb setup --' Formula/lastdb.rb || lastdb setup --help >/dev/null 2>&1; then
    lastdb setup --non-interactive --json </dev/null | jq -e --arg v "$version" '.ready and ((.database.build | split(" ")[0]) == $v)'
    (
        cd "$GITHUB_WORKSPACE/public-guide"
        source scripts/quickstart-record.sh
        out="$(mktemp -d "$RUNNER_TEMP/first-record.XXXXXX")"
        write_first_record
        read_first_record
    )
    elapsed=$((SECONDS - started))
    echo "Candidate $version returned the exact tutorial and unique records in ${elapsed}s (target under 60s, guide $(git -C public-guide rev-parse --short HEAD))." | tee -a "$GITHUB_STEP_SUMMARY"
    if (( elapsed >= 60 )); then
        echo "::error::The candidate took ${elapsed}s to return the first record. It must finish in under one minute."
        exit 1
    fi
    lastdb setup --non-interactive --json </dev/null | jq -e '.ready and .database.action == "reused"'
    # This public app is a fixture. The customer supplies their chosen ID.
    lastdb setup --app lastsecrets --non-interactive --json </dev/null > "$RUNNER_TEMP/app-setup.json"
    revision="$(jq -er 'select(.ready and .app.id == "lastsecrets") | .app.revision' "$RUNNER_TEMP/app-setup.json")"
    lastdb app status lastsecrets --check --json | jq -e --arg rev "$revision" '.[0] | .state == "current" and .installed_release == $rev'
else
    # Pre-setup releases of the same self-updating service.
    lastdb service install --json </dev/null
fi
lastdb status --json | jq -e --arg v "$version" '.running and .daemon_build == $v'

#!/usr/bin/env bash
# Public install operation. Only run on a fresh, ephemeral Apple Silicon Actions host.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && $(uname -m) == arm64 && ! -e "$HOME/.lastdb" ]]
! command -v lastdb >/dev/null || { echo 'Expected a clean runner' >&2; exit 1; }
for label in com.edgevector.lastdbd com.edgevector.lastdb-app-registry; do
    [[ ! -e "$HOME/Library/LaunchAgents/$label.plist" ]]
    if launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1; then exit 1; fi
done
exec </dev/null
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
commands="$(node --input-type=module -e 'import { QUICKSTART } from "./src/content/operations.js"; console.log(JSON.stringify(QUICKSTART))')"
install="$(jq -er .install <<< "$commands")"
app_command="$(jq -er .app <<< "$commands")"
if [[ ${CHECK_PUBLIC_SITE:-false} == true ]]; then
    python3 scripts/verify-live-quickstart.py "$commands"
fi
out="$(mktemp -d "$RUNNER_TEMP/quickstart.XXXXXX")"
source scripts/quickstart-record.sh
# Hosted images can suppress routine Homebrew work. Time the normal user invocation.
unset HOMEBREW_NO_AUTO_UPDATE HOMEBREW_NO_INSTALL_CLEANUP
started=$SECONDS
# Execute the copy block as published. Homebrew's stdout is human-readable.
# The anonymous tap clone occasionally hits a transient GitHub auth challenge
# (seen on this same job, fixed by a plain re-run); retry a few times rather
# than failing the job on that one external hiccup.
tap_dir="$(brew --repo edgevector/lastdb)"
for attempt in 1 2 3; do
    if bash -c "$install" > "$out/install.log"; then
        break
    fi
    if (( attempt == 3 )); then
        cat "$out/install.log" >&2
        exit 1
    fi
    rm -rf "$tap_dir"
    sleep 5
done
cold=$((SECONDS - started))
version="$(brew list --versions lastdb | awk '{print $2}')"
lastdb status --json | jq -e --arg v "$version" '.running and .daemon_build == $v'
write_first_record
read_first_record
first_read=$((SECONDS - started))
echo "LastDB $version with Homebrew present: ready in ${cold}s, first verified write and read in ${first_read}s (target under 60s)." |
    tee -a "$GITHUB_STEP_SUMMARY"
if (( first_read >= 60 )); then
    echo "::error::The published path took ${first_read}s to return the first record. It must finish in under one minute."
    exit 1
fi

id="$(lastdb db create quickstart-check --json | jq -er '.id')"
bash -c "${install#* && }" | jq -e '.ready and .app == null and .database.action == "reused"'
bash -c 'lastdb db list --json' | jq -e --arg id "$id" '.databases | any(.id == $id and .name == "quickstart-check")'
# Public fixtures have different manifests and use the identical CLI contract.
for app in lastsecrets brain; do
    start=$SECONDS
    cmd="${app_command/--app lastsecrets/--app $app}"
    bash -c "$cmd" > "$out/$app.json"
    rev="$(jq -er --arg app "$app" 'select(.ready and .app.id == $app and .app.state == "ready") | .app.revision' "$out/$app.json")"
    bash -c 'lastdb app status "$1" --check --json' _ "$app" |
        jq -e --arg rev "$rev" '.[0] | .state == "current" and .installed_release == $rev'
    echo "$app ready in $((SECONDS - start))s at $rev." >> "$GITHUB_STEP_SUMMARY"
done

# Unload both fresh-install services, then restore them from their retained
# definitions. bootout returning and print failing establish an actual stop.
domain="gui/$(id -u)"
operation() {
    node --input-type=module -e 'import { OPERATION_COMMANDS as ops } from "./src/content/operations.js"; console.log(ops[process.argv[1]])' "$1"
}
stop="$(operation stopFreshServices)"
resume="$(operation resumeFreshServices)"
remove="$(operation uninstallFormula)"
echo "Stopping the default managed services"
bash -ex -c "$stop"
for label in com.edgevector.lastdb-app-registry com.edgevector.lastdbd; do
    for attempt in {1..30}; do
        if ! launchctl print "$domain/$label" >/dev/null 2>&1; then break; fi
        sleep 1
    done
    if launchctl print "$domain/$label" >/dev/null 2>&1; then
        echo "LaunchAgent still loaded after stopping: $label" >&2
        exit 1
    fi
done
bash -e -c "$remove"
export PATH="$HOME/.local/bin:$PATH"
hash -r
[[ -x "$HOME/.lastdb/current/lastdb" ]]
bash -ex -c "$resume"
wait_for_release "$version"
read_first_record
echo 'Removed the bootstrap formula, stopped both jobs and read both full records after restarting the managed node.' >> "$GITHUB_STEP_SUMMARY"

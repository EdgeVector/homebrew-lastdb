#!/usr/bin/env bash
# Rehearse only on a disposable macOS runner. Both binaries are published builds.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && $(uname -m) == arm64 && ! -e "$HOME/.lastdb" ]]
for label in com.edgevector.lastdbd com.edgevector.lastdb-app-registry; do
    [[ ! -e "$HOME/Library/LaunchAgents/$label.plist" ]]
    if launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1; then exit 1; fi
done
exec </dev/null
source scripts/quickstart-record.sh
out="$(mktemp -d "$RUNNER_TEMP/stable-upgrade.XXXXXX")"
brew install edgevector/lastdb/lastdb
version="$(brew list --versions lastdb | awk '{print $2}')"
repo=EdgeVector/homebrew-lastdb
asset=lastdb-aarch64-apple-darwin.tar.gz
gh api "repos/$repo/releases?per_page=100" > "$out/releases.json"
# Choose the largest stable version strictly below the installed formula.
previous="$(jq -er --arg v "$version" '
    def semver: split(".") | map(tonumber);
    [.[] | select(.draft == false and .prerelease == false) | .tag_name |
     select(test("^v[0-9]+\\.[0-9]+\\.[0-9]+$")) | ltrimstr("v") |
     select(semver < ($v | semver))] | max_by(semver) // empty' "$out/releases.json")"
# The release metadata advertises intentional home-format breaks. Keep a
# same-format update and rollback in the drill on both sides of such a release.
format() {
    jq -er --arg t "v$1" '.[] | select(.tag_name==$t) | .body | capture("Home format (?<n>[0-9]+), API").n' "$out/releases.json"
}
download_pair() {
    local v="$1" sha
    sha="$(jq -er --arg tag "v$v" --arg asset "$asset" '
        .[] | select(.tag_name == $tag) | .assets[] | select(.name == $asset) |
        .digest | select(test("^sha256:[a-f0-9]{64}$")) | ltrimstr("sha256:")' "$out/releases.json")"
    mkdir "$out/$v"
    gh release download "v$v" -R "$repo" -p "$asset" -D "$out/$v" >&2
    (cd "$out/$v" && printf '%s  %s\n' "$sha" "$asset" | shasum -a 256 -c - && tar -xzf "$asset") >&2
    find "$out/$v" -type f -name lastdb
}
start_version="$previous"
target_version="$version"
target_pair="$(brew --prefix lastdb)/bin"
previous_format="$(format "$previous")"
current_format="$(format "$version")"
if [[ "$previous_format" != "$current_format" ]]; then
    start_version="$(jq -er --arg v "$previous" --arg f "$previous_format" '
        def semver: split(".") | map(tonumber);
        [.[] | select(.draft == false and .prerelease == false) |
         select(.body | contains("Home format " + $f + ", API")) | .tag_name |
         select(test("^v[0-9]+\\.[0-9]+\\.[0-9]+$")) | ltrimstr("v") |
         select(semver < ($v|semver))] | max_by(semver) // empty' "$out/releases.json")"
    target_version="$previous"
    previous_cli="$(download_pair "$previous")"
    target_pair="$(dirname "$previous_cli")"
fi
scenario="${SCENARIO:-upgrade}"
if [[ "$scenario" == interim ]]; then
    start_version=0.23.62
    gh api "repos/$repo/releases/tags/v$start_version" | jq -e '[.]' > "$out/releases.json"
    target_pair="$(brew --prefix lastdb)/bin"
fi
old="$(download_pair "$start_version")"
if [[ "$scenario" == upgrade && "$version" != 0.23.66 && "$target_version" == "$version" ]]; then
    gh api "repos/$repo/releases/tags/v0.23.62" | jq -e '[.]' > "$out/releases.json"
    retired="$(download_pair 0.23.62)"
fi
unset GH_TOKEN
[[ -x "$old" && -x "$(dirname "$old")/lastdbd" ]]
"$old" service install --json
export PATH="$HOME/.local/bin:$PATH"
wait_for_release "$start_version"
# 0.23.62 predates the current app registry signature scheme.
# Only its original service, records and file are part of the layout refusal.
revision=
if [[ "$scenario" != interim ]]; then
    "$old" app install lastsecrets --accept-install --json > "$out/app.json"
    revision="$(lastdb app status lastsecrets --check --json | jq -er '.[0] | select(.state == "current") | .installed_release')"
fi
write_first_record
python3 scripts/interrupted-mac.py seed
verify_home() {
    wait_for_release "$1"
    read_first_record
    python3 scripts/interrupted-mac.py verify
    [[ "$scenario" == interim ]] && return 0
    lastdb app status lastsecrets --check --json | jq -e --arg r "$revision" '.[0] | .state == "current" and .installed_release == $r'
}
if [[ "$scenario" == interim ]]; then
    # The current daemon must refuse the old layout before opening the store.
    if "$target_pair/lastdbd" --data-dir "$HOME/.lastdb" > "$out/refusal" 2>&1; then exit 1; fi
    grep -F 'unsupported home layout' "$out/refusal"
    if [[ "$version" != 0.23.66 ]]; then
        code=0
        "$target_pair/lastdb" upgrade --pair "$target_pair" --json > "$out/preflight" || code=$?
        [[ $code == 2 ]]
        jq -e '.result == "refused" and (.message | test("incompatible 0.23.62|different home format"))' "$out/preflight"
    fi
    verify_home "$start_version"
    echo "$version refused the interim layout. The old service, records and file remained readable." >> "$GITHUB_STEP_SUMMARY"
    exit 0
fi
if [[ "$scenario" == interrupted ]]; then
    lastdb upgrade --pair "$target_pair" --json &
    updater=$!
    wait_for_release "$target_version"
    kill -9 "$updater"
    code=0
    wait "$updater" || code=$?
    [[ $code == 137 ]]
else
    lastdb upgrade --pair "$target_pair" --json
fi
verify_home "$target_version"
if [[ -n "${retired:-}" ]]; then
    code=0
    lastdb upgrade --pair "$(dirname "$retired")" --json > "$out/preflight" || code=$?
    [[ $code == 2 ]]
    jq -e '.result == "refused" and (.message | test("incompatible 0.23.62|different home format"))' "$out/preflight"
    verify_home "$target_version"
fi
if [[ "$previous_format" != "$current_format" ]]; then
    outcome=0
    lastdb upgrade --pair "$(brew --prefix lastdb)/bin" --json > "$out/refusal.json" || outcome=$?
    [[ $outcome -eq 2 ]]
    jq -e '.result == "refused" and (.message | contains("different home format"))' "$out/refusal.json"
    verify_home "$target_version"
    echo "Stable $target_version safely refused $version across formats $previous_format → $current_format. The original data and app remained readable." >> "$GITHUB_STEP_SUMMARY"
fi
lastdb upgrade --rollback --json
verify_home "$start_version"
echo "Stable $start_version → $target_version → $start_version retained both records and LastSecrets at $revision." >> "$GITHUB_STEP_SUMMARY"

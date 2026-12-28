#!/usr/bin/env bash
# Rehearse only on a disposable macOS runner. Both binaries are published builds.
set -euo pipefail
scenario="${SCENARIO:-upgrade}"
# Expected stages are recorded before any of them runs (contract in stage-outcome.sh).
source scripts/stage-outcome.sh
if [[ "$scenario" == interim ]]; then
    stage_spec='[
  {"id":"clean-runner","criteria":["fresh Apple Silicon Actions host","no LastDB home or LaunchAgents"]},
  {"id":"install","criteria":["tap formula installs","installed version identified"]},
  {"id":"select-releases","criteria":["start release chosen from published releases","release archives match their published digests"]},
  {"id":"previous-home","criteria":["older release service installed","first record and interrupted-Mac seed written"]},
  {"id":"layout-refusal","criteria":["current daemon refuses the interim layout before opening the store","upgrade preflight refuses it","old service, records and file stay readable"]}
]'
else
    stage_spec='[
  {"id":"clean-runner","criteria":["fresh Apple Silicon Actions host","no LastDB home or LaunchAgents"]},
  {"id":"install","criteria":["tap formula installs","installed version identified"]},
  {"id":"select-releases","criteria":["previous stable and same-format start release chosen from published releases","release archives match their published digests"]},
  {"id":"previous-home","criteria":["start release service installed","the signed tap consumer app installed and current","first record and interrupted-Mac seed written"]},
  {"id":"upgrade","criteria":["lastdb upgrade moves the home to the target release","records, seed and the signed tap consumer stay readable at the same revision"]},
  {"id":"retired-refusal","criteria":["upgrade to the retired 0.23.62 pair is refused","home stays readable"]},
  {"id":"format-refusal","criteria":["upgrade across a home-format break is refused","home stays readable"]},
  {"id":"rollback","criteria":["lastdb upgrade --rollback returns to the start release","records, seed and the signed tap consumer stay readable"]}
]'
fi
stage_init "stable-upgrade-$scenario" "${STAGE_OUTCOME_FILE:-${RUNNER_TEMP:-/tmp}/stage-outcome/stable-upgrade-$scenario.json}" "$stage_spec"
for key in VERSION SOURCE FORMULA FORMULA_COMMIT; do
    [[ -z "${!key:-}" ]] || stage_target "$(tr '[:upper:]' '[:lower:]' <<< "$key")" "${!key}"
done
stage_begin clean-runner
[[ ${GITHUB_ACTIONS:-} == true && $(uname -m) == arm64 && ! -e "$HOME/.lastdb" ]]
for label in com.edgevector.lastdbd com.edgevector.lastdb-app-registry; do
    [[ ! -e "$HOME/Library/LaunchAgents/$label.plist" ]]
    if launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1; then exit 1; fi
done
exec </dev/null
stage_pass clean-runner
source scripts/quickstart-record.sh
out="$(mktemp -d "$RUNNER_TEMP/stable-upgrade.XXXXXX")"
stage_begin install
brew install edgevector/lastdb/lastdb
version="$(brew list --versions lastdb | awk '{print $2}')"
stage_target installed_build "$version"
[[ -z "${VERSION:-}" || "$version" == "$VERSION" ]]
stage_pass install
stage_begin select-releases
repo=EdgeVector/homebrew-lastdb
asset=lastdb-aarch64-apple-darwin.tar.gz
gh api "repos/$repo/releases?per_page=100" > "$out/releases.json"
# Choose the largest stable version strictly below the installed formula.
previous="$(jq -er --arg v "$version" '
    def semver: split(".") | map(tonumber);
    [.[] | select(.draft == false and .prerelease == false) | .tag_name |
     select(test("^v[0-9]+\\.[0-9]+\\.[0-9]+$")) | ltrimstr("v") |
     select(semver < ($v | semver))] | max_by(semver) // empty' "$out/releases.json")"
# Exercise the last v2 catalog and v3 refusal even after a same-format release.
if [[ "$scenario" == legacy ]]; then
    previous=0.23.104
    gh api "repos/$repo/releases/tags/v$previous" > "$out/legacy-target.json"
    gh api "repos/$repo/releases/tags/v0.23.103" > "$out/legacy-start.json"
    jq -s 'map(select(.draft == false and .prerelease == false)) | select(length == 2)' \
        "$out"/legacy-{target,start}.json > "$out/legacy.json"
    jq -s '.[0]+.[1] | unique_by(.tag_name)' "$out/releases.json" "$out/legacy.json" > "$out/pairs.json"
    mv "$out/pairs.json" "$out/releases.json"
fi
# Release notes advertise each build's writer format. A writer bump is only a
# break when the candidate's published min_reader is above the previous writer's
# format (or the candidate cannot open the previous min_reader). That matches
# `needs_cross_format_refuse` in LastDB: compatible bumps (for example 40 → 44
# with min_reader 40) must upgrade and roll back in place.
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
# `(format, min_reader)` from `lastdbd --accepted-home-format`. Older builds that
# print only `format=<n>` treat min_reader as that format.
accepted_bounds() {
    local accepted format min_reader
    accepted="$("$1/lastdbd" --accepted-home-format)"
    format="$(printf '%s\n' "$accepted" | sed -n 's/^format=\([1-9][0-9]*\)$/\1/p' | head -n1)"
    min_reader="$(printf '%s\n' "$accepted" | sed -n 's/^min_reader=\([1-9][0-9]*\)$/\1/p' | head -n1)"
    [[ -n "$format" ]]
    [[ -n "$min_reader" ]] || min_reader="$format"
    printf '%s %s\n' "$format" "$min_reader"
}
# True when the candidate must not open a home the previous build wrote.
format_break_between() {
    local prev_format="$1" prev_min="$2" cand_format="$3" cand_min="$4"
    (( cand_format < prev_min || cand_min > prev_format ))
}
start_version="$previous"
target_version="$version"
formula_pair="$(brew --prefix lastdb)/bin"
target_pair="$formula_pair"
previous_cli=
previous_format="$(format "$previous")"
current_format="$(format "$version")"
read -r formula_format current_min_reader < <(accepted_bounds "$formula_pair")
[[ "$formula_format" == "$current_format" ]]
format_break=0
if [[ "$previous_format" != "$current_format" ]]; then
    previous_cli="$(download_pair "$previous")"
    previous_pair="$(dirname "$previous_cli")"
    read -r previous_bin_format previous_min_reader < <(accepted_bounds "$previous_pair")
    [[ "$previous_bin_format" == "$previous_format" ]]
    if format_break_between "$previous_format" "$previous_min_reader" "$formula_format" "$current_min_reader"; then
        format_break=1
        # Keep a same-format update and rollback on both sides of the break.
        start_version="$(jq -er --arg v "$previous" --arg f "$previous_format" '
            def semver: split(".") | map(tonumber);
            [.[] | select(.draft == false and .prerelease == false) |
             select(.body | contains("Home format " + $f + ", API")) | .tag_name |
             select(test("^v[0-9]+\\.[0-9]+\\.[0-9]+$")) | ltrimstr("v") |
             select(semver < ($v|semver))] | max_by(semver) // empty' "$out/releases.json")"
        target_version="$previous"
        target_pair="$previous_pair"
    else
        stage_target home_format_compat \
            "min_reader $current_min_reader opens previous writer $previous_format"
    fi
fi
if [[ "$scenario" == interim ]]; then
    start_version=0.23.62
    gh api "repos/$repo/releases/tags/v$start_version" | jq -e '[.]' > "$out/releases.json"
    target_version="$version"
    target_pair="$formula_pair"
fi
if [[ -n "$previous_cli" && "$start_version" == "$previous" ]]; then
    old="$previous_cli"
else
    old="$(download_pair "$start_version")"
fi
if [[ "$scenario" == upgrade && "$version" != 0.23.66 && "$target_version" == "$version" ]]; then
    gh api "repos/$repo/releases/tags/v0.23.62" | jq -e '[.]' > "$out/releases.json"
    retired="$(download_pair 0.23.62)"
fi
unset GH_TOKEN
# Confirm the advertised format against the actual daemon.
check_format() {
    local got min_reader
    read -r got min_reader < <(accepted_bounds "$1")
    [[ "$got" == "$2" ]]
}
check_format "$formula_pair" "$current_format"
if [[ "$scenario" != interim ]]; then
    check_format "$(dirname "$old")" "$previous_format"
    if [[ "$target_version" == "$version" ]]; then
        check_format "$target_pair" "$current_format"
    else
        check_format "$target_pair" "$previous_format"
    fi
fi
[[ -x "$old" && -x "$(dirname "$old")/lastdbd" ]]
stage_target from_version "$start_version"
stage_target to_version "$target_version"
stage_target current_min_reader "$current_min_reader"
stage_pass select-releases
stage_begin previous-home
"$old" service install --json
export PATH="$HOME/.local/bin:$PATH"
wait_for_release "$start_version"
# 0.23.62 predates the current app registry signature scheme.
# Only its original service, records and file are part of the layout refusal.
revision=
if [[ "$scenario" != interim ]]; then
    revision="$(install_tap_consumer "$old")"
fi
write_first_record
python3 scripts/interrupted-mac.py seed
stage_pass previous-home
verify_home() {
    wait_for_release "$1"
    read_first_record
    python3 scripts/interrupted-mac.py verify
    [[ "$scenario" == interim ]] && return 0
    [[ "$(release_app_revision tap-notes)" == "$revision" ]]
}
# Require the invoking updater's specific refusal code and a matching home
# format diagnosis. Exit 2 from a current CLI would be a parser error.
refuse_pair() {
    local cli="$1" build="$2" pair="$3" output="$4" expected reason before code=0 exact=
    case "$build" in
        0.23.*)
            expected=2
            reason='incompatible 0\.23\.62 home layout|different home format' ;;
        0.24.*)
            expected=6
            reason='of an older home format|this home needs home format [0-9]+ or newer|this build stores home format [0-9]+ or newer'
            if [[ -n "${retired:-}" && "$pair/lastdb" == "$retired" ]]; then
                # The retired 0.23.62 pair prints the full disk-run marker. The
                # current updater cannot parse it as a reader/writer declaration.
                "$pair/lastdbd" --accepted-home-format > "$out/retired-marker"
                printf 'format=16\nhome=disk-run\ncas=disk-cas\n' | cmp - "$out/retired-marker"
                exact='this build cannot say which home format it opens (`--accepted-home-format` printed no `format=<n>`); it is refused'
                # A home on Direct Sync is refused earlier, before its format is compared.
                if [[ -e "$HOME/.lastdb/direct-r2-home.json" ]]; then
                    exact='this home requires a release that supports Direct Sync'
                fi
            fi ;;
        *) echo "Unreviewed updater: $build" >&2; return 1 ;;
    esac
    before="$(readlink "$HOME/.lastdb/current")"
    "$cli" upgrade --pair "$pair" --json > "$output" || code=$?
    [[ $code == "$expected" ]]
    jq -e --argjson code "$expected" --arg reason "$reason" --arg exact "$exact" '
        .exit_code == $code and .result == "refused" and
        (if $exact == "" then (.message | test($reason)) else .message == $exact end)' "$output"
    echo "Verified the format refusal from $build (exit $expected)."
    [[ "$(readlink "$HOME/.lastdb/current")" == "$before" ]]
}
if [[ "$scenario" == interim ]]; then
    stage_begin layout-refusal
    # The current daemon must refuse the old layout before opening the store.
    if "$target_pair/lastdbd" --data-dir "$HOME/.lastdb" > "$out/refusal" 2>&1; then exit 1; fi
    grep -F 'unsupported home layout' "$out/refusal"
    if [[ "$version" != 0.23.66 ]]; then
        refuse_pair "$target_pair/lastdb" "$version" "$target_pair" "$out/preflight"
    fi
    verify_home "$start_version"
    stage_pass layout-refusal
    echo "$version refused the interim layout. The old service, records and file remained readable." >> "$GITHUB_STEP_SUMMARY"
    exit 0
fi
stage_begin upgrade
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
stage_pass upgrade "$start_version -> $target_version"
if [[ -n "${retired:-}" ]]; then
    stage_begin retired-refusal
    refuse_pair lastdb "$target_version" "$(dirname "$retired")" "$out/preflight"
    verify_home "$target_version"
    stage_pass retired-refusal
else
    stage_skip retired-refusal "not applicable to this release pair"
fi
if (( format_break )); then
    stage_begin format-refusal
    refuse_pair lastdb "$target_version" "$formula_pair" "$out/refusal.json"
    verify_home "$target_version"
    if [[ "$target_version" == 0.23.* && "$version" == 0.24.* ]]; then
        # Also exercise the new updater against the still-running stable home.
        refuse_pair "$formula_pair/lastdb" "$version" "$formula_pair" "$out/current-refusal.json"
        verify_home "$target_version"
    fi
    stage_pass format-refusal "$previous_format -> $current_format (min_reader $current_min_reader)"
    echo "Stable $target_version safely refused $version across formats $previous_format → $current_format (min_reader $current_min_reader). The original data and app remained readable." >> "$GITHUB_STEP_SUMMARY"
else
    stage_skip format-refusal \
        "no home-format break (previous writer $previous_format, candidate min_reader ${current_min_reader:-n/a})"
fi
stage_begin rollback
lastdb upgrade --rollback --json
verify_home "$start_version"
stage_pass rollback "$target_version -> $start_version"
echo "Stable $start_version → $target_version → $start_version retained both records and the signed tap consumer at $revision." >> "$GITHUB_STEP_SUMMARY"

# Shared by the two clean-runner operations. Execute only commands exported by
# the reviewed local guide source. The deployed site is compared as text only.
guide_command() {
    node --input-type=module -e '
      import * as guide from "./src/content/apiExamples.js";
      const value = guide[process.argv[1]];
      if (typeof value !== "string") process.exit(1);
      console.log(value);
    ' "$1"
}

# The running service can be older than the formula while exercising refusal
# and rollback. Never retry a failed current operation on an older route.
guide_prefix() {
    local version
    version="$(lastdb status --json | jq -er 'select(.running) | .daemon_build')" || return 1
    case "$version" in
        0.23.*) echo LEGACY_ ;;
        0.24.*) echo '' ;;
        *) echo "Unreviewed LastDB build: $version" >&2; return 1 ;;
    esac
}

write_first_record() {
    local prefix schema write read socket route
    prefix="$(guide_prefix)"
    schema="$(guide_command "${prefix}SCHEMA_DECLARE")"
    write="$(guide_command "${prefix}WRITE_CREATE")"
    read="$(guide_command "${prefix}READ_ONE")"
    if [[ -n "$prefix" ]]; then route=/v1/; else route="$(guide_command CURRENT_APP_PREFIX)"; fi
    bash -e -c "$schema" > "$out/schema.json"
    bash -e -c "$write" | jq -e '.written == 1'
    bash -e -c "$read" | jq -e '
        .results[0].records | length == 1 and
        .[0].record == {"id":"n1","title":"First note","body":"Hello"}'
    # A second, per-run value detects stale data even if the sample is familiar.
    marker="$(uuidgen)"
    key="alpha-$marker"
    socket="$(lastdb status --json | jq -er 'select(.running) | .socket')"
    [[ -S "$socket" ]]
    jq -n --arg id "$key" --arg value "$marker" '{mutations:[{
      schema:"notes/Note",op:"create",key:{hash:$id},
      record:{id:$id,title:"Alpha sample",body:$value}}]}' |
        curl --silent --show-error --fail-with-body --unix-socket "$socket" \
          -H 'Content-Type: application/json' --data-binary @- "http://localhost${route}write" |
        jq -e '.written == 1'
}

read_first_record() {
    local prefix read extract
    prefix="$(guide_prefix)"
    read="$(guide_command "${prefix}CLI_READ_ONE")"
    if [[ -n "$prefix" ]]; then
        extract='.results | select(length == 1) | .[0].fields'
    else
        extract='.results | select(length == 1) | .[0].records | select(length == 1) | .[0].record'
    fi
    bash -eo pipefail -c "$read" |
        jq -e "$extract"' | . == {"id":"n1","title":"First note","body":"Hello"}'
    if [[ -n "$prefix" ]]; then
        lastdb get notes/Note --key-hash "$key" --json
    else
        jq -cn --arg id "$key" '{reads:[{kind:"key",schema:"notes/Note",key:{hash:$id}}]}' |
            lastdb read
    fi | jq -e --arg id "$key" --arg value "$marker" \
        "$extract"' | . == {id:$id,title:"Alpha sample",body:$value}'
}

# Require the signed stable receipt, a successful probe and the very revision
# reported by the installer. The 0.24 CLI wraps the rows and splits the key ID
# from the trust label. A missing stable listing must fail qualification.
release_app_revision() {
    local app="$1" prefix
    prefix="$(guide_prefix)" || return 1
    lastdb app status "$app" --check --json |
        jq -er --arg app "$app" --arg prefix "$prefix" '
            (if $prefix == "" then .items else . end)
            | select(type == "array" and length == 1) | .[0]
            | select(.app == $app and .state == "current" and .probe == null)
            | select(.receipt.app_id == $app and .receipt.channel == "stable")
            | select(if $prefix == "" then
                .receipt.trust == "pinned" and (.receipt.trust_key | length > 0)
                and .receipt.app_api_version == 6
              else (.receipt.trust | startswith("pinned:")) end)
            | select(.receipt.sha == .installed_release)
            | .installed_release | select(test("^[0-9a-f]{40}$"))'
}

# Named setup authorizes the signed dependency closure on current releases.
# Use the published command as-is. Never substitute next or replay approval
# tokens from a refused installation.
verify_release_app() {
    local app="$1" output="$2" command="${3:-}" revision checked
    if [[ -n "$command" ]]; then
        bash -e -c "$command" </dev/null > "$output"
    else
        lastdb setup --app "$app" --non-interactive --json </dev/null > "$output"
    fi || {
        echo "Signed stable setup for $app failed. A compatible stable listing and its dependencies are required." >&2
        jq -r '.error | select(. != null) | [.stage, .code] | join(" ")' "$output" >&2
        return 1
    }
    revision="$(jq -er --arg app "$app" '
        select(.ready and .app.id == $app and .app.state == "ready" and .app.channel == "stable")
        | .app.revision' "$output")" || return 1
    checked="$(release_app_revision "$app")" || {
        echo "Signed stable $app receipt or app check failed." >&2
        return 1
    }
    [[ "$checked" == "$revision" ]] || return 1
    printf '%s\n' "$revision"
}

wait_for_release() {
    local expected="$1" attempt
    for attempt in {1..60}; do
        if lastdb status --json 2>/dev/null | jq -e --arg v "$expected" '.running and .daemon_build == $v' >/dev/null; then
            return 0
        fi
        sleep 1
    done
    echo "LastDB $expected did not become ready" >&2
    return 1
}

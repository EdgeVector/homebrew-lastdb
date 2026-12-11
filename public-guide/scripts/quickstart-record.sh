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

write_first_record() {
    local schema write read socket
    schema="$(guide_command SCHEMA_DECLARE)"
    write="$(guide_command WRITE_CREATE)"
    read="$(guide_command READ_ONE)"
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
          -H 'Content-Type: application/json' --data-binary @- http://localhost/v1/write |
        jq -e '.written == 1'
}

read_first_record() {
    local read
    read="$(guide_command CLI_READ_ONE)"
    bash -e -c "$read" | jq -e '
        .results | length == 1 and
        (.[0].records | length == 1) and
        .[0].records[0].record == {"id":"n1","title":"First note","body":"Hello"}'
    jq -n --arg id "$key" '{reads:[{schema:"notes/Note",key:{hash:$id}}]}' |
        lastdb read | jq -e --arg id "$key" --arg value "$marker" '
        .results | length == 1 and
        (.[0].records | length == 1) and
        .[0].records[0].record == {id:$id,title:"Alpha sample",body:$value}'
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

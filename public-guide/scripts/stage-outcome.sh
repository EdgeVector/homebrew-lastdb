# Versioned per-stage outcome record for a qualification operation.
#
# Contract lastdb.operation.stages/v1. The record is bounded metadata only:
# stage ids, statuses, times, the criteria each stage evaluated and the exact
# target identity. It never contains credentials, command output or raw logs.
#
# Every expected stage is written as not_started before the operation begins.
# A stage that is running when the operation stops is failed (non-zero exit) or
# cancelled (INT/TERM). Stages after a failure are blocked; stages after a
# cancellation stay not_started. A record whose outcome is still "running" was
# never finalized, and a reader must treat it as unknown.
#
# Usage (from a script that runs under `set -euo pipefail`):
#   source scripts/stage-outcome.sh
#   stage_init <operation> <file> <stage-spec.json>   # [{id, criteria:[...]}, ...]
#   stage_target <key> <string-value>                 # bind target identity
#   stage_begin <id>; ...; stage_pass <id>
#   stage_skip <id> <reason>                          # not_started with a reason
#   (finalization runs from the EXIT trap that stage_init installs)
#
# When the runner cancels a job it can stop the operation before its trap
# finalizes the record. A later `if: cancelled()` step then calls
#   stage_finalize_cancelled <file>
# which marks the running stage cancelled and the outcome cancelled.

STAGE_CONTRACT="lastdb.operation.stages/v1"
STAGE_FILE=""
STAGE_CURRENT=""
STAGE_FINAL=""

_stage_now() { date -u +%Y-%m-%dT%H:%M:%SZ; }

_stage_update() {
    # Apply one jq program to the record atomically.
    local tmp
    tmp="$(mktemp "${STAGE_FILE}.XXXXXX")"
    jq "$@" "$STAGE_FILE" > "$tmp"
    mv "$tmp" "$STAGE_FILE"
}

stage_init() {
    local operation="$1" spec="$3"
    STAGE_FILE="$2"
    mkdir -p "$(dirname "$STAGE_FILE")"
    jq -n --arg contract "$STAGE_CONTRACT" --arg operation "$operation" --arg at "$(_stage_now)" \
        --arg repository "${GITHUB_REPOSITORY:-}" --arg workflow_ref "${GITHUB_WORKFLOW_REF:-}" \
        --arg workflow_sha "${GITHUB_WORKFLOW_SHA:-}" --arg sha "${GITHUB_SHA:-}" \
        --arg run_id "${GITHUB_RUN_ID:-}" --arg run_attempt "${GITHUB_RUN_ATTEMPT:-}" --arg job "${GITHUB_JOB:-}" \
        --argjson spec "$spec" '{
          contract: $contract,
          producer: {repository: $repository, workflow_ref: $workflow_ref, workflow_sha: $workflow_sha,
                     sha: $sha, run_id: $run_id, run_attempt: $run_attempt, job: $job, operation: $operation},
          target: {},
          started_at: $at, completed_at: null, outcome: "running", exit_code: null,
          stages: [$spec[] | {id, criteria, status: "not_started", started_at: null, completed_at: null, detail: null}],
          cleanup: {status: "not_applicable", detail: "ephemeral hosted runner; no shared resources are created"}
        }' > "$STAGE_FILE"
    trap '_stage_finish cancelled 130' INT
    trap '_stage_finish cancelled 143' TERM
    trap '_stage_finish "" $?' EXIT
}

stage_target() {
    _stage_update --arg k "$1" --arg v "$2" '.target[$k] = $v'
}

stage_begin() {
    STAGE_CURRENT="$1"
    _stage_update --arg id "$1" --arg at "$(_stage_now)" \
        '(.stages[] | select(.id == $id)) |= (.status = "running" | .started_at = $at)'
}

stage_pass() {
    _stage_update --arg id "$1" --arg at "$(_stage_now)" --arg detail "${2:-}" \
        '(.stages[] | select(.id == $id)) |= (.status = "passed" | .completed_at = $at |
           .detail = (if $detail == "" then null else $detail end))'
    STAGE_CURRENT=""
}

stage_skip() {
    _stage_update --arg id "$1" --arg detail "$2" \
        '(.stages[] | select(.id == $id)) |= (.detail = $detail)'
}

_stage_finish() {
    local requested="$1" code="$2" outcome at
    [[ -n "$STAGE_FINAL" || -z "$STAGE_FILE" ]] && return 0
    STAGE_FINAL=1
    # Finalization must never change the operation's own result.
    set +e
    trap - INT TERM EXIT
    at="$(_stage_now)"
    if [[ "$requested" == cancelled || "$requested" == cancelled-by-runner ]]; then
        outcome=cancelled
    elif [[ "$code" == 0 ]]; then
        outcome=passed
    else
        outcome=failed
    fi
    _stage_update --arg outcome "$outcome" --arg current "$STAGE_CURRENT" --arg at "$at" --argjson code "$code" '
        .completed_at = $at | .exit_code = $code |
        (if $outcome == "passed" and ([.stages[] | select(.status == "running")] | length) > 0
         then "failed" else $outcome end) as $final |
        .outcome = $final |
        .stages |= (reduce .[] as $s ({seen: false, out: []};
            if $s.id == $current then
              .seen = true |
              .out += [$s | .status = (if $final == "cancelled" then "cancelled" else "failed" end) |
                             .completed_at = $at | .detail = ("stopped with exit code " + ($code | tostring))]
            elif $s.status == "not_started" and .seen and $final == "failed" then
              .out += [$s | .status = "blocked" | .detail = ("blocked by the failed stage " + $current)]
            else .out += [$s] end) | .out)' ||
        echo "::warning::The stage outcome record could not be finalized; readers treat it as unknown."
    if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
        jq -r '"Stage outcome (\(.contract)): \(.outcome). " +
               ([.stages[] | "\(.id)=\(.status)"] | join(", "))' "$STAGE_FILE" >> "$GITHUB_STEP_SUMMARY" || true
    fi
    if [[ "$requested" == cancelled ]]; then
        exit "$code"
    fi
    return 0
}

stage_finalize_cancelled() {
    STAGE_FILE="$1"
    [[ -f "$STAGE_FILE" ]] || return 0
    [[ "$(jq -r .outcome "$STAGE_FILE")" == running ]] || return 0
    STAGE_CURRENT="$(jq -r '[.stages[] | select(.status == "running") | .id][0] // ""' "$STAGE_FILE")"
    _stage_finish cancelled-by-runner 130
}

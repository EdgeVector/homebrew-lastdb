#!/usr/bin/env bash
# Hand off only the named public marker or encrypted invitation for this attempt.
set -euo pipefail
mode="$1"
file="$2"
root="$ALPHA_PAIR_ROOT"
artifact="dev-pair-$GITHUB_RUN_ATTEMPT-$file"
for attempt in {1..120}; do
    if [[ "$mode" == receive ]]; then
        if gh run download "$GITHUB_RUN_ID" -R "$GITHUB_REPOSITORY" -n "$artifact" -D "$root/inbox" 2>/dev/null; then
            mv "$root/inbox/$file" "$root/$file"
            exit 0
        fi
    elif [[ -f "$root/$file" ]]; then
        exit 0
    fi
    if [[ -f "$root/worker.exit" ]]; then
        cat "$root/worker.log"
        echo "The participant exited before $file" >&2
        exit 1
    fi
    sleep 4
done
echo "Timed out waiting for $mode $file" >&2
exit 1

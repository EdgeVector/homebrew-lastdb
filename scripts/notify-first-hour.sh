#!/usr/bin/env bash
# Keep one tap issue across failures and recoveries. No PR runs or release credentials.
set -euo pipefail
[[ "$GITHUB_REPOSITORY" == EdgeVector/homebrew-lastdb && "$GITHUB_REF" == refs/heads/main ]]
case "$GITHUB_EVENT_NAME" in
  schedule|workflow_dispatch|workflow_run) ;;
  *) exit 0 ;;
esac

marker='<!-- lastdb-scheduled-failure:stable-first-hour.yml -->'
run="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"
label=scheduled-failure
assignee=shiba4life
query="$(cat <<'GRAPHQL'
  query($owner:String!, $repo:String!, $label:String!) {
    repository(owner:$owner, name:$repo) {
      hasIssuesEnabled
      labels(first:100, query:$label) { nodes { name } }
      issues(first:100, labels:[$label], orderBy:{field:UPDATED_AT,direction:DESC}) {
        nodes { author { login } number state body }
      }
    }
  }
GRAPHQL
)"
state="$(gh api graphql -F owner="$GITHUB_REPOSITORY_OWNER" -F repo="${GITHUB_REPOSITORY#*/}" -F label="$label" -f query="$query" --jq '.data.repository')"
if [[ "$(jq -r .hasIssuesEnabled <<< "$state")" != true ]]; then
  echo "::warning::Issue tracking is unavailable. See the first-hour result in $run."
  exit 0
fi
issue="$(jq -r --arg marker "$marker" '
  [.issues.nodes[] | select((.author.login == "github-actions" or .author.login == "github-actions[bot]") and
    (.body | startswith($marker)))] | first // empty' <<< "$state")"

if [[ "$RESULT" == failure ]]; then
  if [[ -z "$issue" ]]; then
    if ! jq -e --arg label "$label" 'any(.labels.nodes[]; .name == $label)' <<< "$state" > /dev/null; then
      gh label create "$label" --color b60205 --description "Open while a scheduled workflow is failing"
    fi
    gh issue create --title 'Scheduled failure: Stable first hour' --label "$label" --assignee "$assignee" \
      --body "$marker

Stable first hour failed on $GITHUB_SHA. [Read the run]($run). This issue closes after recovery."
  else
    number="$(jq -er .number <<< "$issue")"
    gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/$number" -f state=open -f "assignees[]=$assignee" --silent
    gh issue comment "$number" --body "Failed again on $GITHUB_SHA. [Read the run]($run)."
  fi
elif [[ "$RESULT" == success && -n "$issue" && "$(jq -r .state <<< "$issue")" == OPEN ]]; then
  gh issue close "$(jq -er .number <<< "$issue")" --comment "Recovered on $GITHUB_SHA. [Read the run]($run)."
fi

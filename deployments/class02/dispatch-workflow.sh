#!/bin/bash -l
# Starts a GitHub Actions workflow on the main branch of an Open-Sn repository.
#
# Usage: dispatch-workflow.sh REPOSITORY WORKFLOW [INPUT=VALUE ...]
#
# cron runs this script from ci-schedule.crontab, so the nightly and weekly CI runs start on time.
# GitHub's own scheduler started them hours late. gh must be logged in as a user who can run the
# repository's workflows. The script runs in a login shell so that the module command is defined.
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "usage: $0 REPOSITORY WORKFLOW [INPUT=VALUE ...]" >&2
  exit 2
fi

repo=$1
workflow=$2
shift 2
inputs=()
for input in "$@"; do
  inputs+=(--raw-field "$input")
done

module load gh/2.96.0
echo "$(date '+%F %T %Z') Open-Sn/$repo $workflow $*"
gh workflow run "$workflow" --repo "Open-Sn/$repo" --ref main "${inputs[@]}"

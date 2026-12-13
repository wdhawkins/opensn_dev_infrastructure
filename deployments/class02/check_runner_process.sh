#!/bin/bash -l
# Starts the GitHub Actions runner in ~/actions-runner unless it is already running. cron runs this
# script every 15 minutes (see ci-schedule.crontab). Install it as
# ~/actions-runner/check_runner_process.sh.
#
# The script runs in a login shell because the runner passes its environment to every job. Job
# steps run in `bash --noprofile --norc` and get the module command and MODULEPATH only from that
# environment. A runner started from cron's bare environment accepts jobs, and every job then fails
# at `module load` with exit code 127.
set -u

runner_dir=$HOME/actions-runner
cd "$runner_dir" || exit 1

# run.sh runs run-helper.sh, which runs Runner.Listener and starts it again after an update or a
# retryable error. Runner.Listener alone is missing for a while during an update, and a second
# runner started then fails with a session conflict, so look for either process.
if pgrep -u "$(id -u)" -f "$runner_dir/(run-helper\.sh|bin/Runner\.Listener)" > /dev/null; then
  exit 0
fi

# The log is appended to, so the messages of a runner that stopped are kept. setsid detaches the
# runner from cron's session.
echo "$(date '+%F %T %Z') check_runner_process.sh: starting the runner" >> output.log
setsid ./run.sh >> output.log 2>&1 < /dev/null &

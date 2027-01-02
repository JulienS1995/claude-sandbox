#!/bin/bash
# Runs the bot nonstop for about 5 hours and saves after every check, so no coin waits for a new machine to start.
. "$(dirname "$0")/guard.sh"
main() {
  local cmd="$1" t0=$SECONDS rc next
  export STARTED HANDLED=" " ENDS=$(( $(date +%s) + ${MAX_SECONDS:-18000} + 1200 ))      # the machine stops 10 minutes after this
  STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  git config user.name paper-bot; git config user.email paper-bot@users.noreply.github.com
  while :; do
    guard run/dashboard.json python bot.py "$cmd"; rc=$?
    save || save || save || echo "not saved, trying again after the next check"
    [ $((SECONDS - t0)) -lt "${MAX_SECONDS:-18000}" ] || break
    [ "$rc" = 0 ] || sleep "${PAUSE:-10}"      # something went wrong: do not hammer the price sites
    cmd=once                     # a stop or resume asked for meanwhile is done here, not when this run ends
    next=$(net gh api "repos/$GITHUB_REPOSITORY/actions/runs?event=workflow_dispatch&branch=main&created=%3E%3D$STARTED&per_page=50" \
      --jq '[.workflow_runs[]|select(.display_title=="kill" or .display_title=="resume")][0]|select(.)|"\(.id) \(.display_title)"' 2>/dev/null)
    if [ -n "$next" ] && [[ "$HANDLED" != *" ${next%% *} "* ]]; then HANDLED="$HANDLED${next%% *} "; cmd="${next##* }"; fi
  done
  net gh workflow run paper-bot.yml --ref main -f command=once || echo "the next machine has to wait for GitHub's clock"      # GitHub's clock can be more than an hour late, so this machine calls the next one itself
  exit $rc
}
save() {
  git add run
  git diff --cached --quiet || git commit -qm "check"
  net git pull -q --rebase origin main || { git rebase --abort; return 1; }
  net git push -q origin HEAD:main
}
main "$@"

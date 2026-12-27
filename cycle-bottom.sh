#!/bin/bash
# Runs the second bot (bottom detector) nonstop for about 5 hours. Same code as the first bot, but its own money and files.
# Its results go to the branch bottom-data, so it never gets in the way of the first bot.
main() {
  local cmd="$1" t0=$SECONDS rc next
  export STARTED HANDLED=" " ENDS=$(( $(date +%s) + ${MAX_SECONDS:-18000} + 1200 )) BOT_NAME=bottom BOT_CONFIG=config-bottom.json BOT_DIR="$PWD/run-bottom"
  STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  git config user.name bottom-bot; git config user.email paper-bot@users.noreply.github.com
  git fetch -q --depth=1 origin bottom-data && git worktree add -q -B bottom-data run-bottom FETCH_HEAD || exit 1      # without its files it does not start, so it can never begin again with $100 by accident
  while :; do
    python bot.py "$cmd"; rc=$?
    save || save || save || echo "not saved, trying again after the next check"
    [ $((SECONDS - t0)) -lt "${MAX_SECONDS:-18000}" ] || break
    [ "$rc" = 0 ] || sleep "${PAUSE:-10}"      # something went wrong: do not hammer the price sites
    git fetch -q origin main && git merge -q --ff-only FETCH_HEAD || echo "still on the old code"
    cmd=once
    next=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs?event=workflow_dispatch&branch=main&created=%3E%3D$STARTED&per_page=50" \
      --jq '[.workflow_runs[]|select(.display_title=="bottom kill" or .display_title=="bottom resume")][0]|select(.)|"\(.id) \(.display_title)"' 2>/dev/null)
    if [ -n "$next" ] && [[ "$HANDLED" != *" ${next%% *} "* ]]; then HANDLED="$HANDLED${next%% *} "; cmd="${next##* }"; fi
  done
  gh workflow run bottom-bot.yml --ref main -f command=once || echo "the next machine has to wait for GitHub's clock"      # GitHub's clock can be more than an hour late, so this machine calls the next one itself
  exit $rc
}
save() {
  git -C run-bottom add -A
  git -C run-bottom diff --cached --quiet || git -C run-bottom commit -qm "check"
  git -C run-bottom push -q origin HEAD:bottom-data
}
main "$@"

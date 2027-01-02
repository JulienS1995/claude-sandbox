#!/bin/bash
# Runs the bot for Solana with leverage nonstop for about 5 hours. Its results go to the branch sol-data, so it never gets in the way of the first bot.
. "$(dirname "$0")/guard.sh"
main() {
  local cmd="$1" t0=$SECONDS rc next
  export HANDLED=" " BOT_DIR="$PWD/run-sol"; STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  git config user.name sol-bot; git config user.email paper-bot@users.noreply.github.com
  net git fetch -q --depth=1 origin sol-data && git worktree add -q -B sol-data run-sol FETCH_HEAD || exit 1      # without its files it does not start, so it can never begin again with $100 by accident
  while :; do
    guard run-sol/dashboard.json python sol/desk.py "$cmd"; rc=$?
    save || save || save || echo "not saved, trying again after the next check"
    [ $((SECONDS - t0)) -lt "${MAX_SECONDS:-18000}" ] || break
    [ "$rc" = 0 ] || sleep "${PAUSE:-30}"      # something went wrong: do not hammer the price sites
    net git fetch -q origin main && git merge -q --ff-only FETCH_HEAD || echo "still on the old code"
    cmd=once
    next=$(net gh api "repos/$GITHUB_REPOSITORY/actions/runs?event=workflow_dispatch&branch=main&created=%3E%3D$STARTED&per_page=50" \
      --jq '[.workflow_runs[]|select(.display_title=="sol bot kill" or .display_title=="sol bot resume")][0]|select(.)|"\(.id) \(.display_title)"' 2>/dev/null)
    if [ -n "$next" ] && [[ "$HANDLED" != *" ${next%% *} "* ]]; then HANDLED="$HANDLED${next%% *} "; cmd="${next##* }"; fi
  done
  net gh workflow run sol-bot.yml --ref main -f command=once || echo "the next machine has to wait for GitHub's clock"      # GitHub's clock can be more than an hour late, so this machine calls the next one itself
  exit $rc
}
save() {
  git -C run-sol add -A
  git -C run-sol diff --cached --quiet || git -C run-sol commit -qm "check"
  net git -C run-sol push -q origin HEAD:sol-data
}
main "$@"

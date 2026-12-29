#!/bin/bash
# Runs the bot for BTC, SOL and ZEC nonstop for about 5 hours. Its results go to the branch majors-data, so it never gets in the way of the first bot.
main() {
  local cmd="$1" t0=$SECONDS rc next
  export HANDLED=" " BOT_DIR="$PWD/run-majors"; STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  git config user.name majors-bot; git config user.email paper-bot@users.noreply.github.com
  git fetch -q --depth=1 origin majors-data && git worktree add -q -B majors-data run-majors FETCH_HEAD || exit 1      # without its files it does not start, so it can never begin again with $100 by accident
  while :; do
    python majors/desk.py "$cmd"; rc=$?
    save || save || save || echo "not saved, trying again after the next check"
    [ $((SECONDS - t0)) -lt "${MAX_SECONDS:-18000}" ] || break
    [ "$rc" = 0 ] || sleep "${PAUSE:-30}"      # something went wrong: do not hammer the price sites
    git fetch -q origin main && git merge -q --ff-only FETCH_HEAD || echo "still on the old code"
    cmd=once
    next=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs?event=workflow_dispatch&branch=main&created=%3E%3D$STARTED&per_page=50" \
      --jq '[.workflow_runs[]|select(.display_title=="main coins kill" or .display_title=="main coins resume")][0]|select(.)|"\(.id) \(.display_title)"' 2>/dev/null)
    if [ -n "$next" ] && [[ "$HANDLED" != *" ${next%% *} "* ]]; then HANDLED="$HANDLED${next%% *} "; cmd="${next##* }"; fi
  done
  gh workflow run majors-bot.yml --ref main -f command=once || echo "the next machine has to wait for GitHub's clock"      # GitHub's clock can be more than an hour late, so this machine calls the next one itself
  exit $rc
}
save() {
  git -C run-majors add -A
  git -C run-majors diff --cached --quiet || git -C run-majors commit -qm "check"
  git -C run-majors push -q origin HEAD:majors-data
}
main "$@"

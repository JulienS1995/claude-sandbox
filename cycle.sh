#!/bin/bash
# Runs the bot once and saves. While a meme coin is held it goes straight on to the next check, so no coin waits for a new machine to start.
main() {
  local cmd="$1" t0=$SECONDS started handled=" " rc next
  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  git config user.name paper-bot; git config user.email paper-bot@users.noreply.github.com
  while :; do
    python bot.py "$cmd"; rc=$?
    save || save || save || echo "not saved, trying again after the next check"
    python -c 'import bot,sys; sys.exit(0 if (bot.meme_state() or {}).get("open") else 1)' || break
    [ $((SECONDS - t0)) -lt "${MAX_SECONDS:-18000}" ] || break
    cmd=once                     # a stop or resume asked for meanwhile is done here, not after the coins are sold
    next=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs?event=workflow_dispatch&branch=main&created=%3E%3D$started&per_page=50" \
      --jq '[.workflow_runs[]|select(.display_title=="kill" or .display_title=="resume")][0]|select(.)|"\(.id) \(.display_title)"' 2>/dev/null)
    if [ -n "$next" ] && [[ "$handled" != *" ${next%% *} "* ]]; then handled="$handled${next%% *} "; cmd="${next##* }"; fi
  done
  exit $rc
}
save() {
  git add run
  git diff --cached --quiet || git commit -qm "check"
  git pull -q --rebase origin main || { git rebase --abort; return 1; }
  git push -q origin HEAD:main
}
main "$@"

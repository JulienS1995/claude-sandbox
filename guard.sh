# Nothing may wait forever: on January 2, 2027 two bots stood still for an hour because a connection never answered.
git config --global http.lowSpeedLimit 500; git config --global http.lowSpeedTime 30      # a transfer that stands still for 30 seconds is given up
net() { timeout -k 5 60 "$@"; }
guard() {      # guard FILE COMMAND...: runs the command and stops it when it has not written FILE for 15 minutes
  local f="$1" p w rc; shift; touch "$f" 2>/dev/null
  "$@" & p=$!
  ( while sleep "${GUARD_EVERY:-30}"; do [ $(( $(date +%s) - $(stat -c %Y "$f" 2>/dev/null || date +%s) )) -lt "${GUARD_SECONDS:-900}" ] || { echo "frozen, starting again"; kill $p; sleep 10; kill -9 $p; exit; }; done ) 2>/dev/null & w=$!
  wait $p; rc=$?; kill $w 2>/dev/null; wait $w 2>/dev/null; return $rc
}

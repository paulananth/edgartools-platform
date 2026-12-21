#!/usr/bin/env bash
# PostToolUse hook for Bash: once a hosted load has been started, bring the monitor up as soon as its task runs.
# Reads the hook's JSON on stdin; acts only on a command that starts the load state machine. Retries every 30 s for
# 15 minutes (the task takes minutes to start), in the background, then stops.
set -uo pipefail
command="$(python3 -c 'import sys, json; print(json.load(sys.stdin).get("tool_input", {}).get("command", ""))' 2>/dev/null)"
case "$command" in
  *start-execution*edgartools-prod-load-run*|*edgartools-prod-load-run*start-execution*) ;;
  *) exit 0 ;;
esac
keeper="$HOME/.local/share/edgartools/monitoring-stack/bin/monitor-when-loading.sh"
log="$HOME/.local/state/edgartools/monitor-when-loading.log"
common="$(git -C "$(dirname "$0")" rev-parse --path-format=absolute --git-common-dir)" || exit 0
export REPO="$(dirname "$common")"
agent="$HOME/Library/LaunchAgents/com.edgartools.monitor-when-loading.plist"
reads="$(python3 -c 'import plistlib, sys; print(plistlib.load(open(sys.argv[1], "rb"))["EnvironmentVariables"]["REPO"])' "$agent" 2>/dev/null)"
# a missing or older keeper, or one that reads another checkout, is installed from the skill
{ cmp -s "$keeper" "$(dirname "$0")/monitor_when_loading.sh" && [ "$reads" = "$REPO" ]; } || bash "$(dirname "$0")/install_keeper.sh" >> "$log" 2>&1
[ -f "$keeper" ] || exit 0   # an install that failed leaves the keeper that is there to watch this load
(
  for _ in $(seq 30); do
    out="$(bash "$keeper" 2>&1)"; printf '%s\n' "$out" >> "$log"
    case "$out" in *"monitor up for"*) exit 0 ;; esac
    sleep 30
  done
) >/dev/null 2>&1 &
exit 0

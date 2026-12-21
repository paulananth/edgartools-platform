#!/usr/bin/env bash
# Installs the monitor keeper on this Mac: copies monitor_when_loading.sh outside any checkout (so a deleted worktree never
# blinds it) and loads the launch agent that runs it every 300 s. Run it again to update the installed copy.
#
#   bash skills/load-monitoring/scripts/install_keeper.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
common="$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)" || { echo "install_keeper.sh runs from a checkout" >&2; exit 2; }
repo="$(dirname "$common")"   # the checkout this runs from, its main folder: a worktree may be deleted
[ -e "$repo/.git" ] || { echo "install_keeper.sh: the git folder $common is kept apart from its checkout; run it from a checkout that holds its own" >&2; exit 2; }
stack="$HOME/.local/share/edgartools/monitoring-stack"
label=com.edgartools.monitor-when-loading
plist="$HOME/Library/LaunchAgents/$label.plist"
mkdir -p "$stack/bin" "$HOME/.local/state/edgartools" "$HOME/Library/LaunchAgents"
install -m 0755 "$here/monitor_when_loading.sh" "$stack/bin/monitor-when-loading.sh"
if [ ! -f "$stack/skills/load-monitoring/scripts/monitoring.py" ]; then   # first install: the keeper refreshes this copy from origin/main each tick
  mkdir -p "$stack/skills" "$stack/infra"
  cp -R "$here/.." "$stack/skills/load-monitoring"
  cp -R "$here/../../../infra/monitoring" "$stack/infra/monitoring"
fi
python3 - "$plist" "$label" "$stack/bin/monitor-when-loading.sh" "$repo" <<'PLIST'
import os
import plistlib
import sys

plist, label, keeper, repo = sys.argv[1:]
home = os.environ["HOME"]
log = f"{home}/.local/state/edgartools/monitor-when-loading.log"
with open(plist, "wb") as stream:
    plistlib.dump({"Label": label, "ProgramArguments": [keeper], "RunAtLoad": True, "StartInterval": 300,
                   "EnvironmentVariables": {"PATH": f"{home}/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
                                            "HOME": home, "REPO": repo},
                   "StandardOutPath": log, "StandardErrorPath": log}, stream)
PLIST
launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$plist"
echo "monitor keeper installed: $stack/bin/monitor-when-loading.sh, launch agent $label every 300 s"

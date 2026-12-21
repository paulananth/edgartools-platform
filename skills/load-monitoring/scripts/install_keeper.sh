#!/usr/bin/env bash
# Installs the monitor keeper on this Mac: copies monitor_when_loading.sh outside any checkout (so a deleted worktree never
# blinds it) and loads the launch agent that runs it every 300 s. Run it again to update the installed copy.
#
#   bash skills/load-monitoring/scripts/install_keeper.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
common="$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)" || { echo "install_keeper.sh runs from a checkout" >&2; exit 2; }
repo="$(dirname "$common")"   # the checkout this runs from, its main folder: a worktree may be deleted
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
cat > "$plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array><string>$stack/bin/monitor-when-loading.sh</string></array>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string><key>HOME</key><string>$HOME</string><key>REPO</key><string>$repo</string></dict>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>300</integer>
  <key>StandardOutPath</key><string>$HOME/.local/state/edgartools/monitor-when-loading.log</string>
  <key>StandardErrorPath</key><string>$HOME/.local/state/edgartools/monitor-when-loading.log</string>
</dict>
</plist>
PLIST
launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$plist"
echo "monitor keeper installed: $stack/bin/monitor-when-loading.sh, launch agent $label every 300 s"

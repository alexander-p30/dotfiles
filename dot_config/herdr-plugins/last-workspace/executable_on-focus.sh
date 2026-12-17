#!/usr/bin/env bash
# herdr "last-workspace" plugin — focus tracker.
#
# Runs on every workspace.focused event. Maintains a 2-line state file:
#   line 1 = current  (the tab focused right now)
#   line 2 = previous (the tab focused just before it)
# so toggle.sh can bounce between the two most-recently-focused tabs, exactly
# like tmux `last-window`.
#
# It tracks TABS, not workspaces: worktree sessions are tabs inside one project
# workspace, so a workspace-only history skips every switch between them.
#
# herdr fires workspace.focused for ANY tab focus, even inside the same
# workspace (fzf picker, prefix+w, prefix+h/l, mouse, the toggle action, ...).
# The payload only carries the workspace id, so read the focused tab from the
# live snapshot instead.

set -u

STATE="${XDG_STATE_HOME:-$HOME/.local/state}/herdr/last-workspace"

new=$(herdr api snapshot 2>/dev/null | jq -r '.result.snapshot.focused_tab_id // empty' 2>/dev/null)

[ -z "$new" ] && exit 0

mkdir -p "$(dirname "$STATE")"

# Current is line 1 of the state file (line 2, the old previous, is recomputed).
cur=$(sed -n '1p' "$STATE" 2>/dev/null)

# Only record a change when the focused tab actually differs. previous becomes
# the old current; current becomes the newly-focused tab.
if [ "$new" != "$cur" ]; then
  printf '%s\n%s\n' "$new" "$cur" > "$STATE"
fi

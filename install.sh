#!/usr/bin/env sh
# Links the agent-engineering-roles skill into the skill folders coding agents read:
#   ~/.claude/skills   Claude Code (OpenCode reads it too)
#   ~/.agents/skills   the shared folder Pi and OpenCode read
# Symlinks, so `git pull` here updates every agent. Remove them with: ./install.sh --uninstall
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)/skills/agent-engineering-roles"
NAME=agent-engineering-roles
TARGETS="${AER_SKILL_DIRS:-$HOME/.claude/skills $HOME/.agents/skills}"

for dir in $TARGETS; do
  dest="$dir/$NAME"
  if [ "${1:-}" = "--uninstall" ]; then
    if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$SRC" ]; then rm "$dest"; echo "removed  $dest"; fi
    continue
  fi
  mkdir -p "$dir"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$SRC" ]; then echo "ok       $dest"; continue; fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    backup="$dest.backup.$(date +%Y%m%d%H%M%S)"
    mv "$dest" "$backup"
    echo "moved    $dest -> $backup" >&2
  fi
  ln -s "$SRC" "$dest"
  echo "linked   $dest"
done

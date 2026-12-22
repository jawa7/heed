#!/usr/bin/env bash
# heed installer (macOS/Linux) — clones (or updates) the skill into
# ~/.claude/skills/heed and bootstraps its local environment.
# Safe to re-run: updates in place instead of re-cloning.
#
#   curl -fsSL https://raw.githubusercontent.com/jawa7/heed/main/install.sh | bash
#
# Override the install location with HEED_HOME=/some/path before piping in.
set -euo pipefail

REPO_URL="https://github.com/jawa7/heed"
TARGET_DIR="${HEED_HOME:-$HOME/.claude/skills/heed}"

info() { printf '\033[1;34m==>\033[0m %s\n' "$1"; }
warn() { printf '\033[1;33m==>\033[0m %s\n' "$1"; }

if [ -d "$TARGET_DIR/.git" ]; then
  info "heed already installed at $TARGET_DIR — updating"
  git -C "$TARGET_DIR" pull --ff-only
elif command -v git >/dev/null 2>&1; then
  info "Cloning heed into $TARGET_DIR"
  mkdir -p "$(dirname "$TARGET_DIR")"
  git clone --depth 1 "$REPO_URL" "$TARGET_DIR"
else
  info "git not found — downloading a source archive instead"
  mkdir -p "$TARGET_DIR"
  curl -fsSL "$REPO_URL/archive/refs/heads/main.tar.gz" \
    | tar -xz --strip-components=1 -C "$TARGET_DIR"
fi

PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then
  warn "Python not found. Install Python (https://python.org/downloads), then:"
  warn "  Claude Code: run /heed init"
  warn "  Other agents: see $TARGET_DIR/AGENTS.md"
  exit 0
fi

info "Setting up the local environment (first run installs a few dependencies)..."
"$PY" "$TARGET_DIR/scripts/heed.py" env-check

info "Done."
info "Claude Code: run /heed init"
info "Other agents: see $TARGET_DIR/AGENTS.md"

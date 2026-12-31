#!/usr/bin/env bash
set -euo pipefail

# Syncs omarchy-plugin/ (single source of truth in VahidGarousi/Fetchly)
# into the standalone marketplace repository (VahidGarousi/omarchy-fetchly).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SRC_DIR="$REPO_ROOT/omarchy-plugin"
DEST_DIR="${OMARCHY_FETCHLY_DIR:-$(cd "$REPO_ROOT/.." && pwd)/omarchy-fetchly}"
PUSH_CHANGES="${1:-}"

if [ ! -d "$DEST_DIR/.git" ]; then
  echo "Destination git repo not found: $DEST_DIR" >&2
  echo "Clone it first: git clone https://github.com/VahidGarousi/omarchy-fetchly.git \"$DEST_DIR\"" >&2
  exit 1
fi

rsync -av --delete \
  --exclude '.git' \
  --exclude '.github' \
  "$SRC_DIR/" "$DEST_DIR/"

if command -v omarchy >/dev/null 2>&1; then
  omarchy plugin validate "$DEST_DIR"
fi

if [ "$PUSH_CHANGES" = "--push" ]; then
  MSG="${2:-chore: sync omarchy plugin from VahidGarousi/Fetchly}"
  git -C "$DEST_DIR" add -A
  if ! git -C "$DEST_DIR" diff --cached --quiet; then
    git -C "$DEST_DIR" commit -m "$MSG"
    git -C "$DEST_DIR" push origin main
  else
    echo "No changes to push in $DEST_DIR."
  fi
fi

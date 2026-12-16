#!/usr/bin/env bash
# GitOps — Phase 2 : remplacement des originaux par des symlinks vers le dépôt
set -uo pipefail
SRC=$HOME/.hermes
LIVE=$HOME/agence-gitops/live
OK=0
FAIL=0

symlink_file() {
  local target="$1" link="$2"
  if [ -f "$target" ]; then
    rm -f "$link"
    ln -s "$target" "$link" && { OK=$((OK+1)); } || { echo "  ECHEC FILE: $link"; FAIL=$((FAIL+1)); }
  else
    echo "  ABSENT (skip): $target"
  fi
}

symlink_dir() {
  local target="$1" link="$2"
  if [ -d "$target" ]; then
    rm -rf "$link"
    ln -s "$target" "$link" && { OK=$((OK+1)); } || { echo "  ECHEC DIR: $link"; FAIL=$((FAIL+1)); }
  else
    echo "  ABSENT (skip): $target"
  fi
}

echo "=== 1. Global (profil default) ==="
symlink_file "$LIVE/SOUL.md"     "$SRC/SOUL.md"
symlink_file "$LIVE/config.yaml" "$SRC/config.yaml"
symlink_dir  "$LIVE/skills"      "$SRC/skills"

echo "=== 2. Profils ==="
for p in "$SRC"/profiles/*/; do
  prof=$(basename "$p")
  if [ ! -d "$LIVE/profiles/$prof" ]; then echo "  SKIP $prof (absent du repo)"; continue; fi
  symlink_file "$LIVE/profiles/$prof/SOUL.md"     "$p/SOUL.md"
  symlink_file "$LIVE/profiles/$prof/config.yaml" "$p/config.yaml"
  symlink_dir  "$LIVE/profiles/$prof/memories"    "$p/memories"
  symlink_dir  "$LIVE/profiles/$prof/skills"      "$p/skills"
done

echo ""
echo "=== RÉSULTAT: $OK symlinks créés, $FAIL échecs ==="

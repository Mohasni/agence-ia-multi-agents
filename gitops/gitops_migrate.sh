#!/usr/bin/env bash
# GitOps Agence Mohasni — Phase 1 : création du dépôt + migration (copie) des fichiers critiques
set -euo pipefail

GIT=$HOME/agence-gitops
BARE=$GIT/repo.git
LIVE=$GIT/live
SRC=$HOME/.hermes

echo "=== Taille des données à migrer ==="
du -sh "$SRC/skills" 2>/dev/null
du -sh "$SRC/profiles" 2>/dev/null

echo "=== 1. Bare repo ==="
mkdir -p "$BARE"
if [ ! -d "$BARE/objects" ]; then git init --bare "$BARE" >/dev/null 2>&1; fi

echo "=== 2. Working tree (clone du bare) ==="
if [ ! -d "$LIVE/.git" ]; then git clone "$BARE" "$LIVE" >/dev/null 2>&1; fi

echo "=== 3. Copie fichiers globaux (profil default) ==="
rm -rf "$LIVE/SOUL.md" "$LIVE/config.yaml" "$LIVE/skills" "$LIVE/scripts"
cp -a "$SRC/SOUL.md" "$LIVE/SOUL.md"
cp -a "$SRC/config.yaml" "$LIVE/config.yaml"
cp -a "$SRC/skills" "$LIVE/skills"

echo "=== 3b. Copie scripts d'automatisation (versionnés, non symlinkés) ==="
mkdir -p "$LIVE/scripts"
[ -d "$SRC/profiles/admin/scripts" ] && cp -a "$SRC/profiles/admin/scripts/." "$LIVE/scripts/"

echo "=== 4. Copie des profils ==="
rm -rf "$LIVE/profiles"
mkdir -p "$LIVE/profiles"
for p in "$SRC"/profiles/*/; do
  prof=$(basename "$p")
  mkdir -p "$LIVE/profiles/$prof"
  [ -f "$p/SOUL.md" ] && cp -a "$p/SOUL.md" "$LIVE/profiles/$prof/SOUL.md"
  [ -f "$p/config.yaml" ] && cp -a "$p/config.yaml" "$LIVE/profiles/$prof/config.yaml"
  [ -d "$p/memories" ] && cp -a "$p/memories" "$LIVE/profiles/$prof/memories"
  [ -d "$p/skills" ] && cp -a "$p/skills" "$LIVE/profiles/$prof/skills"
  echo "  OK $prof"
done

echo "=== 5. .gitignore strict ==="
cat > "$LIVE/.gitignore" <<'EOF'
# ===== Données volatiles & lourdes (NE JAMAIS committer) =====
*.db
*.db-shm
*.db-wal
*.sqlite
*.sqlite3
kanban.db

# Sessions & historique conversationnel
sessions/
**/sessions/

# Logs
*.log
logs/
**/logs/

# Caches & artefacts
__pycache__/
*.pyc
*.pyo
.venv/
venv/
node_modules/
audio_cache/
**/audio_cache/
.pytest_cache/
.mypy_cache/
.tox/

# Secrets & auth (identité, clés API)
.env
**/.env
.env.*
auth.json
**/auth.json
*.pem
*.key
id_rsa*
id_ed25519*

# OS
.DS_Store
*.swp
*~
EOF

echo "=== 6. Commit initial ==="
cd "$LIVE"
git add -A
if ! git -c user.name="agence-bot" -c user.email="bot@agence-mohasni.local" commit -m "GitOps: migration initiale (SOUL, configs, skills, profils, scripts)"; then
  echo "(aucun changement à committer)"
fi

echo "=== 7. Push vers bare (origin) ==="
BRANCH=$(git branch --show-current)
git push -u origin "$BRANCH" 2>&1 | tail -4

echo "=== RÉSULTAT ==="
echo "Taille working tree: $(du -sh "$LIVE" | cut -f1)"
echo "Fichiers versionnés : $(git ls-files | wc -l)"
echo "HEAD: $(git rev-parse --short HEAD 2>/dev/null)"

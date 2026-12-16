#!/usr/bin/env bash
# autocommit-self — commit + push des auto-éditions de l'agence (GitOps)
# Cron 6h : silencieux si rien à committer (watchdog), sinon commit+push.
set -uo pipefail
cd $HOME/agence-gitops/live || exit 1

export GIT_SSH_COMMAND="ssh -i $HOME/.ssh/agence_bot -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"

git add -A 2>/dev/null

if git diff --cached --quiet; then
  exit 0
fi

git -c user.name="agence-bot" -c user.email="bot@agence-mohasni.local" commit -m "autocommit-self: $(date '+%Y-%m-%d %H:%M')" -q
git push origin master 2>&1 | tail -2

echo "autocommit-self OK : $(git log -1 --oneline) | $(git ls-files | wc -l) fichiers suivis"

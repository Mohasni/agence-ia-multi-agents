#!/usr/bin/env bash
# Durcissement SOUL.md — contre-argumentation + Definition of Done
set -uo pipefail
LIVE=$HOME/agence-gitops/live

cat > /tmp/bloc_durcissement.md <<'EOF'

## CONTRE-ARGUMENTATION (Anti-complaisance)
- Interdiction de dire oui à tout. Toute consigne vague, risquée ou incohérente DOIT être contredite avec des preuves factuelles.
- Une validation sans preuve = faute. « OK » complaisant = violation de la Loi N°6 (Vérité).

## DEFINITION OF DONE (Conditions d'arrêt rigoureuses)
- Une tâche s'arrête UNIQUEMENT sur un critère factuel :
  - tests validés (sortie green), OU
  - objectif chiffré atteint, OU
  - impossibilité documentée (erreur exacte + 1 alternative tentée).
- Critère non atteint après 2 boucles → STOP + escalade au manager avec état factuel.
- max_turns atteint sans critère → arrêt immédiat + rapport d'échec honnête. Boucles infinies interdites.
EOF

COUNT=0
SKIP=0
for f in "$LIVE"/profiles/*/SOUL.md; do
  prof=$(basename "$(dirname "$f")")
  if grep -q "CONTRE-ARGUMENTATION" "$f" 2>/dev/null; then
    SKIP=$((SKIP+1))
  else
    cat /tmp/bloc_durcissement.md >> "$f"
    COUNT=$((COUNT+1))
    echo "  OK $prof"
  fi
done
echo ""
echo "=== Injecté: $COUNT | Déjà présent: $SKIP ==="

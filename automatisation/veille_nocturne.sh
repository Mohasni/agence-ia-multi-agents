#!/usr/bin/env bash
# Boucle d'Autonomie Nocturne — veille P1 (deep-research) + P8 (log-analyzer)
# Cron 03h00 → rapport Markdown dans l'Inbox Admin avant 08h00
set -uo pipefail

DATE=$(date '+%Y-%m-%d')
INBOX=$HOME/Espace_Travail_Agence/Admin/Inbox
mkdir -p "$INBOX"

MODEL=deepseek-v4-flash
P1_FILE=/tmp/veille_p1_$DATE.md
P8_FILE=/tmp/veille_p8_$DATE.md
rm -f "$P1_FILE" "$P8_FILE"

P1_PROMPT="Utilise le skill deep-research. Veille technique ciblée du jour. Thèmes : (1) cybersécurité (CVE critiques, failles, ransomwares), (2) développement web (Java/Spring Boot, React, PostgreSQL, Keycloak), (3) IA/LLM (DeepSeek, OpenRouter, agents autonomes). Pour chaque pépite : titre, URL source, 2 lignes factuelles. Max 15 pépites. Si introuvable, écris INFORMATION INTROUVABLE. ÉCRIS ton rapport Markdown final dans le fichier $P1_FILE, puis réponds uniquement DONE."

P8_PROMPT="Utilise le skill log-analyzer. Analyse les logs de l'agence des dernières 24h (~/.hermes/logs/ et ~/.hermes/profiles/*/logs/). Détecte : erreurs, rate limits, timeouts, blocages, coûts anormaux. Rapport factuel : erreurs par type, agents concernés, recommandations. Si aucun log exploitable, écris INFORMATION INTROUVABLE. ÉCRIS ton rapport Markdown final dans le fichier $P8_FILE, puis réponds uniquement DONE."

echo "[veille $(date '+%H:%M:%S')] P1 (Recherche / deep-research) — max_turns=20"
timeout 900 hermes --profile chercheur chat -q "$P1_PROMPT" --max-turns 20 -m "$MODEL" > /tmp/veille_p1_stdout.log 2>&1
P1_EXIT=$?

echo "[veille $(date '+%H:%M:%S')] P8 (IA / log-analyzer) — max_turns=15"
timeout 900 hermes --profile ada chat -q "$P8_PROMPT" --max-turns 15 -m "$MODEL" > /tmp/veille_p8_stdout.log 2>&1
P8_EXIT=$?

RAPPORT="$INBOX/rapport_veille_$DATE.md"
{
  echo "# Rapport de Veille Nocturne — $DATE"
  echo ""
  echo "## 1. Veille technique (P1 Recherche — deep-research)"
  echo ""
  if [ -s "$P1_FILE" ]; then cat "$P1_FILE"; else echo "_P1: aucun rapport produit (exit=$P1_EXIT)_"; fi
  echo ""
  echo "## 2. Analyse des logs (P8 IA — log-analyzer)"
  echo ""
  if [ -s "$P8_FILE" ]; then cat "$P8_FILE"; else echo "_P8: aucun rapport produit (exit=$P8_EXIT)_"; fi
  echo ""
  echo "---"
  echo "*Généré automatiquement le $DATE à $(date '+%H:%M') — Boucle d'Autonomie Nocturne*"
} > "$RAPPORT"

echo "[veille $(date '+%H:%M:%S')] Rapport déposé: $RAPPORT"

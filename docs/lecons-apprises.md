# Leçons apprises

Ce projet m'a surtout appris ce qui ne marche pas avec les systèmes multi-agents, et pourquoi. Chaque leçon vient d'un incident réel.

## Ce que les mesures ont montré

L'audit de consommation ([`monitoring/audit_tokens.py`](../monitoring/audit_tokens.py)) a révélé trois choses :

- **Une minorité d'agents faisait l'essentiel de la consommation**, l'orchestrateur en tête : il relisait tout le contexte à chaque étape.
- **Beaucoup d'agents ne travaillaient presque jamais.** Un organigramme plus grand ne produit pas plus de travail.
- **Le cache fonctionnait bien.** Le problème n'était donc pas le prix des tokens, mais le volume d'allers-retours entre agents.

## Incidents et règles qui en sont sorties

### 1. Un agent a inventé une source, un autre pôle a travaillé dessus
Un agent de recherche a cité un site web qui n'existait pas, et le pôle Conception a bâti son analyse dessus. Un autre a inventé des noms de commerces et de personnes.

**Règle ajoutée :** toute information introuvable est écrite « INFORMATION INTROUVABLE », et chaque chiffre doit avoir une source. Le manager vérifie les données avant de lancer l'étape suivante.

### 2. La délégation native expirait
L'outil intégré de délégation entre agents dépassait le délai d'attente du modèle à chaque essai, chez cinq agents différents.

**Règle ajoutée :** lancer un agent comme un processus séparé en ligne de commande, et découper les gros contextes (plus de 10 Ko) en étapes.

### 3. Un agent a analysé plusieurs nuits de suite un journal figé
L'agent de veille analysait chaque nuit les mêmes lignes de journal, sans voir que le fichier n'était plus mis à jour depuis un incident.

**Règle ajoutée :** vérifier la date de la source avant toute analyse ; une source figée depuis plus de 24 heures est un incident à remonter, pas une donnée à analyser.

### 4. Des agents disaient oui à tout
Un manager annonçait une « revue qualité » sur un livrable qui n'existait pas encore.

**Règle ajoutée** (injectée dans tous les agents par [`soul_durcissement.sh`](../automatisation/soul_durcissement.sh)) : contredire toute consigne vague ou risquée, et ne terminer une tâche que sur un critère factuel (tests réussis, objectif chiffré atteint, ou impossibilité documentée). Après deux échecs, arrêt et escalade.

### 5. Des tâches dépendantes lancées en parallèle
Un agent de rédaction a été lancé en même temps que ceux qui devaient lui fournir ses données, et a donc écrit à partir de données provisoires.

**Règle ajoutée :** ne jamais paralléliser ce qui dépend d'un autre résultat.

### 6. Le pôle Commerce a été arrêté
Il devait faire de l'achat-revente en ligne. Les plateformes visées interdisent l'automatisation et la détectent : même une recherche automatique peut faire bannir le compte.

**Décision :** arrêt du pôle. Un projet doit être légal et respecter les conditions d'utilisation avant d'être efficace.

## Ce que je retiens pour la suite

1. **Chaque passage de relais perd du contexte.** Une hiérarchie d'agents additionne les erreurs à chaque étage.
2. **Une personnalité ne rend pas un agent plus compétent.** Ce qui fait la qualité : les outils, le contexte, la vérification.
3. **Ce qui peut être déterministe doit l'être.** La collecte et le tri de la veille sont plus fiables, gratuits et testables sans IA.
4. **Mesurer avant d'optimiser.**
5. **Les règles communes doivent être partagées automatiquement.** Une base de connaissance commune, injectée dans chaque agent, évitait de répéter une erreur d'un pôle à l'autre.
6. **L'humain garde les décisions irréversibles** : e-mails à de vrais clients, mises en production.

# Agence IA multi-agents

> Une agence de développement web et de cybersécurité simulée par **28 agents IA autonomes**, organisés en 9 pôles métier et déployés sur un serveur cloud ARM. Projet personnel, été 2026.

**English summary.** A personal R&D project: I designed, deployed and operated a 28-agent AI "web agency" (research, design, development, security, deployment, legal) on an Oracle Cloud ARM server, with GitOps-versioned agent configurations, file-based inter-agent messaging, a deterministic news-monitoring pipeline with tests, and token-usage auditing. I then measured its real behaviour and used those findings to build a simpler [v2](https://github.com/Mohasni/agence-ia-v2).

---

## En bref

| | |
|---|---|
| **Objectif** | Automatiser le cycle complet d'une agence web : trouver un client, concevoir, coder, sécuriser, déployer |
| **Organisation** | 1 orchestrateur, 9 pôles, 28 agents spécialisés, chacun avec son rôle, sa mémoire et ses règles |
| **Infrastructure** | Oracle Cloud (ARM, 4 cœurs, 24 Go), Ubuntu 24.04, n8n, PostgreSQL |
| **Agents** | Framework open source [Hermes Agent](https://github.com/NousResearch/hermes-agent) (Nous Research), modèles DeepSeek, OpenRouter et MiniMax |
| **Ingénierie** | Configuration versionnée en GitOps, pipeline de veille déterministe testé, audit et surveillance de la consommation |
| **Statut** | Arrêtée volontairement après analyse, remplacée par la [version 2](https://github.com/Mohasni/agence-ia-v2) |

## Pourquoi ce projet

Je voulais comprendre, en le construisant moi-même, jusqu'où des agents IA peuvent faire tourner une entreprise : pas une démo d'un après-midi, mais un système qui tourne sur un vrai serveur, avec de vraies contraintes de mémoire, de coût et de fiabilité.

J'ai pris comme modèle une agence web réelle, avec ses métiers et sa hiérarchie, et j'ai confié chaque métier à un agent.

## Architecture

```mermaid
flowchart TD
    CEO["Moi (CEO)<br/>valide e-mails réels et mises en production"]
    A0["Agent Zéro<br/>orchestrateur et infrastructure"]
    CEO --> A0
    A0 --> P1["P1 Recherche<br/>veille, OSINT, prospection"]
    A0 --> P2["P2 Conception<br/>besoins, cahier des charges, UML"]
    A0 --> P3["P3 Design<br/>direction artistique, maquettes"]
    A0 --> P4["P4 Développement<br/>Java Spring, React"]
    A0 --> P5["P5 Cybersécurité<br/>red team, blue team"]
    A0 --> P6["P6 Déploiement<br/>DevOps"]
    A0 --> P7["P7 Légal<br/>RGPD"]
    A0 --> P8["P8 Innovation IA<br/>veille IA, coûts"]
    A0 -.-> P9["P9 Commerce<br/>(arrêté)"]
```

Points clés (détails dans [docs/architecture.md](docs/architecture.md)) :

- **Un agent = un profil isolé** : sa personnalité et ses règles (`SOUL.md`), sa configuration, sa mémoire, ses skills.
- **Communication par fichiers** : chaque pôle a une `Inbox` et une `Outbox`. Les échanges sont lisibles, traçables et survivent à un redémarrage.
- **Hiérarchie stricte** : les agents parlent à leur manager, les managers se parlent entre eux.
- **Exécution séquentielle** : les agents tournent l'un après l'autre pour ne pas saturer les 24 Go de RAM.
- **GitOps** : toutes les configurations d'agents vivent dans un dépôt Git, reliées par liens symboliques, avec un commit automatique toutes les 6 heures. Chaque changement de comportement d'un agent est versionné et réversible.
- **Garde-fous humains** : aucun e-mail à un vrai client et aucune mise en production sans ma validation.

## Ce que contient ce dépôt

| Dossier | Contenu |
|---|---|
| [`agents/`](agents/) | Conception des agents : un exemple complet de `SOUL.md` (manager du pôle Conception) et les règles communes |
| [`gitops/`](gitops/) | Migration des 24 profils vers un dépôt Git, liens symboliques, commit automatique |
| [`veille/`](veille/) | Pipeline de veille en 3 temps : collecte sans IA, tri 100 % déterministe, test de non-régression |
| [`monitoring/`](monitoring/) | Audit de la consommation de tokens par agent et par modèle, surveillance quotidienne avec seuil d'alerte |
| [`automatisation/`](automatisation/) | Veille nocturne planifiée, injection de règles dans tous les agents |
| [`docs/`](docs/) | Architecture détaillée, leçons apprises, version 2 |
| [`bureau-virtuel/`](bureau-virtuel/) | Le bureau de l'agence en Spring Boot + React : les agents bougent sur les vrais échanges, et on leur parle par un chat (captures et extraits de code) |

> Le code a été nettoyé pour la publication : chemins personnels remplacés, aucun secret, aucune donnée client.

## Réalisations

**Conception d'un projet client.** Le pôle Conception suit une méthode en 7 étapes validées une à une (besoins, cahier des charges, personas, arborescence, user stories, MCD/MLD, cas d'utilisation). Il a produit l'analyse des besoins complète d'un commerce local sans présence en ligne.

**Veille automatique sur 49 jours.** Un rapport par jour du 19 août au 6 octobre 2026. La chaîne sépare ce qui demande de l'intelligence de ce qui n'en demande pas :
1. `collecte_veille.py` récupère les données brutes (API publiques, flux RSS), sans aucun appel à une IA ;
2. `tri_veille.py` filtre, classe, déduplique et met en forme de façon 100 % déterministe : même entrée, même sortie ;
3. `test_tri_veille.py` vérifie le filtre et la classification sur 13 cas représentatifs.

**Mesure de la consommation.** Un script d'audit lit les bases SQLite des 27 profils et sort, pour chaque agent et chaque modèle, le nombre d'appels, les tokens, la part servie par le cache et le coût. Un second script surveille la dépense quotidienne et alerte au-delà d'un seuil.

**Infrastructure GitOps.** Migration de 24 profils d'agents vers un dépôt versionné, sans interruption, avec un `.gitignore` strict qui exclut secrets, bases et journaux.

**Bureau virtuel.** Une interface Spring Boot + React qui dessine l'agence en pixel art et la relie à la vraie : chaque fichier déposé dans une `Inbox` fait bouger son expéditeur, et un chat fait suivre mes messages par la hiérarchie (Agent Zéro → manager → agent) jusqu'à la vraie réponse. Voir [bureau-virtuel/](bureau-virtuel/).

![Le bureau virtuel](bureau-virtuel/captures/fichier-en-chemin.png)

## Ce que j'en ai appris

Les mesures ont montré qu'**une minorité d'agents concentrait l'essentiel de la consommation**, et que beaucoup d'agents ne travaillaient presque jamais. Le coût ne venait pas du prix des tokens (le cache fonctionnait bien), mais du **nombre d'allers-retours** entre agents.

Leçons principales (détaillées dans [docs/lecons-apprises.md](docs/lecons-apprises.md)) :

1. **Chaque passage de relais perd du contexte.** Une hiérarchie d'agents additionne les erreurs à chaque étage.
2. **Une personnalité ne rend pas un agent plus compétent.** Ce qui compte : ses outils, son contexte, et sa façon de vérifier son travail.
3. **Mesurer avant d'optimiser.** Sans audit, j'aurais accusé le mauvais coupable.
4. **Ce qui peut être déterministe doit l'être.** La collecte et le tri de la veille n'ont pas besoin d'IA : ils sont plus fiables, gratuits et testables.
5. **Respecter les règles des plateformes.** Le pôle Commerce a été arrêté : les sites de revente interdisent l'automatisation.
6. **L'humain garde les décisions irréversibles.**

## La suite : version 2

La version 2 existe : **[agence-ia-v2](https://github.com/Mohasni/agence-ia-v2)**. Elle va plus loin que le plan prévu ici : un seul agent principal avec des **skills** (des fiches de savoir-faire chargées à la demande) et un relecteur indépendant. Le premier plan, à 3 agents, reste lisible dans [docs/v2-architecture.md](docs/v2-architecture.md).

## Lancer le code

```bash
# Test du tri de veille (aucune dépendance externe)
python3 veille/test_tri_veille.py

# Collecte puis tri (écrit dans $VEILLE_DIR, par défaut ~/veille)
python3 veille/collecte_veille.py
python3 veille/tri_veille.py

# Audit de consommation des profils Hermes (fenêtre de 7 jours par défaut)
AUDIT_DAYS=7 python3 monitoring/audit_tokens.py
python3 monitoring/surveillance_conso.py
```

Python 3.10+ ; bibliothèque standard uniquement.

## Compétences mobilisées

- **Cloud et Linux** : administration d'un serveur Ubuntu sur Oracle Cloud (ARM), services systemd, accès par tunnel SSH, pare-feu
- **DevOps** : GitOps, automatisation Bash, tâches planifiées, gestion des secrets hors du code
- **Python** : scripts de collecte, de traitement et d'audit, SQLite, tests de non-régression
- **IA appliquée** : conception de systèmes multi-agents, prompt engineering, choix et routage de modèles, maîtrise des coûts
- **Méthode** : spécifications écrites avant le code, mesure, retours d'expérience documentés

## Auteur

**Mohamed Hasni** · Concepteur Développeur d'Applications (titre RNCP niveau 6) · Licence Informatique · Objectif : Cloud et DevOps

Projet publié sous licence MIT.

# Architecture détaillée

## Vue d'ensemble

L'agence reproduit l'organisation d'une agence web réelle. Chaque métier est tenu par un agent IA autonome, exécuté comme un **profil isolé** du framework [Hermes Agent](https://github.com/NousResearch/hermes-agent).

| Pôle | Manager | Agents | Rôle |
|---|---|---|---|
| Direction | Agent Zéro | — | Orchestration, infrastructure, configuration |
| P1 Recherche & acquisition | Victor | Turing (recherche), Damon (OSINT), Harvey (prospection) | Veille, recherche de prospects, données |
| P2 Conception | Sarah | Léo (besoins), Paul (rédaction), Hugo (UML) | Méthode en 7 étapes, du besoin aux cas d'utilisation |
| P3 Design UX/UI | Elena | Maya (UI), Kael (intégration) | Direction artistique, maquettes, wireframes HTML/CSS |
| P4 Développement | Alex | Marcus (back-end), Milo (front-end) | Java 17/21, Spring Boot 3, React |
| P5 Cybersécurité | Elliot | Dexter (offensif), Athena (défensif) | Tests d'intrusion et remédiation |
| P6 Déploiement | Linus | — | DevOps, mise en production |
| P7 Légal | Harvey | — | RGPD, mentions légales |
| P8 Innovation IA | Ada | Neo (coûts), Trinity (framework), Clark (vulgarisation) | Veille IA, optimisation des coûts |
| P9 Commerce | Karim | 3 agents | Arrêté (voir leçons) |

## Anatomie d'un agent

Chaque profil contient :

```
profiles/<agent>/
├── SOUL.md        # identité, mission, hiérarchie, méthode, lois de l'agence
├── config.yaml    # modèle, nombre de tours maximum, outils autorisés
├── memories/      # mémoire persistante (leçons, faits durables)
└── skills/        # savoir-faire chargés à la demande
```

Le `SOUL.md` suit toujours la même structure : identité et hiérarchie, positionnement, stack imposée, méthode de travail, contrôle qualité, communication, puis les lois communes. Un exemple complet est dans [`agents/exemple-soul-product-owner.md`](../agents/exemple-soul-product-owner.md).

## Communication entre agents

```mermaid
sequenceDiagram
    participant A0 as Agent Zéro
    participant M as Manager (ex. Sarah, P2)
    participant E as Agent (ex. Paul)
    participant M1 as Autre manager (ex. Victor, P1)
    A0->>M: Ordre déposé dans Inbox du pôle
    M->>E: Brief + méthode
    E-->>M: Livrable dans Outbox
    M->>M1: Besoin d'information d'un autre pôle
    M1-->>M: Réponse (après délégation à son équipe)
    M->>M: Validation de l'étape (sinon renvoi)
    M-->>A0: Livrable final dans Outbox + statut.md
```

Règles :
- **Dans un pôle**, les agents s'entraident librement.
- **Entre pôles**, seuls les managers se parlent.
- Chaque tâche longue tient un `statut.md` avec des cases à cocher. Si un agent est interrompu, il relit son statut et reprend où il en était.
- Les agents sont lancés en ligne de commande (`hermes --profile <agent> chat -q "<prompt>"`), l'un après l'autre.

## Infrastructure

```mermaid
flowchart LR
    subgraph VPS["Oracle Cloud · ARM 4 cœurs · 24 Go · Ubuntu 24.04"]
        H["Hermes Agent<br/>28 profils"]
        G["Dépôt Git<br/>(bare + copie de travail)"]
        N["n8n<br/>(systemd, local uniquement)"]
        PG["PostgreSQL 16<br/>(local uniquement)"]
        C["Tâches planifiées<br/>veille, commit auto"]
    end
    Moi["Moi"] -- "SSH (clé uniquement) + tunnel" --> VPS
    H -- "liens symboliques" --> G
    H -- "API" --> LLM["DeepSeek · OpenRouter · MiniMax"]
```

- **Accès** : SSH par clé uniquement ; pare-feu qui n'ouvre que le port 22. n8n et PostgreSQL n'écoutent qu'en local et s'atteignent par tunnel SSH.
- **Secrets** : fichiers `.env` par profil, permissions restreintes, exclus du dépôt.
- **Ressources** : exécution séquentielle des agents pour éviter de manquer de mémoire.

## GitOps des agents

Le comportement d'un agent dépend de quelques fichiers texte. Les versionner rend chaque modification traçable et réversible.

1. [`gitops_migrate.sh`](../gitops/gitops_migrate.sh) crée un dépôt nu et sa copie de travail, copie les `SOUL.md`, configurations, mémoires et skills de chaque profil, et pose un `.gitignore` strict (secrets, bases, journaux, caches).
2. [`gitops_symlinks.sh`](../gitops/gitops_symlinks.sh) remplace les fichiers d'origine par des liens symboliques vers le dépôt : Hermes lit et écrit directement dans la copie versionnée.
3. [`autocommit-self.sh`](../gitops/autocommit-self.sh), planifié toutes les 6 heures, commite les modifications faites par les agents eux-mêmes, et ne fait rien s'il n'y a rien à commiter.

## Routage des modèles

| Usage | Modèle | Raison |
|---|---|---|
| Presque tous les agents | DeepSeek V4 | Coût minimal, cache automatique |
| Direction artistique | OpenRouter | Accès à des modèles plus forts en design |
| Développement | MiniMax (offre dédiée au code) | Forfait plutôt que paiement au token |
| Tâches de fond (veille) | DeepSeek V4 Flash | Le moins cher pour des tâches simples |

## Surveillance

- [`audit_tokens.py`](../monitoring/audit_tokens.py) : audit ponctuel, par agent et par modèle (appels, tokens, cache, coût), sortie JSON.
- [`surveillance_conso.py`](../monitoring/surveillance_conso.py) : rapport quotidien par jour, par pôle et top 5 des agents, avec alerte au-delà d'un seuil.

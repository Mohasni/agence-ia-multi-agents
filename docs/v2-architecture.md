# Version 2 : de 28 agents à 3

> Premier plan, gardé pour l'historique. La version construite est plus simple : un agent principal et un relecteur. Voir [agence-ia-v2](https://github.com/Mohasni/agence-ia-v2). Le prospecteur et l'interface web n'ont pas été réalisés.

## Principe

Un agent séparé n'existe que s'il a besoin d'au moins une de ces trois choses :

1. **Un regard indépendant** : celui qui a écrit le code ne doit pas valider son propre travail.
2. **Des droits différents** : lecture seule, ou au contraire accès à la production.
3. **Un rythme différent** : il tourne seul, sur un planning, sans intervention.

Tout le reste devient une **skill** : une fiche de savoir-faire que l'agent charge seulement quand il en a besoin, au lieu d'un agent permanent qui coûte du contexte à chaque appel.

## Les trois agents

```mermaid
flowchart TD
    Moi["Moi<br/>valide e-mails, devis, mises en ligne"]
    UI["Interface web<br/>Spring Boot + React"]
    AP["Agent principal<br/>skills : cahier des charges, maquette,<br/>dev, déploiement, juridique"]
    AU["Auditeur<br/>lecture seule, regard neuf"]
    PR["Prospecteur<br/>planifié, modèle économique"]
    DB[("PostgreSQL<br/>clients, projets, tâches, coûts")]
    Moi --> UI
    UI --> AP
    AP -- "fait relire" --> AU
    PR --> DB
    AP --> DB
    UI --> DB
```

| Agent | Remplace | Pourquoi séparé |
|---|---|---|
| **Agent principal** | Pôles 2, 3, 4, 6, 7 | — (garde tout le contexte du projet, rien ne se perd entre les étapes) |
| **Auditeur** | Pôle 5 | Regard indépendant et droits limités à la lecture |
| **Prospecteur** | Pôles 1 et 8 (veille) | Tourne seul chaque matin, sur un modèle peu coûteux |

## Ce qui change

| | Version 1 | Version 2 |
|---|---|---|
| Agents | 28 | 3 |
| Savoir-faire | Dans des agents permanents | Dans des skills chargées à la demande |
| Coordination | Hiérarchie, allers-retours | Un agent principal qui garde le contexte |
| État partagé | Fichiers Inbox/Outbox | Base PostgreSQL |
| Pilotage | Ligne de commande | Interface web avec validations |
| Clés de production | Accessibles aux agents | Hors de portée des agents, utilisées après validation |

## Ce qui reste de la version 1

- La configuration versionnée en GitOps
- La séparation entre traitement déterministe et IA
- La surveillance de la consommation
- Les règles de vérité et la définition de « terminé »
- La validation humaine des actions irréversibles

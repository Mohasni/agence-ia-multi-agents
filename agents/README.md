# Conception des agents

Chaque agent est défini par un `SOUL.md` : un texte qui fixe son identité, sa mission, sa hiérarchie, sa méthode et ses règles. C'est le seul endroit où son comportement est décrit, d'où l'intérêt de le versionner (voir [`gitops/`](../gitops/)).

## Exemple complet

[`exemple-soul-product-owner.md`](exemple-soul-product-owner.md) : Sarah, manager du pôle Conception. Il montre :

- une **méthode séquentielle en 7 étapes**, chacune confiée à un agent précis et validée avant la suivante ;
- le **rôle de verrou qualité** du manager (renvoi des livrables flous) ;
- les **règles de communication** (vertical dans le pôle, manager à manager entre pôles) ;
- les **lois communes** de l'agence ;
- le bloc **contre-argumentation et définition de « terminé »**, ajouté automatiquement à tous les agents.

## Les lois communes

| Loi | Contenu |
|---|---|
| 1. Flux | Dans un pôle, communication libre ; entre pôles, uniquement de manager à manager |
| 2. Escalade | Deux échecs d'un agent : son manager reprend. Deux échecs du manager : il remonte |
| 3. Pédagogie | Un manager explique la méthode et corrige, il ne fait pas le travail à la place de son agent |
| 4. Mémoire | Toute solution trouvée est sauvegardée et réappliquée si le problème revient |
| 5. Autonomie | Enchaîner les étapes jusqu'à la livraison, sans attendre de relance |
| 6. Vérité | Aucune donnée inventée : « INFORMATION INTROUVABLE » plutôt qu'une supposition |

## La base de connaissance commune

Un fichier partagé, injecté dans chaque agent à sa création, recense les leçons apprises par tous les pôles (une quinzaine d'entrées). Quand un pôle découvre un piège, tous les autres en profitent. Les principales sont reprises dans [`docs/lecons-apprises.md`](../docs/lecons-apprises.md).

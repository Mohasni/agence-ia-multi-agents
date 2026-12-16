# Bureau virtuel de l'agence

> Une interface en **Spring Boot + React** qui montre mon agence d'agents IA comme un petit jeu vidéo 2D, **branchée sur la vraie agence** : les agents se déplacent quand ils s'envoient de vrais fichiers, et je peux leur parler depuis le site.

**English summary.** A Spring Boot + React "virtual office" for my 28-agent Hermes agency. The back end reads the agents' real Inbox/Outbox files (read-only) and turns each one into a movement on a hand-drawn SVG pixel-art map. A chat lets me message any agent: the back end relays it through the real chain of command (orchestrator → team manager → agent) by launching each Hermes profile in turn, and shows the agent's real answer.

Ce dossier est une **vitrine** : des captures et des extraits du code. Le projet complet reste privé, parce qu'il tourne sur mon serveur et peut réveiller de vrais agents.

![Le bureau : 28 agents, 9 pôles, une salle de pause](captures/vue-ensemble.png)

---

## Ce que ça fait

| | |
|---|---|
| **Voir l'agence travailler** | Le back lit les dossiers `Inbox` et `Outbox` de chaque pôle. Quand un agent dépose un fichier pour un autre, il se lève et va le lui porter, avec une bulle : le nom du fichier et sa première phrase. |
| **Parler à un agent** | Je clique sur Maya et je lui écris. Le message passe par l'Agent Zéro, puis par Elena (sa manager), avant d'arriver à Maya, qui répond. On voit chaque maillon marcher jusqu'au suivant. |
| **Rejouer l'historique** | 172 vrais échanges retrouvés sur le serveur, rejoués dans l'ordre : ordres, briefs, rapports, managers qui se parlent entre pôles. |
| **Fiche agent** | Rôle, pôle, et les 5 derniers fichiers de l'agent. |
| **Jour / nuit** | Toute l'ambiance tient dans un seul preset de couleurs. |

| Un vrai fichier en chemin | Le chat, avec le chemin du message |
| --- | --- |
| ![Ada porte sa gazette à l'Agent Zéro](captures/fichier-en-chemin.png) | ![Discussion avec Maya](captures/chat.png) |

*La capture du chat vient d'un test : la réponse y est simulée par un faux Hermès, pour ne pas réveiller les agents pendant les tests.*

![Le bureau la nuit](captures/mode-nuit.png)

## Comment c'est construit

```
bureau-agence/
├── back-end/    Java 17 · Spring Boot 4 · PostgreSQL · Liquibase · Lombok · MapStruct
└── front-end/   React 19 (JavaScript) · Vite · Tailwind CSS 4 · axios
```

Back-end découpé en `controller` → `service` (interface + `impl`) → `repository` → `entity`, avec des DTO et des mappers MapStruct. Le plan du bureau est dessiné **entièrement à la main en SVG**, dans un style pixel générique, sans aucune image reprise d'un jeu.

### 1. Retrouver qui parle à qui, dans de vrais fichiers

[`LectureFichier.java`](extraits/back-end/LectureFichier.java) et [`ActiviteServiceImpl.java`](extraits/back-end/ActiviteServiceImpl.java) parcourent l'espace de travail de l'agence **en lecture seule**. Pour chaque fichier :

1. si l'en-tête dit `De :`, `Pour :`, `Auteur :` ou `Destinataire :`, on reconnaît les agents cités ;
2. sinon, on applique la règle de l'agence : dans l'`Inbox` d'un pôle, c'est l'Agent Zéro qui écrit au manager ; dans l'`Outbox`, c'est le manager qui rend son travail ;
3. on garde le titre et la première vraie phrase comme mini-résumé, jamais le fichier entier.

```java
// « **De :** Agent Zéro (DG) · **Pour :** Alex (Pôle 4) » → Agent Zéro, puis Alex
Optional<String> de = LectureFichier.champ(contenu, LectureFichier.LIBELLES_EXPEDITEUR);
Optional<String> vers = LectureFichier.champ(contenu, LectureFichier.LIBELLES_DESTINATAIRE);
if (de.isPresent() || vers.isPresent()) {
    evenement.setSource(SourceEchange.ENTETE);
    de.ifPresent(texte -> poser(texte, agents, poleCode, evenement, true));
    vers.ifPresent(texte -> poser(texte, agents, poleCode, evenement, false));
}
```

### 2. Faire suivre un message par la hiérarchie

[`RelaisHermes.java`](extraits/back-end/RelaisHermes.java) calcule le relais (Agent Zéro → manager du pôle → agent) et réveille chaque maillon à son tour. Les agents tournent **l'un après l'autre**, dans une file d'attente à un seul fil, pour ne pas saturer le serveur.

```java
for (int etape = 0; etape < relais.size(); etape++) {
    message.setEtape(etape);              // le front suit cette étape pour animer le passage
    message = messageRepository.save(message);

    Agent maillon = relais.get(etape);
    String reponse = hermesClient.demander(maillon.getCode(), consigne(etape, relais, message));

    if (etape == relais.size() - 1) {
        message.setReponse(LectureFichier.abreger(reponse, LONGUEUR_REPONSE));
    }
}
```

Le message est recopié **mot pour mot** à chaque étape, pour qu'il ne se déforme pas en passant de main en main.

### 3. Lancer un vrai agent, sans risque d'injection

[`HermesCliClient.java`](extraits/back-end/HermesCliClient.java) lance `hermes --profile <agent> chat --query-file - -Q`. Le texte passe par l'**entrée standard**, jamais par un shell : un message contenant `$(...)` ou des backticks reste du texte. Un test le vérifie avec un faux Hermès. Il y a aussi un délai maximum par agent, et les erreurs sont remontées dans le chat au lieu de le bloquer.

```java
Process process = new ProcessBuilder(ligne)   // liste d'arguments : aucun shell
        .directory(dossier)                   // lancé depuis le dossier de l'agence
        .redirectError(erreurs.toFile())
        .start();
try (OutputStream entree = process.getOutputStream()) {
    entree.write(consigne.getBytes(StandardCharsets.UTF_8));
}
if (!process.waitFor(delaiMinutes, TimeUnit.MINUTES)) {
    process.destroyForcibly();
    throw new HermesException(profil + " n'a pas répondu en " + delaiMinutes + " minutes");
}
```

### 4. Animer ce qui se passe vraiment

Côté React, [`useActiviteAgence.js`](extraits/front-end/useActiviteAgence.js) interroge l'API toutes les 15 secondes et joue les nouveaux fichiers un par un. [`useMessages.js`](extraits/front-end/useMessages.js) suit l'étape du relais : quand elle avance, le maillon précédent marche jusqu'au suivant.

```js
// Compare l'étape reçue à celle déjà montrée, et anime ce qui s'est passé entre les deux
for (let i = vue; i < message.etape; i++) {
  ensuite(() => animerPassage(message, message.relais[i], message.relais[i + 1]));
}
```

**Les agents ne bougent jamais sans un vrai événement derrière** : un fichier déposé ou une étape du relais. Seule la salle de pause est décorative, et ils n'y vont que rarement.

## Tests

- **Back-end, 16 tests** (JUnit, base H2 en mémoire) : lecture des en-têtes, règle des dossiers, fichiers ignorés, relais Agent Zéro → Elena → Maya, erreurs d'Hermès, pôle en pause, et un faux exécutable `hermes` pour vérifier la ligne de commande et l'absence d'injection.
- **Front-end** : Vitest, ESLint, et des vérifications dans un vrai navigateur (Chromium sans écran).

## Choix assumés

- **Pas d'authentification (pas de Keycloak).** Le bureau peut réveiller de vrais agents, et chaque message coûte des appels aux modèles d'IA. Il ne tourne donc que sur mon serveur, dont le pare-feu n'ouvre que SSH, et on y accède par un tunnel.
- **Lecture seule sur l'agence** pour l'affichage. Seul le chat agit, et uniquement par la voie normale : les agents eux-mêmes, avec leurs règles et mes 4 validations obligatoires (e-mail réel, devis, cahier des charges, mise en production).
- Les déplacements suivent la date des fichiers, pas l'heure exacte où l'agent les a écrits.

---

Retour à l'agence : [README principal](../README.md)

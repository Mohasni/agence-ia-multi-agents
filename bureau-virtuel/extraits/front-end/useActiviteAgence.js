import { useEffect, useRef, useState } from "react";
import api from "../api";
import { abreger } from "../config/echanges";

const RAFRAICHISSEMENT = 15000;
const DEJA_AFFICHES = 12;

/**
 * Relie le bureau à l'agence réelle.
 * L'API lit les fichiers que les agents déposent dans leurs dossiers Inbox / Outbox.
 * - En direct : toutes les 15 s, chaque nouveau fichier fait bouger l'expéditeur jusqu'au destinataire.
 * - Replay : on rejoue dans l'ordre tous les échanges déjà retrouvés.
 * Les agents ne bougent jamais sans un vrai fichier derrière.
 */
function useActiviteAgence(deplacements, departs, agents, publier, viderEchanges, dejaMontre = () => false) {
  const [historique, setHistorique] = useState([]);
  const [replay, setReplay] = useState(null);
  const [erreur, setErreur] = useState(null);

  const file = useRef([]);
  const enCours = useRef(false);
  const dernierDate = useRef(null);
  const derniers = useRef({ deplacements, agents, publier, dejaMontre });

  useEffect(() => {
    derniers.current = { deplacements, agents, publier, dejaMontre };
  });

  const devant = (id) => ({ x: departs[id].x + 26, y: departs[id].y + 6 });

  // Les objets agents de l'API et ceux du plan ont le même id
  const surLePlan = (agent) => (agent && departs[agent.id] ? agent : null);

  const jouer = async (evenement) => {
    const { marcherVers, rentrer, dire, changerEtat, attendre, estAuBureau, reserver, liberer } =
      derniers.current.deplacements;
    const de = surLePlan(evenement.de);
    const vers = surLePlan(evenement.vers);
    const bulle = { fichier: evenement.fichier, texte: abreger(evenement.resume || evenement.titre) };
    const agentZero = derniers.current.agents.find((a) => a.code === "admin");

    derniers.current.publier(evenement);

    // Le CEO n'est pas sur le plan : c'est l'Agent Zéro qui reçoit ou rend le fichier
    const acteur = de ?? (evenement.deNom === "CEO" ? agentZero : null);
    if (!acteur) return;
    // Ce trajet vient d'être montré par un message du chat : on ne le rejoue pas une deuxième fois
    if (vers && derniers.current.dejaMontre(acteur, vers)) return;

    const ids = [acteur.id, vers?.id].filter(Boolean);
    reserver(ids);
    await Promise.all(ids.filter((id) => !estAuBureau(id)).map((id) => rentrer(id)));

    if (vers && vers.id !== acteur.id) {
      await marcherVers(acteur.id, devant(vers.id));
      await dire(acteur.id, bulle, 2600);
      dire(vers.id, "Reçu, je regarde.", 1400);
      await attendre(500);
      // Il rentre pendant que l'échange suivant commence
      rentrer(acteur.id);
    } else {
      changerEtat(acteur.id, "travail");
      await dire(acteur.id, bulle, 3000);
      changerEtat(acteur.id, "repos");
    }

    liberer(ids);
  };

  // Joue la file un échange à la fois
  const lancerFile = async () => {
    if (enCours.current) return;
    enCours.current = true;
    while (file.current.length > 0) {
      const evenement = file.current.shift();
      setReplay((r) => (r ? { ...r, index: r.index + 1 } : r));
      await jouer(evenement);
      await derniers.current.deplacements.attendre(600);
    }
    enCours.current = false;
    setReplay(null);
  };

  const noter = (evenements) => {
    if (evenements.length > 0) dernierDate.current = evenements.at(-1).date;
  };

  // Premier chargement : on affiche les derniers échanges sans les rejouer
  useEffect(() => {
    let annule = false;

    api
      .get("/activite")
      .then(({ data }) => {
        if (annule) return;
        setHistorique(data);
        noter(data);
        data.slice(-DEJA_AFFICHES).forEach((e) => derniers.current.publier(e));
      })
      .catch(() => setErreur("Impossible de lire l'activité de l'agence."));

    const minuteur = setInterval(() => {
      const params = dernierDate.current ? { depuis: dernierDate.current } : {};
      api
        .get("/activite", { params })
        .then(({ data }) => {
          if (annule || data.length === 0) return;
          noter(data);
          setHistorique((h) => [...h, ...data]);
          file.current.push(...data);
          lancerFile();
        })
        .catch(() => {});
    }, RAFRAICHISSEMENT);

    return () => {
      annule = true;
      clearInterval(minuteur);
    };
  }, []);

  const rejouer = () => {
    if (historique.length === 0) return;
    viderEchanges();
    file.current = [...historique];
    setReplay({ index: 0, total: historique.length });
    lancerFile();
  };

  const arreter = () => {
    file.current = [];
  };

  return { historique, replay, erreur, rejouer, arreter };
}

export default useActiviteAgence;

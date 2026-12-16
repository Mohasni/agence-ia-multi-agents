import { useEffect, useRef, useState } from "react";
import api from "../api";
import { abreger } from "../config/echanges";

const RAFRAICHISSEMENT = 2500;
// Un trajet montré par le chat n'est pas rejoué par les fichiers pendant 30 minutes
const MEMOIRE_TRAJETS = 30 * 60 * 1000;

/**
 * Le chat avec les agents.
 * Le back fait suivre chaque message dans l'agence (Agent Zéro → manager → agent) en réveillant
 * les vrais agents Hermès l'un après l'autre. Ici on suit ce relais :
 * quand l'étape avance, le maillon précédent marche jusqu'au suivant pour lui porter le message.
 */
function useMessages(deplacements, departs) {
  const [conversations, setConversations] = useState({});
  const [erreurs, setErreurs] = useState({});
  const derniers = useRef(deplacements);
  const etapesVues = useRef({});
  const trajets = useRef(new Map());
  // Les animations du relais se jouent l'une après l'autre, dans l'ordre
  const suite = useRef(Promise.resolve());
  const ensuite = (animation) => {
    suite.current = suite.current.then(animation).catch(() => {});
  };

  useEffect(() => {
    derniers.current = deplacements;
  });

  const devant = (id) => ({ x: departs[id].x + 26, y: departs[id].y + 6 });

  const noterTrajet = (de, vers) => trajets.current.set(`${de.id}>${vers.id}`, Date.now());

  const dejaMontre = (de, vers) => {
    const quand = trajets.current.get(`${de.id}>${vers.id}`);
    return quand !== undefined && Date.now() - quand < MEMOIRE_TRAJETS;
  };

  // Le maillon qui a fini porte le message au suivant, puis le suivant se met au travail
  const animerPassage = async (message, de, vers) => {
    const { marcherVers, rentrer, dire, changerEtat, reserver, liberer, estAuBureau } = derniers.current;
    if (!departs[de.id] || !departs[vers.id]) return;
    noterTrajet(de, vers);
    reserver([de.id, vers.id]);
    await Promise.all([de.id, vers.id].filter((id) => !estAuBureau(id)).map((id) => rentrer(id)));
    changerEtat(de.id, "repos");
    await marcherVers(de.id, devant(vers.id));
    await dire(de.id, { fichier: "message du CEO", texte: abreger(`Pour ${message.agentNom} : ${message.texte}`) }, 2600);
    dire(vers.id, "Je m'en occupe.", 1400);
    await rentrer(de.id);
    liberer([de.id]);
    changerEtat(vers.id, "travail");
  };

  const animerDebut = (message) => {
    const { dire, changerEtat, reserver } = derniers.current;
    const agentZero = message.relais[0];
    if (!departs[agentZero.id]) return;
    reserver([agentZero.id]);
    changerEtat(agentZero.id, "travail");
    dire(agentZero.id, { fichier: "message du CEO", texte: abreger(message.texte) }, 2600);
  };

  const animerFin = (message) => {
    const { dire, changerEtat, liberer } = derniers.current;
    const dernier = message.relais[message.etape];
    if (!dernier || !departs[dernier.id]) return;
    changerEtat(dernier.id, "repos");
    liberer(message.relais.map((a) => a.id));
    if (message.statut === "REPONDU") {
      dire(dernier.id, { texte: abreger(message.reponse) }, 4000);
    } else {
      dire(dernier.id, "Je n'ai pas pu répondre…", 3000);
    }
  };

  // Compare l'étape reçue à celle déjà montrée, et anime ce qui s'est passé entre les deux
  const suivre = (message) => {
    const vue = etapesVues.current[message.id];
    if (vue === undefined) {
      if (message.statut !== "EN_COURS") {
        etapesVues.current[message.id] = "fini";
        return;
      }
      etapesVues.current[message.id] = message.etape;
      ensuite(() => animerDebut(message));
      for (let i = 0; i < message.etape; i++) ensuite(() => animerPassage(message, message.relais[i], message.relais[i + 1]));
      return;
    }
    if (vue === "fini") return;
    for (let i = vue; i < message.etape; i++) ensuite(() => animerPassage(message, message.relais[i], message.relais[i + 1]));
    etapesVues.current[message.id] = message.etape;
    if (message.statut !== "EN_COURS") {
      etapesVues.current[message.id] = "fini";
      ensuite(() => animerFin(message));
    }
  };

  const charger = async (agentId) => {
    const { data } = await api.get(`/agents/${agentId}/messages`);
    data.forEach(suivre);
    setConversations((prev) => ({ ...prev, [agentId]: data }));
    return data;
  };

  const ouvrir = (agentId) => {
    setErreurs((prev) => ({ ...prev, [agentId]: null }));
    charger(agentId).catch(() =>
      setErreurs((prev) => ({ ...prev, [agentId]: "Impossible de charger la discussion." })),
    );
  };

  const envoyer = async (agent, texte) => {
    setErreurs((prev) => ({ ...prev, [agent.id]: null }));
    try {
      const { data } = await api.post(`/agents/${agent.id}/messages`, { texte });
      suivre(data);
      setConversations((prev) => ({ ...prev, [agent.id]: [...(prev[agent.id] ?? []), data] }));
      return true;
    } catch (err) {
      setErreurs((prev) => ({
        ...prev,
        [agent.id]: err.response?.data?.message ?? err.response?.data?.texte ?? "L'API ne répond pas.",
      }));
      return false;
    }
  };

  // Tant qu'un relais est en cours, on suit son avancée, même si la fenêtre du chat est fermée
  const enCours = Object.entries(conversations)
    .filter(([, messages]) => messages.some((m) => m.statut === "EN_COURS"))
    .map(([agentId]) => agentId);
  const cleEnCours = enCours.join(",");

  useEffect(() => {
    if (!cleEnCours) return undefined;
    const minuteur = setInterval(() => {
      cleEnCours.split(",").forEach((agentId) => charger(agentId).catch(() => {}));
    }, RAFRAICHISSEMENT);
    return () => clearInterval(minuteur);
    // charger ne dépend que de refs et de setters
  }, [cleEnCours]);

  return { conversations, erreurs, ouvrir, envoyer, dejaMontre, enCours };
}

export default useMessages;

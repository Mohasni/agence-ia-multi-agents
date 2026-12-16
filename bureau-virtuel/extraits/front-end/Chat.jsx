import { MessageCircle, Send, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { dateCourte } from "../../config/format";
import Button from "../shared/Button";
import Cadre from "../shared/Cadre";
import { CHAMP } from "../shared/champ";

// Ce que fait chaque maillon pendant le relais
function etapeEnCours(message) {
  const maillon = message.relais[message.etape];
  const suivant = message.relais[message.etape + 1];
  if (!maillon) return "Ton message part…";
  if (suivant) return `${maillon.nom} lit ton message et le transmet à ${suivant.nom}…`;
  return `${maillon.nom} écrit sa réponse…`;
}

function Relais({ message }) {
  return (
    <ol className="mt-1.5 flex flex-wrap items-center gap-1 text-xs text-sourdine" aria-label="Chemin du message">
      <li>Toi</li>
      {message.relais.map((agent, i) => (
        <li key={agent.id} className="flex items-center gap-1">
          <span aria-hidden="true">→</span>
          <span
            className={
              message.statut === "EN_COURS" && i === message.etape
                ? "animate-pulsation font-semibold text-encre"
                : i <= message.etape || message.statut === "REPONDU"
                  ? "text-encre"
                  : ""
            }
          >
            {agent.nom}
          </span>
        </li>
      ))}
    </ol>
  );
}

/**
 * Discussion avec un agent. Chaque message passe par l'Agent Zéro, puis par le manager du pôle :
 * c'est le vrai agent Hermès qui répond, ce qui peut prendre quelques minutes.
 */
function Chat({ agent, messages = [], erreur, onEnvoyer, onFermer }) {
  const [texte, setTexte] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const fin = useRef(null);
  const occupe = messages.some((m) => m.statut === "EN_COURS");

  useEffect(() => {
    fin.current?.scrollIntoView({ block: "nearest" });
  }, [messages.length, messages.at(-1)?.statut]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!texte.trim() || envoi || occupe) return;
    setEnvoi(true);
    const ok = await onEnvoyer(agent, texte.trim());
    setEnvoi(false);
    if (ok) setTexte("");
  };

  return (
    <Cadre
      titre={`Discussion avec ${agent.nom}`}
      icone={<MessageCircle size={15} strokeWidth={2.5} />}
      corps="p-0"
      action={
        <button onClick={onFermer} aria-label="Fermer la discussion" className="text-surface/70 hover:text-surface">
          <X size={16} strokeWidth={3} />
        </button>
      }
    >
      <div className="max-h-[420px] space-y-3 overflow-y-auto px-4 py-3" aria-live="polite">
        {messages.length === 0 && (
          <p className="text-sm text-sourdine">
            Écris à {agent.nom}. Ton message passe par l'Agent Zéro
            {agent.manager || agent.code === "admin" ? "" : " puis par son manager"}, comme dans la vraie agence.
            La réponse peut prendre quelques minutes.
          </p>
        )}

        {messages.map((m) => (
          <div key={m.id} className="space-y-2">
            <div className="ml-8 border-[3px] border-trait bg-accent px-3 py-2 text-sm text-white">
              <p className="whitespace-pre-wrap">{m.texte}</p>
              <p className="mt-1 text-right font-pixel text-[11px] text-white/80">{dateCourte(m.dateCreation)}</p>
            </div>

            {m.statut === "EN_COURS" && (
              <div className="mr-8 border-[3px] border-dashed border-trait bg-surface-2 px-3 py-2 text-sm">
                <p className="font-medium">{etapeEnCours(m)}</p>
                <Relais message={m} />
              </div>
            )}

            {m.statut === "REPONDU" && (
              <div className="mr-8 border-[3px] border-trait bg-surface-2 px-3 py-2 text-sm">
                <p className="font-pixel text-[13px]" style={{ color: agent.poleCouleur }}>
                  {agent.nom}
                </p>
                <p className="mt-1 whitespace-pre-wrap">{m.reponse}</p>
                <Relais message={m} />
              </div>
            )}

            {m.statut === "ERREUR" && (
              <div className="mr-8 border-[3px] border-trait bg-surface-2 px-3 py-2 text-sm">
                <p className="font-medium text-accent">Le message n'est pas arrivé jusqu'au bout.</p>
                <p className="mt-1 text-xs text-sourdine">{m.erreur}</p>
              </div>
            )}
          </div>
        ))}
        <div ref={fin} />
      </div>

      <form onSubmit={handleSubmit} className="border-t-[3px] border-trait p-3">
        {erreur && <p className="mb-2 text-sm text-accent">{erreur}</p>}
        <label htmlFor="chat-texte" className="sr-only">
          Ton message à {agent.nom}
        </label>
        <textarea
          id="chat-texte"
          value={texte}
          onChange={(e) => setTexte(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) handleSubmit(e);
          }}
          rows={2}
          maxLength={2000}
          disabled={!agent.poleActif}
          placeholder={agent.poleActif ? `Écris à ${agent.nom}…` : "Ce pôle est en pause."}
          className={`${CHAMP} resize-none`}
        />
        <Button
          type="submit"
          icon={<Send size={15} strokeWidth={2.5} />}
          disabled={!texte.trim() || envoi || occupe || !agent.poleActif}
          className="mt-2 w-full"
        >
          {occupe ? "Réponse en route…" : "Envoyer"}
        </Button>
      </form>
    </Cadre>
  );
}

export default Chat;

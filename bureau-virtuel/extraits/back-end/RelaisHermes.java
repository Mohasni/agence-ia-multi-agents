package com.mohasni.bureau.backend.service.impl;

import com.mohasni.bureau.backend.entity.Agent;
import com.mohasni.bureau.backend.entity.Message;
import com.mohasni.bureau.backend.enums.MessageStatut;
import com.mohasni.bureau.backend.exception.HermesException;
import com.mohasni.bureau.backend.repository.AgentRepository;
import com.mohasni.bureau.backend.repository.MessageRepository;
import com.mohasni.bureau.backend.service.HermesClient;
import jakarta.annotation.PreDestroy;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;

/**
 * Fait suivre un message du CEO dans l'agence, comme le veut l'organisation :
 * Agent Zéro → manager du pôle → agent. Chaque maillon est un vrai agent Hermès, réveillé à son tour.
 * Les agents sont lancés l'un après l'autre (un seul relais à la fois), pour ne pas surcharger le serveur.
 */
@Slf4j
@Component
public class RelaisHermes {
    private static final String AGENT_ZERO = "admin";
    private static final int LONGUEUR_ERREUR = 500;
    private static final int LONGUEUR_REPONSE = 20000;

    // Pôle → dossier de l'espace de travail
    private static final Map<String, String> DOSSIERS = Map.of(
            "dg", "Admin",
            "p1", "1_Recherche",
            "p2", "2_Conception",
            "p3", "3_Design",
            "p4", "4_Developpement",
            "p5", "5_Cyber",
            "p6", "6_Deploiement",
            "p7", "7_Legal_RD",
            "p8", "8_Innovation_IA",
            "p9", "9_Commerce");

    private final HermesClient hermesClient;
    private final MessageRepository messageRepository;
    private final AgentRepository agentRepository;
    private final String espace;
    private final boolean synchrone;
    private final ExecutorService file = Executors.newSingleThreadExecutor();

    public RelaisHermes(HermesClient hermesClient, MessageRepository messageRepository,
                        AgentRepository agentRepository,
                        @Value("${app.espace-travail}") String espace,
                        @Value("${app.hermes.synchrone}") boolean synchrone) {
        this.hermesClient = hermesClient;
        this.messageRepository = messageRepository;
        this.agentRepository = agentRepository;
        this.espace = espace;
        this.synchrone = synchrone;
    }

    @PreDestroy
    void arreter() {
        file.shutdownNow();
    }

    /** Les maillons du relais : Agent Zéro, puis le manager du pôle, puis l'agent (sans doublon). */
    public List<Agent> relaisDe(Agent cible) {
        List<Agent> relais = new ArrayList<>();
        agentRepository.findByCode(AGENT_ZERO).ifPresent(relais::add);

        Agent manager = Boolean.TRUE.equals(cible.getManager())
                ? cible
                : agentRepository.findFirstByPoleIdAndManagerTrue(cible.getPole().getId()).orElse(cible);
        ajouter(relais, manager);
        ajouter(relais, cible);
        return relais;
    }

    private static void ajouter(List<Agent> relais, Agent agent) {
        if (relais.stream().noneMatch(a -> a.getId().equals(agent.getId()))) {
            relais.add(agent);
        }
    }

    public void lancer(UUID messageId) {
        if (synchrone) {
            relayer(messageId);
        } else {
            file.submit(() -> relayer(messageId));
        }
    }

    private void relayer(UUID messageId) {
        Message message = messageRepository.findById(messageId).orElse(null);
        if (message == null) {
            return;
        }
        List<Agent> relais = relaisDe(message.getAgent());

        try {
            for (int etape = 0; etape < relais.size(); etape++) {
                message.setEtape(etape);
                message = messageRepository.save(message);

                Agent maillon = relais.get(etape);
                String reponse = hermesClient.demander(maillon.getCode(), consigne(etape, relais, message));

                if (etape == relais.size() - 1) {
                    message.setReponse(LectureFichier.abreger(reponse, LONGUEUR_REPONSE));
                }
            }
            message.setStatut(MessageStatut.REPONDU);
        } catch (HermesException e) {
            log.warn("Relais interrompu : {}", e.getMessage());
            message.setStatut(MessageStatut.ERREUR);
            message.setErreur(LectureFichier.abreger(e.getMessage(), LONGUEUR_ERREUR));
        }
        message.setDateReponse(LocalDateTime.now());
        messageRepository.save(message);
    }

    /** Ce que chaque maillon reçoit. Le message du CEO est toujours recopié mot pour mot. */
    String consigne(int etape, List<Agent> relais, Message message) {
        Agent cible = relais.get(relais.size() - 1);
        Agent maillon = relais.get(etape);
        String dossier = espace + "/" + DOSSIERS.getOrDefault(cible.getPole().getCode(), "Admin");
        String texte = "« " + message.getTexte().trim() + " »";

        // Le CEO parle directement à l'Agent Zéro
        if (relais.size() == 1) {
            return "Message du CEO (Mohasni), envoyé depuis le bureau virtuel de l'agence :\n\n"
                    + texte + "\n\nRéponds-lui directement, en français simple et en quelques lignes.";
        }

        Agent suivant = etape + 1 < relais.size() ? relais.get(etape + 1) : null;

        if (etape == 0) {
            return "Le CEO (Mohasni) veut parler à " + cible.getNom() + " (" + cible.getRole() + ", "
                    + cible.getPole().getNom() + ") depuis le bureau virtuel.\nSon message, mot pour mot :\n\n"
                    + texte + "\n\nTransmets-le par la voie normale : dépose un ordre court dans " + dossier
                    + "/Inbox/ avec l'en-tête « De : Agent Zéro · Pour : " + suivant.getNom()
                    + " », sans faire le travail à sa place. Réponds-moi en une phrase.";
        }

        if (suivant != null) {
            return "L'Agent Zéro vient de déposer dans " + dossier + "/Inbox/ un message du CEO pour "
                    + cible.getNom() + ".\nLe message, mot pour mot :\n\n" + texte
                    + "\n\nTransmets-le à " + suivant.getNom() + " : dépose un brief court dans " + dossier
                    + "/Inbox/ avec l'en-tête « De : " + maillon.getNom() + " · Pour : " + suivant.getNom()
                    + " ». Réponds en une phrase.";
        }

        String chemin = relais.subList(0, etape).stream().map(Agent::getNom).collect(Collectors.joining(" puis "));
        return "Le CEO (Mohasni) t'écrit depuis le bureau virtuel. Son message t'a été transmis par " + chemin
                + ".\nLe message, mot pour mot :\n\n" + texte
                + "\n\nRéponds-lui directement, en français simple et en quelques lignes. Si tu produis un livrable, "
                + "dépose-le dans " + dossier + "/Outbox/ avec l'en-tête « De : " + maillon.getNom()
                + " · Pour : CEO ».";
    }
}

package com.mohasni.bureau.backend.service.impl;

import com.mohasni.bureau.backend.dto.response.AgentResponse;
import com.mohasni.bureau.backend.dto.response.EvenementResponse;
import com.mohasni.bureau.backend.enums.BoiteFichier;
import com.mohasni.bureau.backend.enums.SourceEchange;
import com.mohasni.bureau.backend.service.ActiviteService;
import com.mohasni.bureau.backend.service.AgentService;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

/**
 * Lit l'espace de travail réel de l'agence (dossiers Inbox / Outbox des pôles)
 * et transforme chaque fichier déposé par un agent en échange à afficher dans le bureau.
 *
 * Lecture seule : ce service n'écrit, ne déplace et ne lance jamais rien.
 */
@Slf4j
@Service
public class ActiviteServiceImpl implements ActiviteService {
    private static final String CEO = "CEO";
    private static final int OCTETS_LUS = 8192;
    private static final int PROFONDEUR_MAX = 4;
    private static final Set<String> EXTENSIONS = Set.of("md", "txt");
    private static final Set<String> DOSSIERS_IGNORES = Set.of("node_modules", ".git", "target", "dist", "build", "Outils");

    // Dossier de l'espace de travail → pôle de l'agence
    private static final Map<String, String> POLES_PAR_DOSSIER = Map.ofEntries(
            Map.entry("Admin", "dg"),
            Map.entry("1_Recherche", "p1"),
            Map.entry("2_Conception", "p2"),
            Map.entry("3_Design", "p3"),
            Map.entry("4_Developpement", "p4"),
            Map.entry("5_Cyber", "p5"),
            // Malgré son nom, ce dossier sert au pôle 8 (Ada)
            Map.entry("8_Cyber", "p8"),
            Map.entry("6_Deploiement", "p6"),
            Map.entry("7_Legal_RD", "p7"),
            Map.entry("8_Innovation_IA", "p8"),
            Map.entry("9_Commerce", "p9"));

    // Dossiers de travail personnels → agent
    private static final Map<String, String> AGENTS_PAR_DOSSIER = Map.of(
            "Workspace_Hugo", "modelisateuruml",
            "Workspace_Leo", "analystebesoins",
            "Workspace_Paul", "redacteurconception",
            "Turing_work", "chercheur");

    // Autres façons dont les agents écrivent le nom de l'Agent Zéro ou du CEO
    private static final List<String> NOMS_AGENT_ZERO = List.of("agent zero", "directeur general", "dg", "admin");
    private static final List<String> NOMS_CEO = List.of("ceo", "mohasni");

    private final AgentService agentService;
    private final Path espace;

    public ActiviteServiceImpl(AgentService agentService, @Value("${app.espace-travail}") String espaceTravail) {
        this.agentService = agentService;
        this.espace = Path.of(espaceTravail);
    }

    @Override
    public List<EvenementResponse> getActivite(LocalDateTime depuis) {
        if (!Files.isDirectory(espace)) {
            log.warn("Espace de travail introuvable : {}", espace);
            return List.of();
        }

        List<AgentResponse> agents = agentService.getAllAgents();
        List<EvenementResponse> evenements = new ArrayList<>();

        try (Stream<Path> fichiers = Files.walk(espace, PROFONDEUR_MAX)) {
            fichiers.filter(Files::isRegularFile)
                    .filter(this::estUnEchange)
                    .forEach(fichier -> lire(fichier, agents)
                            .filter(e -> depuis == null || e.getDate().isAfter(depuis))
                            .ifPresent(evenements::add));
        } catch (IOException e) {
            log.warn("Lecture de l'espace de travail impossible : {}", e.getMessage());
        }

        evenements.sort(Comparator.comparing(EvenementResponse::getDate).thenComparing(EvenementResponse::getChemin));
        return evenements;
    }

    private boolean estUnEchange(Path fichier) {
        String nom = fichier.getFileName().toString();
        int point = nom.lastIndexOf('.');
        if (point < 0 || !EXTENSIONS.contains(nom.substring(point + 1).toLowerCase())) {
            return false;
        }
        Path relatif = espace.relativize(fichier);
        for (Path partie : relatif) {
            if (DOSSIERS_IGNORES.contains(partie.toString())) {
                return false;
            }
        }
        // Un .txt n'est retenu que s'il a été déposé dans une boîte (les autres sont des brouillons de prompts)
        return nom.endsWith(".md") || boite(relatif) != BoiteFichier.TRAVAIL;
    }

    private Optional<EvenementResponse> lire(Path fichier, List<AgentResponse> agents) {
        Path relatif = espace.relativize(fichier);
        String contenu;
        LocalDateTime date;
        try {
            contenu = debut(fichier);
            date = LocalDateTime.ofInstant(
                    Files.readAttributes(fichier, BasicFileAttributes.class).lastModifiedTime().toInstant(),
                    ZoneId.systemDefault());
        } catch (IOException e) {
            return Optional.empty();
        }

        BoiteFichier boite = boite(relatif);
        String poleCode = POLES_PAR_DOSSIER.get(relatif.getName(0).toString());
        String nomFichier = fichier.getFileName().toString();

        EvenementResponse evenement = new EvenementResponse();
        evenement.setId(UUID.nameUUIDFromBytes((relatif + "@" + date).getBytes(StandardCharsets.UTF_8)).toString());
        evenement.setFichier(nomFichier);
        evenement.setChemin(relatif.toString());
        evenement.setTitre(LectureFichier.titre(contenu).orElse(nomFichier));
        evenement.setResume(LectureFichier.resume(contenu).orElse(""));
        evenement.setBoite(boite);
        evenement.setPoleCode(poleCode);
        evenement.setDate(date);

        // 1. Ce que dit l'en-tête du fichier
        Optional<String> de = LectureFichier.champ(contenu, LectureFichier.LIBELLES_EXPEDITEUR);
        Optional<String> vers = LectureFichier.champ(contenu, LectureFichier.LIBELLES_DESTINATAIRE);
        if (de.isPresent() || vers.isPresent()) {
            evenement.setSource(SourceEchange.ENTETE);
            de.ifPresent(texte -> poser(texte, agents, poleCode, evenement, true));
            vers.ifPresent(texte -> poser(texte, agents, poleCode, evenement, false));
        }

        // 2. Ce que le dossier permet de déduire, si l'en-tête ne suffit pas
        if (evenement.getDeNom() == null || (evenement.getVersNom() == null && boite != BoiteFichier.TRAVAIL)) {
            deduireDuDossier(relatif, boite, poleCode, agents, evenement);
        }

        // Un fichier sans auteur connu ne peut pas être montré dans le bureau
        if (evenement.getDeNom() == null) {
            return Optional.empty();
        }
        // Un agent qui s'écrit à lui-même travaille simplement à son bureau
        if (evenement.getDe() != null && evenement.getVers() != null
                && evenement.getDe().getId().equals(evenement.getVers().getId())) {
            evenement.setVers(null);
            evenement.setVersNom(null);
        }
        return Optional.of(evenement);
    }

    /**
     * Règle de l'agence quand l'en-tête est muet :
     * Admin/Inbox = le CEO écrit à l'Agent Zéro ; Inbox d'un pôle = l'Agent Zéro écrit au manager ;
     * Outbox d'un pôle = le manager rend son travail à l'Agent Zéro ; dossier personnel = l'agent travaille.
     */
    private void deduireDuDossier(Path relatif, BoiteFichier boite, String poleCode,
                                  List<AgentResponse> agents, EvenementResponse evenement) {
        Optional<AgentResponse> agentZero = parCode(agents, "admin");
        Optional<AgentResponse> manager = managerDe(agents, poleCode);
        Optional<AgentResponse> proprietaire = proprietaire(relatif, agents);

        if (evenement.getSource() == null) {
            evenement.setSource(SourceEchange.DOSSIER);
        }

        if ("dg".equals(poleCode) && boite == BoiteFichier.INBOX) {
            remplir(evenement, null, CEO, agentZero);
        } else if (boite == BoiteFichier.INBOX) {
            remplir(evenement, agentZero, null, manager);
        } else if (boite == BoiteFichier.OUTBOX) {
            remplir(evenement, proprietaire.or(() -> manager), null, agentZero);
        } else {
            remplir(evenement, proprietaire.or(() -> manager), null, Optional.empty());
        }
    }

    private void remplir(EvenementResponse evenement, Optional<AgentResponse> de, String deNom,
                         Optional<AgentResponse> vers) {
        if (evenement.getDeNom() == null) {
            if (de != null && de.isPresent()) {
                evenement.setDe(de.get());
                evenement.setDeNom(de.get().getNom());
            } else if (deNom != null) {
                evenement.setDeNom(deNom);
            }
        }
        if (evenement.getVersNom() == null && evenement.getBoite() != BoiteFichier.TRAVAIL) {
            vers.ifPresent(agent -> {
                evenement.setVers(agent);
                evenement.setVersNom(agent.getNom());
            });
        }
    }

    private void poser(String texte, List<AgentResponse> agents, String poleCode,
                       EvenementResponse evenement, boolean expediteur) {
        Optional<AgentResponse> agent = reconnaitre(texte, agents, poleCode);
        String nom = agent.map(AgentResponse::getNom).orElse(estLeCeo(texte) ? CEO : null);
        if (nom == null) {
            return;
        }
        if (expediteur) {
            evenement.setDe(agent.orElse(null));
            evenement.setDeNom(nom);
        } else {
            evenement.setVers(agent.orElse(null));
            evenement.setVersNom(nom);
        }
    }

    /**
     * Retrouve l'agent cité dans un champ comme « Alex (Pôle 4, profil `leadtech`) » ou « Agent Zéro (DG) ».
     * Si plusieurs agents sont cités, c'est le premier qui compte.
     * Deux agents portent le prénom Harvey : on choisit celui du pôle du dossier, sinon le juriste.
     */
    static Optional<AgentResponse> reconnaitre(String texte, List<AgentResponse> agents, String poleCode) {
        String cherche = LectureFichier.normaliser(texte);
        AgentResponse trouve = null;
        int position = Integer.MAX_VALUE;

        for (AgentResponse agent : agents) {
            for (String nom : nomsPossibles(agent)) {
                int index = indexMot(cherche, nom);
                boolean meilleur = index >= 0 && (index < position
                        || (index == position && trouve != null && prefere(agent, trouve, poleCode)));
                if (meilleur) {
                    trouve = agent;
                    position = index;
                }
            }
        }
        return Optional.ofNullable(trouve);
    }

    private static boolean prefere(AgentResponse candidat, AgentResponse actuel, String poleCode) {
        if (candidat.getPoleCode().equals(poleCode) != actuel.getPoleCode().equals(poleCode)) {
            return candidat.getPoleCode().equals(poleCode);
        }
        return Boolean.TRUE.equals(candidat.getManager()) && !Boolean.TRUE.equals(actuel.getManager());
    }

    private static List<String> nomsPossibles(AgentResponse agent) {
        List<String> noms = new ArrayList<>();
        noms.add(LectureFichier.normaliser(agent.getNom()));
        // « Harvey SDR » s'écrit aussi « Harvey »
        noms.add(LectureFichier.normaliser(agent.getNom().split(" ")[0]));
        noms.add(LectureFichier.normaliser(agent.getCode()));
        if ("admin".equals(agent.getCode())) {
            noms.addAll(NOMS_AGENT_ZERO);
        }
        return noms;
    }

    private static int indexMot(String texte, String mot) {
        Matcher m = Pattern.compile("(?<![a-z0-9_])" + Pattern.quote(mot) + "(?![a-z0-9_])").matcher(texte);
        return m.find() ? m.start() : -1;
    }

    private static boolean estLeCeo(String texte) {
        String cherche = LectureFichier.normaliser(texte);
        return NOMS_CEO.stream().anyMatch(nom -> indexMot(cherche, nom) >= 0);
    }

    private static BoiteFichier boite(Path relatif) {
        for (Path partie : relatif) {
            String nom = partie.toString();
            if (nom.equalsIgnoreCase("Inbox")) {
                return BoiteFichier.INBOX;
            }
            if (nom.equalsIgnoreCase("Outbox")) {
                return BoiteFichier.OUTBOX;
            }
        }
        return BoiteFichier.TRAVAIL;
    }

    private Optional<AgentResponse> proprietaire(Path relatif, List<AgentResponse> agents) {
        for (Path partie : relatif) {
            String code = AGENTS_PAR_DOSSIER.get(partie.toString());
            if (code != null) {
                return parCode(agents, code);
            }
        }
        return Optional.empty();
    }

    private static Optional<AgentResponse> parCode(List<AgentResponse> agents, String code) {
        return agents.stream().filter(a -> a.getCode().equals(code)).findFirst();
    }

    private static Optional<AgentResponse> managerDe(List<AgentResponse> agents, String poleCode) {
        return agents.stream()
                .filter(a -> a.getPoleCode().equals(poleCode) && Boolean.TRUE.equals(a.getManager()))
                .findFirst();
    }

    private static String debut(Path fichier) throws IOException {
        try (InputStream in = Files.newInputStream(fichier)) {
            byte[] octets = in.readNBytes(OCTETS_LUS);
            return new String(octets, StandardCharsets.UTF_8);
        }
    }
}

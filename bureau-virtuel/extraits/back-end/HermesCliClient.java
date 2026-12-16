package com.mohasni.bureau.backend.service.impl;

import com.mohasni.bureau.backend.exception.HermesException;
import com.mohasni.bureau.backend.service.HermesClient;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.File;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

/**
 * Lance un agent comme on le fait à la main : hermes --profile <agent> chat.
 * La consigne passe par l'entrée standard (--query-file -) : aucun texte n'est interprété par un shell.
 * Le mode -Q (quiet) ne renvoie que la réponse finale de l'agent.
 */
@Slf4j
@Component
public class HermesCliClient implements HermesClient {
    private static final int LONGUEUR_ERREUR = 300;

    private final List<String> commande;
    private final long delaiMinutes;
    // Hermès refuse de démarrer si son dossier de départ n'est pas accessible à l'utilisateur de l'agence
    private final File dossier;

    public HermesCliClient(@Value("${app.hermes.commande}") String commande,
                           @Value("${app.hermes.delai-minutes}") long delaiMinutes,
                           @Value("${app.hermes.dossier}") String dossier) {
        this.commande = Arrays.stream(commande.trim().split("\\s+")).toList();
        this.delaiMinutes = delaiMinutes;
        this.dossier = new File(dossier);
    }

    @Override
    public String demander(String profil, String consigne) {
        List<String> ligne = new ArrayList<>(commande);
        ligne.addAll(List.of("--profile", profil, "chat", "--query-file", "-", "-Q"));
        log.info("Hermès : réveil de l'agent {}", profil);

        Path erreurs = null;
        try {
            erreurs = Files.createTempFile("hermes-", ".log");
            Process process = new ProcessBuilder(ligne)
                    .directory(dossier)
                    .redirectError(erreurs.toFile())
                    .start();

            try (OutputStream entree = process.getOutputStream()) {
                entree.write(consigne.getBytes(StandardCharsets.UTF_8));
            }
            CompletableFuture<String> sortie = CompletableFuture.supplyAsync(() -> lire(process));

            if (!process.waitFor(delaiMinutes, TimeUnit.MINUTES)) {
                process.destroyForcibly();
                throw new HermesException(profil + " n'a pas répondu en " + delaiMinutes + " minutes");
            }
            String reponse = nettoyer(sortie.join());
            if (process.exitValue() != 0) {
                throw new HermesException(profil + " a échoué : " + dernieresLignes(erreurs, reponse));
            }
            if (reponse.isBlank()) {
                throw new HermesException(profil + " n'a rien répondu");
            }
            return reponse;
        } catch (IOException e) {
            throw new HermesException("Impossible de lancer Hermès : " + e.getMessage());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new HermesException("Relais interrompu");
        } finally {
            if (erreurs != null) {
                try {
                    Files.deleteIfExists(erreurs);
                } catch (IOException ignored) {
                    // fichier temporaire : tant pis
                }
            }
        }
    }

    private static String lire(Process process) {
        try {
            return new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            return "";
        }
    }

    /** Retire les couleurs du terminal et les lignes d'information de session ajoutées par Hermès. */
    static String nettoyer(String sortie) {
        List<String> lignes = new ArrayList<>(sortie.replaceAll("\u001B\\[[;\\d]*[A-Za-z]", "").lines().toList());
        while (!lignes.isEmpty()) {
            String derniere = lignes.get(lignes.size() - 1).trim().toLowerCase();
            if (derniere.isEmpty() || derniere.startsWith("session") || derniere.contains("--resume")) {
                lignes.remove(lignes.size() - 1);
            } else {
                break;
            }
        }
        return String.join("\n", lignes).trim();
    }

    private static String dernieresLignes(Path erreurs, String sortie) {
        String texte = sortie;
        try {
            String contenu = Files.readString(erreurs);
            if (!contenu.isBlank()) {
                texte = contenu;
            }
        } catch (IOException ignored) {
            // on garde la sortie standard
        }
        List<String> lignes = texte.replaceAll("\u001B\\[[;\\d]*[A-Za-z]", "").lines()
                .map(String::trim)
                .filter(l -> !l.isBlank())
                .toList();
        if (lignes.isEmpty()) {
            return "erreur inconnue";
        }
        String fin = String.join(" ", lignes.subList(Math.max(0, lignes.size() - 3), lignes.size()));
        return LectureFichier.abreger(fin, LONGUEUR_ERREUR);
    }
}

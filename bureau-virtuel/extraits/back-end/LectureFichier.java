package com.mohasni.bureau.backend.service.impl;

import java.text.Normalizer;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Lit le début d'un fichier Markdown d'un agent : titre, mini-résumé,
 * et les champs d'en-tête (« De : », « Pour : », « Auteur : », « Destinataire : »).
 */
final class LectureFichier {
    private static final int LONGUEUR_TITRE = 120;
    private static final int LONGUEUR_RESUME = 180;
    // L'en-tête se trouve dans les premières lignes : au-delà, c'est le contenu
    private static final int LIGNES_ENTETE = 15;

    static final String LIBELLES_EXPEDITEUR = "De|Émetteur|Emetteur|Auteur|From";
    static final String LIBELLES_DESTINATAIRE = "Pour|À|Destinataire|To";
    private static final Pattern TOUS_LES_LIBELLES = Pattern.compile(
            "(?<![\\p{L}])(" + LIBELLES_EXPEDITEUR + "|" + LIBELLES_DESTINATAIRE + "|Date|Priorité|Statut|OM|Pôle|Objet)\\s*:",
            Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);
    private static final Pattern METADONNEE = Pattern.compile("^\\*\\*[^*]{1,40}(\\*\\*\\s*:|:\\s*\\*\\*)");
    // « Exécutant : Elena » ou « Mission lue : OUI » : une fiche, pas une phrase
    private static final Pattern LIGNE_CLE_VALEUR = Pattern.compile("^[\\p{L}\\p{N} '’()/-]{1,30}\\s:\\s");

    private LectureFichier() {
    }

    static String normaliser(String texte) {
        return Normalizer.normalize(texte, Normalizer.Form.NFD)
                .replaceAll("\\p{M}", "")
                .toLowerCase();
    }

    /** Retire la mise en forme Markdown d'une ligne. */
    static String texteBrut(String ligne) {
        return ligne
                .replaceAll("!?\\[([^]]*)]\\([^)]*\\)", "$1")
                .replaceAll("[*`#>]", "")
                .replaceAll("(?<![\\p{L}\\p{N}])_+|_+(?![\\p{L}\\p{N}])", "")
                .replaceAll("\\s+", " ")
                .trim();
    }

    static String abreger(String texte, int max) {
        if (texte.length() <= max) {
            return texte;
        }
        String coupe = texte.substring(0, max - 1);
        int espace = coupe.lastIndexOf(' ');
        return (espace > max / 2 ? coupe.substring(0, espace) : coupe).trim() + "…";
    }

    static Optional<String> titre(String contenu) {
        return contenu.lines()
                .map(String::trim)
                .filter(ligne -> ligne.startsWith("#"))
                .findFirst()
                .map(LectureFichier::texteBrut)
                .filter(t -> !t.isBlank())
                .map(t -> abreger(t, LONGUEUR_TITRE));
    }

    /** Première phrase d'un vrai paragraphe (ni titre, ni tableau, ni en-tête, ni code). */
    static Optional<String> resume(String contenu) {
        boolean dansCode = false;
        String premierePuce = null;

        for (String brute : contenu.lines().toList()) {
            String ligne = brute.trim();
            if (ligne.startsWith("```")) {
                dansCode = !dansCode;
                continue;
            }
            if (dansCode || ligne.isEmpty() || ligne.startsWith("#") || ligne.startsWith("|")
                    || ligne.startsWith(">") || ligne.startsWith("---") || ligne.startsWith("<")
                    || METADONNEE.matcher(ligne).find()) {
                continue;
            }
            if (ligne.matches("^([-*+]|\\d+[.)])\\s+.*")) {
                if (premierePuce == null) {
                    premierePuce = texteBrut(ligne.replaceFirst("^([-*+]|\\d+[.)])\\s+", ""));
                }
                continue;
            }
            String texte = texteBrut(ligne);
            if (texte.length() >= 20 && !LIGNE_CLE_VALEUR.matcher(texte).find()) {
                return Optional.of(abreger(premierePhrase(texte), LONGUEUR_RESUME));
            }
        }
        return Optional.ofNullable(premierePuce)
                .filter(p -> !p.isBlank())
                .map(p -> abreger(premierePhrase(p), LONGUEUR_RESUME));
    }

    private static String premierePhrase(String texte) {
        Matcher fin = Pattern.compile("[.!?](\\s|$)").matcher(texte);
        return fin.find() && fin.end() >= 20 ? texte.substring(0, fin.end()).trim() : texte;
    }

    /**
     * Valeur d'un champ d'en-tête, par exemple « Agent Zéro (DG) » pour « **De :** Agent Zéro (DG) · **Pour :** Alex ».
     * La valeur s'arrête au champ suivant ou à la fin de la ligne.
     */
    static Optional<String> champ(String contenu, String libelles) {
        Pattern pattern = Pattern.compile("(?<![\\p{L}])(" + libelles + ")\\s*:",
                Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);

        return contenu.lines()
                .filter(l -> !l.isBlank())
                .limit(LIGNES_ENTETE)
                .map(l -> l.replace("*", ""))
                .map(ligne -> {
                    Matcher m = pattern.matcher(ligne);
                    if (!m.find()) {
                        return null;
                    }
                    String suite = ligne.substring(m.end());
                    Matcher prochain = TOUS_LES_LIBELLES.matcher(suite);
                    String valeur = prochain.find() ? suite.substring(0, prochain.start()) : suite;
                    return valeur.replaceAll("[·|]\\s*$", "").trim();
                })
                .filter(v -> v != null && !v.isBlank())
                .findFirst();
    }
}

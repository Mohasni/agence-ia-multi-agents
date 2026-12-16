#!/usr/bin/env python3
"""Surveillance quotidienne de la consommation de l'Agence Mohasni.

Sonne le coût quotidien (estimated_cost_usd, fallback actual_cost_usd)
par profil et par pôle sur les 7 derniers jours, en lisant les state.db
Hermes de chaque profil. Sortie texte stable (aucun timestamp volatile).

Attribution : coût d'une session attribué au jour de `last_seen`
(dernier enregistrement d'usage). Limite connue : une session étalée
sur plusieurs jours voit tout son coût attribué à son dernier jour.
"""
import glob
import os
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone

PROFILES_DIR = os.path.expanduser("~/.hermes/profiles")

# profil -> (pole, manager, agent)
POLE = {
    "managerrecherche":     ("P1 Recherche", "Victor", "Victor"),
    "dataminer":            ("P1 Recherche", "Victor", "Damon"),
    "sdr":                  ("P1 Recherche", "Victor", "Harvey SDR"),
    "chercheur":            ("P1 Recherche", "Victor", "Turing"),
    "productowner":         ("P2 Conception", "Sarah", "Sarah"),
    "analystebesoins":      ("P2 Conception", "Sarah", "Léo"),
    "redacteurconception":  ("P2 Conception", "Sarah", "Paul"),
    "modelisateuruml":      ("P2 Conception", "Sarah", "Hugo"),
    "directeurartistique":  ("P3 Design", "Elena", "Elena"),
    "designerui":           ("P3 Design", "Elena", "Maya"),
    "integrateurwireframe": ("P3 Design", "Elena", "Kael"),
    "leadtech":             ("P4 Dev", "Alex", "Alex"),
    "devbackend":           ("P4 Dev", "Alex", "Marcus"),
    "devfrontend":          ("P4 Dev", "Alex", "Milo"),
    "ciso":                 ("P5 Cyber", "Elliot", "Elliot"),
    "redteam":              ("P5 Cyber", "Elliot", "Dexter"),
    "blueteam":             ("P5 Cyber", "Elliot", "Athena"),
    "devops":               ("P6 Déploiement", "Linus", "Linus"),
    "juriste":              ("P7 Légal", "Harvey Juriste", "Harvey"),
    "ada":                  ("P8 Innovation", "Ada", "Ada"),
    "neo":                  ("P8 Innovation", "Neo", "Neo"),
    "trinity":              ("P8 Innovation", "Ada", "Trinity"),
    "clark":                ("P8 Innovation", "Ada", "Clark"),
    "admin":                ("Admin", "—", "Agent Zéro"),
}


def day_key(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def main():
    now = datetime.now(timezone.utc)
    days = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
    day_index = {d: i for i, d in enumerate(days)}

    # profil -> {jour -> cout}
    per_profil = defaultdict(lambda: defaultdict(float))
    total_day = defaultdict(float)
    db_count = 0

    for db in sorted(glob.glob(os.path.join(PROFILES_DIR, "*", "state.db"))):
        profil = os.path.basename(os.path.dirname(db))
        db_count += 1
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            cur = con.cursor()
            cur.execute(
                "SELECT estimated_cost_usd, actual_cost_usd, last_seen "
                "FROM session_model_usage"
            )
            for est, act, last_seen in cur.fetchall():
                if last_seen is None:
                    continue
                cost = act if (act and act > 0) else (est or 0.0)
                if cost <= 0:
                    continue
                d = day_key(last_seen)
                if d not in day_index:
                    continue
                per_profil[profil][d] += cost
                total_day[d] += cost
            con.close()
        except Exception as e:
            print(f"[WARN] {profil}: {e}")

    # --- Rapport ---
    lines = []
    lines.append("== CONSOMMATION AGENCE MOHASNI ==")
    lines.append(f"Bases lues: {db_count} | Fenêtre: 7 jours | Seuil: 0,50 $/jour")
    lines.append("")

    # Total par jour
    lines.append("-- TOTAL QUOTIDIEN --")
    for d in days:
        c = total_day.get(d, 0.0)
        flag = "  <-- DÉPASSEMENT" if c > 0.50 else ""
        lines.append(f"{d}: {c:.3f} ${flag}")
    lines.append("")

    # Cumul 7j
    cumul = sum(total_day.values())
    lines.append(f"-- CUMUL 7 JOURS -- {cumul:.3f} $ (moyenne {cumul/7:.3f} $/jour)")
    lines.append("")

    # Par pôle (sur la fenêtre)
    pole_tot = defaultdict(float)
    for profil, dmap in per_profil.items():
        pole, mgr, agent = POLE.get(profil, ("? (inconnu)", "?", profil))
        pole_tot[(pole, mgr)] += sum(dmap.values())

    lines.append("-- PAR PÔLE (7 jours) --")
    for (pole, mgr), c in sorted(pole_tot.items(), key=lambda x: -x[1]):
        lines.append(f"{pole:15s} ({mgr:15s}): {c:.3f} $")
    lines.append("")

    # Top 5 profils
    prof_tot = {p: sum(m.values()) for p, m in per_profil.items()}
    top = sorted(prof_tot.items(), key=lambda x: -x[1])[:5]
    lines.append("-- TOP 5 PROFILS (7 jours) --")
    for p, c in top:
        pole, mgr, agent = POLE.get(p, ("?", "?", p))
        lines.append(f"{agent:12s} [{p:22s}]: {c:.3f} $")
    lines.append("")

    # Alerte
    today = days[0]
    t = total_day.get(today, 0.0)
    if t > 0.50:
        lines.append(f"ALERTE: {today} = {t:.3f} $ (au-dessus de 0,50 $/jour)")
    else:
        lines.append(f"OK: {today} = {t:.3f} $ (sous 0,50 $/jour)")

    print("\n".join(lines))


if __name__ == "__main__":
    main()

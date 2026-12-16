#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tri_veille.py — Tri déterministe de la veille Trading Halal (Étape 2)
Pipeline de veille de l'agence

Lit un run brut de $VEILLE_DIR/brut/ (le plus récent par défaut,
ou un dossier passé en argument) et produit $VEILLE_DIR/veille_YYYY-MM-DD.md.

100 % déterministe : zéro LLM, zéro réseau, zéro synthèse.
Dry-run strict : lecture seule du brut, écriture uniquement dans $VEILLE_DIR/.
Conforme à SPEC_Tri_Deterministe_Veille_2026-08-20 (pipeline §3, pièges §2.1, format §6).

Limite du match titre-seul (assumée) : la classification (et le filtre) matchent
le TITRE uniquement — le <content> Atom est du HTML bruité/tronqué et n'est pas lu.
Conséquence : un item dont la pertinence ne vit que dans le corps est ignoré
(baisse de rappel, hausse de précision, reproductibilité, zéro LLM).
"""

import json
import os
import re
import sys
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

VEILLE_DIR = os.environ.get("VEILLE_DIR", os.path.expanduser("~/veille"))
BRUT_DIR = os.path.join(VEILLE_DIR, "brut")
ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}

# ---------------------------------------------------------------------------
# Allowlist 14 actifs (INCHANGÉE) — symbole -> (id CoinGecko, nom)  [SPEC §2]
# ---------------------------------------------------------------------------
ALLOWLIST = {
    "BTC":  ("bitcoin", "Bitcoin"),
    "ETH":  ("ethereum", "Ethereum"),
    "SOL":  ("solana", "Solana"),
    "BNB":  ("binancecoin", "BNB"),
    "ADA":  ("cardano", "Cardano"),
    "DOT":  ("polkadot", "Polkadot"),
    "AVAX": ("avalanche-2", "Avalanche"),
    "LINK": ("chainlink", "Chainlink"),
    "NEAR": ("near", "NEAR Protocol"),
    "ATOM": ("cosmos", "Cosmos"),
    "ALGO": ("algorand", "Algorand"),
    "XRP":  ("ripple", "XRP"),
    "XLM":  ("stellar", "Stellar"),
    "LTC":  ("litecoin", "Litecoin"),
}

# Noms complets (substring insensible à la casse)  [SPEC §2.1]
FULL_NAMES = [
    "bitcoin", "ethereum", "solana", "cardano", "polkadot",
    "avalanche", "chainlink", "cosmos", "algorand", "ripple",
    "stellar", "litecoin", "binance", "near protocol",
]

# Tickers (word-boundary, insensible à la casse)  [SPEC §2.1]
TICKERS = list(ALLOWLIST.keys())

# Tokens macro du filtre de pertinence  [SPEC §5.1]
MACRO_WB = ["etf", "ftx", "ban"]          # acronymes/mots -> word-boundary ci
MACRO_SEC = "SEC"                         # word-boundary, casse MAJUSCULE (case-sensible)
MACRO_SUB = [                             # substring ci
    "halving", "halvening", "regulation", "regulator", "regulatory",
    "stablecoin", "stable coin", "insolvency", "insolvent", "bankruptcy",
    "bankrupt", "depeg", "de-peg", "banned", "banning", "bans",
    "islamic finance", "islamic", "mufti", "scholar", "shariah", "sharia",
    "halal", "haram", "fatwa", "zoya",
]

# ---------------------------------------------------------------------------
# Classification mots-clés -> section  [SPEC §5.2]
# mode "sub" = substring ci ; mode "wb" = word-boundary ci ; mode "cs" = word-boundary case-sensible.
# Limite assumée [SPEC §9.7] : la classification matche le TITRE uniquement (le <content> Atom n'est pas lu).
# ---------------------------------------------------------------------------
SECTION1_GROUPS = [
    ("DELISTING", [
        ("delist", "sub"), ("delisted", "sub"), ("delisting", "sub"),
        ("pair removed", "sub"), ("trading pair removed", "sub"),
        ("removes", "sub"), ("removing", "sub"), ("removal", "sub"),
        ("suspend", "sub"), ("suspended", "sub"), ("halt", "sub"),
        ("halted", "sub"), ("freeze", "sub"), ("freezing", "sub"), ("frozen", "sub"),
    ]),
    ("EXPLOIT", [
        ("exploit", "sub"), ("exploited", "sub"), ("hack", "sub"),
        ("hacked", "sub"), ("hacking", "sub"), ("breach", "sub"),
        ("drain", "sub"), ("drained", "sub"), ("rug pull", "sub"),
        ("rugpull", "sub"), ("theft", "sub"), ("stolen", "sub"),
        ("vulnerability", "sub"), ("vulnerable", "sub"), ("compromise", "sub"),
        ("security advisory", "sub"), ("flash loan", "sub"),
    ]),
    ("RÉGULATION", [
        ("ban", "wb"), ("banned", "sub"), ("banning", "sub"), ("bans", "sub"),
        ("prohibit", "sub"), ("prohibited", "sub"), ("illegal", "sub"),
        ("regulation", "sub"), ("regulator", "sub"), ("regulatory", "sub"),
        ("seizure", "sub"), ("seized", "sub"), ("sanction", "sub"), ("sanctioned", "sub"),
        ("SEC", "cs"), ("MiCA", "cs"), ("MICA", "cs"),
    ]),
    ("SOLVABILITÉ", [
        ("depeg", "sub"), ("de-peg", "sub"), ("insolvency", "sub"),
        ("insolvent", "sub"), ("bankruptcy", "sub"), ("bankrupt", "sub"),
        ("collapse", "sub"), ("liquidation cascade", "sub"), ("bank run", "sub"),
        ("ftx", "wb"),
    ]),
]

SECTION2 = [
    ("listing", "sub"), ("listed", "sub"), ("new listing", "sub"),
    ("spot listing", "sub"), ("roadmap", "sub"), ("new spot", "sub"),
    ("trading pair", "sub"), ("etf", "wb"), ("halving", "sub"),
    ("halvening", "sub"), ("upgrade", "sub"), ("hard fork", "sub"),
    ("fork", "sub"), ("mainnet", "sub"), ("layer 2", "sub"),
    ("layer2", "sub"), ("l2", "wb"), ("merge", "sub"), ("airdrop", "sub"),
    ("token burn", "sub"), ("burn", "sub"), ("staking", "sub"), ("testnet", "sub"),
]

SECTION3 = [
    ("shariah", "sub"), ("sharia", "sub"), ("sharia compliance", "sub"),
    ("halal", "sub"), ("haram", "sub"), ("fatwa", "sub"),
    ("islamic finance", "sub"), ("islamic", "sub"), ("mufti", "sub"),
    ("scholar", "sub"), ("zoya", "sub"), ("shariah screening", "sub"),
    ("shariah compliant", "sub"), ("sharia compliant", "sub"),
]

SECTION4 = [
    ("volume", "sub"), ("liquidity", "sub"), ("market depth", "sub"),
    ("depth", "sub"), ("volatility", "sub"), ("volatile", "sub"),
    ("spike", "sub"), ("crash", "sub"), ("correction", "sub"),
    ("rally", "sub"), ("bull", "sub"), ("bear", "sub"),
    ("all-time high", "sub"), ("ath", "wb"), ("market cap", "sub"),
    ("dominance", "sub"), ("price action", "sub"), ("support", "sub"),
    ("resistance", "sub"), ("dump", "sub"), ("pump", "sub"),
    ("buy the dip", "sub"), ("whale", "sub"), ("order book", "sub"),
    ("spread", "sub"),
]


def match_token(title, token, mode):
    """True si le titre contient le token. mode 'wb' = word-boundary ci, 'sub' = substring ci, 'cs' = word-boundary case-sensible."""
    if mode == "wb":
        return re.search(r"\b" + re.escape(token) + r"\b", title, re.IGNORECASE) is not None
    if mode == "cs":
        return re.search(r"\b" + re.escape(token) + r"\b", title) is not None
    return token.lower() in title.lower()


def is_relevant(title):
    """Filtre de pertinence [SPEC §5.1] : allowlist OU macro -> gardé, sinon jeté."""
    tl = title.lower()
    # nom complet (substring)
    for fn in FULL_NAMES:
        if fn in tl:
            return True
    # ticker (word-boundary ci)
    for tk in TICKERS:
        if re.search(r"\b" + re.escape(tk) + r"\b", title, re.IGNORECASE):
            return True
    # macro acronymes (word-boundary ci)
    for m in MACRO_WB:
        if re.search(r"\b" + re.escape(m) + r"\b", title, re.IGNORECASE):
            return True
    # SEC et MiCA/MICA (word-boundary, casse exacte) — jamais « mica » minuscule
    if re.search(r"\bSEC\b", title):
        return True
    if re.search(r"\bMiCA\b", title) or re.search(r"\bMICA\b", title):
        return True
    # macro substring
    for m in MACRO_SUB:
        if m in tl:
            return True
    return False


def classify(title):
    """Retourne (section, tag). Premier match gagne, priorité 1 -> 2 -> 3 -> 4. [SPEC §5.2]"""
    for group, tokens in SECTION1_GROUPS:
        for token, mode in tokens:
            if match_token(title, token, mode):
                return 1, group
    for token, mode in SECTION2:
        if match_token(title, token, mode):
            return 2, None
    for token, mode in SECTION3:
        if match_token(title, token, mode):
            return 3, None
    for token, mode in SECTION4:
        if match_token(title, token, mode):
            return 4, None
    # fallback -> section 4 (mention nominative de marché) [SPEC §5.2]
    return 4, None


def parse_iso(s):
    """Parse une date ISO 8601 ; None si absente/imparseable."""
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def normalize_url(url):
    """Clé de dédup URL [SPEC §5.3] : schéma+hôte minuscules, slash final retiré, utm_* retirés."""
    try:
        p = urlsplit(url)
        scheme = p.scheme.lower()
        netloc = p.netloc.lower()
        path = p.path
        if path.endswith("/"):
            path = path[:-1]
        query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_")]
        return urlunsplit((scheme, netloc, path, urlencode(query), ""))
    except Exception:
        return url


def locate_recent_run():
    """Retourne le dossier du run brut le plus récent (max timestamp meta.json). [SPEC §3.1]"""
    best, best_ts = None, ""
    for date_dir in sorted(os.listdir(BRUT_DIR)):
        dp = os.path.join(BRUT_DIR, date_dir)
        if not os.path.isdir(dp):
            continue
        for hhmm in sorted(os.listdir(dp)):
            rp = os.path.join(dp, hhmm)
            meta_path = os.path.join(rp, "meta.json")
            if not os.path.isdir(rp) or not os.path.exists(meta_path):
                continue
            try:
                with open(meta_path) as f:
                    ts = json.load(f).get("timestamp", "")
            except Exception:
                ts = ""
            if ts > best_ts:
                best_ts, best = ts, rp
    return best


def main():
    run_dir = sys.argv[1] if len(sys.argv) > 1 else locate_recent_run()
    if not run_dir or not os.path.isdir(run_dir):
        print(f"Erreur : run brut introuvable ({run_dir})", file=sys.stderr)
        sys.exit(1)

    # --- Étape 2 : charger meta + fichiers présents ---------------------------------
    meta_path = os.path.join(run_dir, "meta.json")
    meta = {}
    if os.path.exists(meta_path):
        with open(meta_path) as f:
            meta = json.load(f)
    timestamp = meta.get("timestamp", "")
    date = timestamp[:10] if timestamp else os.path.basename(os.path.dirname(run_dir))
    if not date:
        date = datetime.now().strftime("%Y-%m-%d")

    prix = {}
    prix_path = os.path.join(run_dir, "coingecko-prix.json")
    if os.path.exists(prix_path):
        with open(prix_path) as f:
            prix = json.load(f)

    tend = {}
    tend_path = os.path.join(run_dir, "coingecko-tendances.json")
    if os.path.exists(tend_path):
        with open(tend_path) as f:
            tend = json.load(f)

    items = []

    # --- Étape 3 : tendances CoinGecko allowlistées -> section 4 [SPEC §4.2] ---------
    for c in tend.get("coins", []):
        item = c.get("item", {})
        sym = item.get("symbol")
        sym = (sym or "").strip().upper()
        if sym in ALLOWLIST:
            slug = item.get("slug") or ALLOWLIST[sym][0]
            name = item.get("name") or sym
            items.append({
                "title": name,
                "source": "CoinGecko trending",
                "url": f"https://www.coingecko.com/en/coins/{slug}",
                "date": timestamp,
                "section": 4,
                "tag": None,
            })

    # --- Étape 3 : posts Reddit (4 XML Atom) [SPEC §4.3] -----------------------------
    for fn in sorted(os.listdir(run_dir)):
        if not (fn.startswith("reddit-") and fn.endswith(".xml")):
            continue
        fp = os.path.join(run_dir, fn)
        try:
            import xml.etree.ElementTree as ET
            tree = ET.parse(fp)
            root = tree.getroot()
        except Exception:
            continue
        for e in root.findall("a:entry", ATOM_NS):
            title = (e.findtext("a:title", default="", namespaces=ATOM_NS) or "").strip()
            if not title:
                continue
            updated = e.findtext("a:updated", default=None, namespaces=ATOM_NS)
            published = e.findtext("a:published", default=None, namespaces=ATOM_NS)
            entry_date = updated or published

            # url canonique du post : link rel=alternate sinon premier link href
            url = None
            for link in e.findall("a:link", ATOM_NS):
                href = link.get("href")
                if not href:
                    continue
                if link.get("rel") == "alternate":
                    url = href
                    break
                if url is None:
                    url = href
            if not url:
                continue

            # source : r/<category@label> sinon r/<category@term>
            source = None
            cat = e.find("a:category", ATOM_NS)
            if cat is not None:
                label = cat.get("label")
                term = cat.get("term")
                if label:
                    source = label
                elif term:
                    source = f"r/{term}"
            if not source:
                continue

            # --- Étape 4 : filtre de pertinence [SPEC §5.1] --------------------------
            if not is_relevant(title):
                continue

            # --- Étape 5 : classification [SPEC §5.2] ---------------------------------
            section, tag = classify(title)
            items.append({
                "title": title,
                "source": source,
                "url": url,
                "date": entry_date,
                "section": section,
                "tag": tag,
            })

    # --- Étape 6 : déduplication par URL normalisée [SPEC §5.3] ----------------------
    seen = set()
    deduped = []
    for it in items:
        key = normalize_url(it["url"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(it)

    # --- Étape 7 : tri [SPEC §5.4] ---------------------------------------------------
    buckets = {1: [], 2: [], 3: [], 4: []}
    for it in deduped:
        buckets[it["section"]].append(it)
    for sec in buckets:
        dated = sorted(
            [i for i in buckets[sec] if parse_iso(i["date"]) is not None],
            key=lambda i: parse_iso(i["date"]),
            reverse=True,
        )
        undated = [i for i in buckets[sec] if parse_iso(i["date"]) is None]
        buckets[sec] = dated + undated

    # --- Étape 8 : cap 30 items (priorité 1 -> 4, la section 4 perd en dernier) [§5.5]
    ordered = []
    for sec in (1, 2, 3, 4):
        ordered.extend(buckets[sec])
    ordered = ordered[:30]
    final = {1: [], 2: [], 3: [], 4: []}
    for it in ordered:
        final[it["section"]].append(it)

    # --- Étape 9 : formatage [SPEC §6] ----------------------------------------------
    out = []
    out.append(f"# Veille Trading — {date}")
    out.append(f"Horodatage collecte : {timestamp} | Sources : Reddit + CoinGecko")
    out.append("")

    # Section 1
    out.append("## 1. Alertes allowlist (à traiter en priorité)")
    for it in final[1]:
        tag = f"[{it['tag']}] " if it.get("tag") else ""
        out.append(f"- {tag}{it['title']} — {it['source']} — {it['url']}")
    out.append("")

    # Section 2
    out.append("## 2. Listings / upgrades / catalyseurs")
    for it in final[2]:
        out.append(f"- {it['title']} — {it['source']} — {it['url']}")
    out.append("")

    # Section 3
    out.append("## 3. Conformité Shariah")
    for it in final[3]:
        out.append(f"- {it['title']} — {it['source']} — {it['url']}")
    out.append("")

    # Section 4 (tableau prix structurel + items marché)
    out.append("## 4. Marché / tendances / liquidité")
    out.append("**Prix spot (CoinGecko, 14 actifs allowlistés) :**")
    for sym in sorted(ALLOWLIST.keys()):
        cg_id = ALLOWLIST[sym][0]
        entry = prix.get(cg_id)
        if not entry or entry.get("usd") is None:
            out.append(f"- {sym} — n/d")
        else:
            usd = f"{entry['usd']:.2f}"
            chg = entry.get("usd_24h_change")
            chg_s = f"{chg:+.2f}" if chg is not None else "n/d"
            out.append(f"- {sym} — {usd} USD — {chg_s} % (24h)")
    for it in final[4]:
        out.append(f"- {it['title']} — {it['source']} — {it['url']}")
    out.append("")

    # Section 5 (fichiers réellement présents, depuis meta.json)
    out.append("## 5. Brut (liens vers les fichiers de la veille)")
    sources = meta.get("sources", {})
    present = []
    for key in sources:
        spath = sources[key].get("path") if isinstance(sources[key], dict) else None
        if not spath:
            continue
        if os.path.exists(spath):
            present.append((os.path.basename(spath), spath))
    # complément : fichiers présents sur disque non listés dans meta (sécurité)
    if not present:
        for fn in sorted(os.listdir(run_dir)):
            fp = os.path.join(run_dir, fn)
            if os.path.isfile(fp):
                present.append((fn, fp))
    for label, spath in present:
        out.append(f"- {label} : {spath}")

    out_path = os.path.join(VEILLE_DIR, f"veille_{date}.md")
    with open(out_path, "w") as f:
        f.write("\n".join(out) + "\n")

    counts = {s: len(final[s]) for s in (1, 2, 3, 4)}
    print(f"OK — {out_path}")
    print(f"items (hors tableau prix) : S1={counts[1]} S2={counts[2]} S3={counts[3]} S4={counts[4]} "
          f"total={sum(counts.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

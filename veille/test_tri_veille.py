#!/usr/bin/env python3
# Test de non-régression — tri_veille.py (13 titres représentatifs)
import importlib.util, pathlib, sys

spec = importlib.util.spec_from_file_location("tri_veille", pathlib.Path(__file__).with_name("tri_veille.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

CASES = [
    ("Binance removes BTC trading pair",              "gardé", 1, "DELISTING"),
    ("Binance removes trading pair for XRP",          "gardé", 1, "DELISTING"),
    ("SEC sues Binance over securities",              "gardé", 1, "RÉGULATION"),
    ("EU passes MiCA regulation",                     "gardé", 1, "RÉGULATION"),
    ("India bans crypto exchanges",                   "gardé", 1, "RÉGULATION"),
    ("China banning crypto mining",                   "gardé", 1, "RÉGULATION"),
    ("FTX contagion spreads",                         "gardé", 1, "SOLVABILITÉ"),
    ("USDT depeg panic",                              "gardé", 1, "SOLVABILITÉ"),
    ("Coinbase rival goes bankrupt",                  "gardé", 1, "SOLVABILITÉ"),
    ("Ethereum ETF approved",                         "gardé", 2, None),
    ("BTC price rally continues",                     "gardé", 4, None),
    ("Islamic scholar issues fatwa on crypto",        "gardé", 3, None),
    ("My formica table is nice",                      "jeté", None, None),
]

fails = 0
for title, exp_filtre, exp_sec, exp_tag in CASES:
    rel = m.is_relevant(title)
    filt = "gardé" if rel else "jeté"
    if rel:
        sec, tag = m.classify(title)
    else:
        sec, tag = None, None

    ok_filtre = (filt == exp_filtre)
    ok_sec = (sec == exp_sec)
    ok_tag = (exp_tag is None) or (tag == exp_tag)
    ok = ok_filtre and ok_sec and ok_tag

    if not ok:
        fails += 1

    status = "GREEN" if ok else "FAIL"
    detail = f"filtre={filt}(attendu {exp_filtre}) sec={sec}(attendu {exp_sec}) tag={tag}(attendu {exp_tag})"
    print(f"[{status}] {title!r} -> {detail}")

print()
print(f"RESULTAT: {len(CASES)-fails}/{len(CASES)} GREEN, {fails} FAIL")
sys.exit(1 if fails else 0)

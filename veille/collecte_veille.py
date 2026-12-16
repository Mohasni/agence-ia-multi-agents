#!/usr/bin/env python3
"""Collecte brute veille crypto — CoinGecko + Reddit RSS -> $VEILLE_DIR/brut/
Zéro token : collecte et stocke les données brutes, sans traitement LLM.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = os.path.join(os.environ.get("VEILLE_DIR", os.path.expanduser("~/veille")), "brut")
UA = "Mozilla/5.0 (compatible; veille-mohasni/0.1; +contact mohasni)"

# Allowlist Pôle 9 (14 actifs spot pur) -> identifiants CoinGecko
COINGECKO_IDS = {
    "BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin",
    "ADA": "cardano", "DOT": "polkadot", "AVAX": "avalanche-2", "LINK": "chainlink",
    "NEAR": "near", "ATOM": "cosmos", "ALGO": "algorand", "XRP": "ripple",
    "XLM": "stellar", "LTC": "litecoin",
}

SUBREDDITS = ["CryptoCurrency", "Bitcoin", "ethereum", "CryptoMarkets"]
# Reddit rate-limite fortement les IP datacenter : on espace les appels.
REDDIT_DELAY = int(os.environ.get("REDDIT_DELAY", "60"))


def http_get(url: str, retries: int = 2) -> bytes:
    last_err = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code == 429 and attempt < retries:
                time.sleep(30 * (attempt + 1))
                continue
            raise
    raise last_err


def main() -> int:
    now = datetime.now(timezone.utc)
    stamp_dir = now.strftime("%Y-%m-%d")
    stamp_run = now.strftime("%H%M")
    out = os.path.join(BASE, stamp_dir, stamp_run)
    os.makedirs(out, exist_ok=True)

    report = {"timestamp": now.isoformat(), "out": out, "sources": {}}

    # 1. CoinGecko — prix + variation 24h des 14 actifs
    try:
        ids = ",".join(COINGECKO_IDS.values())
        url = f"https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd&include_24hr_change=true"
        data = http_get(url)
        path = os.path.join(out, "coingecko-prix.json")
        with open(path, "wb") as f:
            f.write(data)
        report["sources"]["coingecko-prix"] = {"ok": True, "bytes": len(data), "path": path}
    except Exception as e:
        report["sources"]["coingecko-prix"] = {"ok": False, "error": str(e)}

    # 2. CoinGecko — tendances
    try:
        url = "https://api.coingecko.com/api/v3/search/trending"
        data = http_get(url)
        path = os.path.join(out, "coingecko-tendances.json")
        with open(path, "wb") as f:
            f.write(data)
        report["sources"]["coingecko-tendances"] = {"ok": True, "bytes": len(data), "path": path}
    except Exception as e:
        report["sources"]["coingecko-tendances"] = {"ok": False, "error": str(e)}

    # 3. Reddit RSS — derniers posts par subreddit (espacé)
    for i, sub in enumerate(SUBREDDITS):
        key = f"reddit-{sub}"
        if i > 0:
            time.sleep(REDDIT_DELAY)
        try:
            url = f"https://www.reddit.com/r/{sub}/.rss"
            data = http_get(url)
            path = os.path.join(out, f"{key}.xml")
            with open(path, "wb") as f:
                f.write(data)
            report["sources"][key] = {"ok": True, "bytes": len(data), "path": path}
        except Exception as e:
            report["sources"][key] = {"ok": False, "error": str(e)}

    # Meta
    with open(os.path.join(out, "meta.json"), "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    ok = sum(1 for s in report["sources"].values() if s.get("ok"))
    total = len(report["sources"])
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nRÉSULTAT : {ok}/{total} sources OK -> {out}")
    # Best-effort : on ne plante pas si une source rate-limite.
    # Succès si au moins UNE source a répondu ; le détail ok/ko est dans meta.json.
    return 0 if ok > 0 else 1


if __name__ == "__main__":
    sys.exit(main())

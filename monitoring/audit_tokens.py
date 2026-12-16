#!/usr/bin/env python3
"""Audit fuite tokens — analyse state.db de tous les profils (fenêtre glissante, 7 jours par défaut)."""
import sqlite3, os, json, datetime, time

BASE = os.path.expanduser("~/.hermes/profiles")
PROFILES = sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d))) if os.path.isdir(BASE) else []
DAYS = int(os.environ.get("AUDIT_DAYS", "7"))
START_TS = int(time.time()) - DAYS * 86400  # fenêtre glissante

def ts_to_day(ts):
    return datetime.datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d")

def analyze(profile):
    path = os.path.join(BASE, profile, "state.db")
    result = {"profile": profile, "has_db": os.path.exists(path),
              "db_size": 0, "error": None,
              "model_usage": [], "sessions": [], "top_sessions": [],
              "tasks": []}
    if not os.path.exists(path):
        return result
    result["db_size"] = os.path.getsize(path)
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        con.execute("PRAGMA busy_timeout=10000")
        cur = con.cursor()
        # Per model (7 days)
        cur.execute("""
            SELECT model, task, billing_provider,
                   SUM(api_call_count), SUM(input_tokens), SUM(output_tokens),
                   SUM(cache_read_tokens), SUM(cache_write_tokens), SUM(reasoning_tokens),
                   SUM(estimated_cost_usd), SUM(actual_cost_usd),
                   MIN(first_seen), MAX(last_seen)
            FROM session_model_usage
            WHERE last_seen >= ?
            GROUP BY model, task, billing_provider
            ORDER BY SUM(estimated_cost_usd) DESC
        """, (START_TS,))
        for r in cur.fetchall():
            result["model_usage"].append({
                "model": r[0], "task": r[1], "provider": r[2],
                "api_calls": r[3], "input": r[4], "output": r[5],
                "cache_read": r[6], "cache_write": r[7], "reasoning": r[8],
                "est_cost": round(r[9] or 0, 4), "act_cost": round(r[10] or 0, 4),
                "first_seen": ts_to_day(r[11]) if r[11] else None,
                "last_seen": ts_to_day(r[12]) if r[12] else None,
            })
        # Distinct tasks
        cur.execute("""
            SELECT task, COUNT(*), SUM(estimated_cost_usd)
            FROM session_model_usage WHERE last_seen >= ?
            GROUP BY task ORDER BY SUM(estimated_cost_usd) DESC
        """, (START_TS,))
        result["tasks"] = [{"task": r[0], "n": r[1], "cost": round(r[2] or 0, 4)}
                           for r in cur.fetchall()]
        # Top sessions by cache_read + cost
        cur.execute("""
            SELECT id, model, title, display_name, started_at, last_activity_at,
                   message_count, api_call_count, input_tokens, output_tokens,
                   cache_read_tokens, cache_write_tokens, estimated_cost_usd, actual_cost_usd
            FROM sessions
            WHERE last_activity_at >= ?
            ORDER BY cache_read_tokens DESC
            LIMIT 20
        """, (START_TS,))
        for r in cur.fetchall():
            result["top_sessions"].append({
                "session_id": r[0], "model": r[1], "title": r[2], "display_name": r[3],
                "started": ts_to_day(r[4]) if r[4] else None,
                "last_act": ts_to_day(r[5]) if r[5] else None,
                "msgs": r[6], "api_calls": r[7], "input": r[8], "output": r[9],
                "cache_read": r[10], "cache_write": r[11],
                "est_cost": round(r[12] or 0, 4), "act_cost": round(r[13] or 0, 4),
            })
        con.close()
    except Exception as e:
        result["error"] = str(e)
    return result

def main():
    all_results = []
    for p in PROFILES:
        r = analyze(p)
        all_results.append(r)
        # print compact
        tot_cost = sum(u["est_cost"] for u in r["model_usage"])
        tot_read = sum(u["cache_read"] for u in r["model_usage"])
        tot_calls = sum(u["api_calls"] for u in r["model_usage"])
        print(f"{p:22s} db={'Y' if r['has_db'] else 'N'} size={r['db_size']//1024:>6d}KB "
              f"cost=${tot_cost:8.2f} cache_read={tot_read:>15,} calls={tot_calls:>6d} "
              f"{'ERR:'+str(r['error']) if r['error'] else ''}")
    with open(os.environ.get("AUDIT_OUT", "token_analysis.json"), "w") as f:
        json.dump(all_results, f, indent=1, ensure_ascii=False, default=str)
    print("\nWrote token_analysis.json")

if __name__ == "__main__":
    main()

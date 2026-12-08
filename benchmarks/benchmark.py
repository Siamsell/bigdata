"""Benchmark MongoDB : mêmes requêtes AVEC index vs SANS index (scan complet forcé via $natural).
Résultats -> results/query_benchmark.csv (médiane de N exécutions).

Toutes les requêtes sont des count_documents SANS limit : le scan sans index doit donc lire toute
la collection (avec un limit, un scan pourrait s'arrêter tôt et fausser la comparaison).

Usage: python benchmark.py [--runs 3]
Durée : les scans complets de ~75 M documents prennent chacun plusieurs dizaines de secondes.
"""
import argparse, csv, statistics, time
from datetime import timedelta
from pathlib import Path
from pymongo import MongoClient

NATURAL = [("$natural", 1)]


def timeit(fn, runs):
    ts = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", default="mongodb://localhost:27017")
    ap.add_argument("--runs", type=int, default=3)
    a = ap.parse_args()
    flows = MongoClient(a.uri)["iot23"]["flows"]

    print(f"{flows.estimated_document_count():,} documents", flush=True)
    sample = flows.find_one({"label": "malicious"}, {"src_ip": 1, "ts": 1})
    ip, t0 = sample["src_ip"], sample["ts"]
    print(f"échantillon : src_ip={ip}, ts={t0}", flush=True)

    # (nom, filtre, index à utiliser)
    tests = [
        ("flux d'une IP source sur 1 heure (src_ip+ts)",
         {"src_ip": ip, "ts": {"$gte": t0, "$lt": t0 + timedelta(hours=1)}},
         [("src_ip", 1), ("ts", 1)]),
        ("flux malveillants (label)",
         {"label": "malicious"},
         [("label", 1), ("detailed_label", 1)]),
        ("flux tcp vers le port 23 (proto+dst_port)",
         {"proto": "tcp", "dst_port": 23},
         [("proto", 1), ("dst_port", 1)]),
        ("plage temporelle de 10 minutes (ts)",
         {"ts": {"$gte": t0, "$lt": t0 + timedelta(minutes=10)}},
         [("ts", 1)]),
    ]
    rows = []
    for name, flt, idx in tests:
        n_res = flows.count_documents(flt, hint=idx)
        with_idx = timeit(lambda: flows.count_documents(flt, hint=idx), a.runs)
        print(f"  ... {name}: avec index {with_idx:.4f}s, scan complet en cours", flush=True)
        without = timeit(lambda: flows.count_documents(flt, hint=NATURAL), a.runs)
        gain = round(without / with_idx, 1) if with_idx else None
        rows.append({"requete": name, "resultats": n_res, "avec_index_s": round(with_idx, 4),
                     "sans_index_s": round(without, 4), "gain_x": gain})
        print(f"{name}: {n_res:,} résultats | index {with_idx:.4f}s | scan {without:.4f}s | x{gain}",
              flush=True)

    # Agrégations (une seule exécution : elles lisent beaucoup de documents)
    aggs = {
        "top 10 IP sources malveillantes": [
            {"$match": {"label": "malicious"}},
            {"$group": {"_id": "$src_ip", "flows": {"$sum": 1}}},
            {"$sort": {"flows": -1}}, {"$limit": 10}],
        "distribution par detailed_label": [
            {"$group": {"_id": "$detailed_label", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}],
        "volume (octets) par heure": [
            {"$group": {"_id": {"$dateTrunc": {"date": "$ts", "unit": "hour"}},
                        "bytes": {"$sum": {"$add": [{"$ifNull": ["$src_bytes", 0]},
                                                    {"$ifNull": ["$dst_bytes", 0]}]}}}},
            {"$sort": {"_id": 1}}],
    }
    for name, pipe in aggs.items():
        t = timeit(lambda: list(flows.aggregate(pipe, allowDiskUse=True)), 1)
        rows.append({"requete": "AGG " + name, "resultats": "", "avec_index_s": round(t, 4),
                     "sans_index_s": "", "gain_x": ""})
        print(f"AGG {name}: {t:.4f}s", flush=True)

    Path("results").mkdir(exist_ok=True)
    with open("results/query_benchmark.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("-> results/query_benchmark.csv")


if __name__ == "__main__":
    main()
"""Étape 2 : CSV nettoyé -> MongoDB (collections `flows` et `captures`).

Usage:
  python ingest_mongo.py clean/CTU-IoT-Malware-Capture-34-1.csv   # charge une capture
  python ingest_mongo.py --indexes-only                           # crée les index secondaires (et mesure le temps)

Choix : pendant le chargement on ne garde que l'index unique (capture_id, uid), qui empêche les
doublons si on relance. Les index secondaires sont créés après le chargement (plus rapide, et cela
permet de mesurer les requêtes AVEC et SANS index pour le benchmark).
"""
import argparse, csv, json, time
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from pymongo import MongoClient, ASCENDING
from pymongo.errors import BulkWriteError

INT_COLS = ["src_port", "dst_port", "src_bytes", "dst_bytes", "missed_bytes",
            "src_pkts", "src_ip_bytes", "dst_pkts", "dst_ip_bytes"]
DROP_COLS = {"local_orig", "local_resp"}      # 100 % vides dans IoT-23 : inutiles

SECONDARY_INDEXES = [
    [("src_ip", ASCENDING), ("ts", ASCENDING)],
    [("dst_ip", ASCENDING), ("ts", ASCENDING)],
    [("label", ASCENDING), ("detailed_label", ASCENDING)],
    [("ts", ASCENDING)],
    [("proto", ASCENDING), ("dst_port", ASCENDING)],
]


def build_indexes(flows):
    """Crée les index secondaires, affiche et enregistre le temps de construction de chacun."""
    rows = []
    for spec in SECONDARY_INDEXES:
        t = time.perf_counter()
        name = flows.create_index(spec)
        dt = time.perf_counter() - t
        print(f"index {name}: {dt:.1f}s", flush=True)
        rows.append({"index": name, "build_s": round(dt, 1)})
    Path("results").mkdir(exist_ok=True)
    with open("results/index_build_times.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["index", "build_s"])
        w.writeheader()
        w.writerows(rows)
    print("-> results/index_build_times.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--uri", default="mongodb://localhost:27017")
    ap.add_argument("--db", default="iot23")
    ap.add_argument("--chunksize", type=int, default=50_000)
    ap.add_argument("--indexes-only", action="store_true")
    a = ap.parse_args()

    db = MongoClient(a.uri)[a.db]
    flows, captures = db["flows"], db["captures"]

    if a.indexes_only:
        build_indexes(flows)
        return
    if not a.csv:
        ap.error("indiquer un fichier CSV (ou --indexes-only)")

    flows.create_index([("capture_id", ASCENDING), ("uid", ASCENDING)], unique=True)

    inserted = dup = 0
    reader = pd.read_csv(a.csv, chunksize=a.chunksize, parse_dates=["ts"],
                         dtype={c: "Int64" for c in INT_COLS},
                         usecols=lambda c: c not in DROP_COLS,
                         keep_default_na=False, na_values=[""])
    for chunk in reader:
        chunk = chunk.astype(object).where(chunk.notna(), None)
        # champ absent = valeur manquante (économise de la place dans MongoDB)
        docs = [{k: v for k, v in d.items() if v is not None} for d in chunk.to_dict("records")]
        try:
            inserted += len(flows.insert_many(docs, ordered=False).inserted_ids)
        except BulkWriteError as e:
            errs = e.details["writeErrors"]
            if any(x["code"] != 11000 for x in errs):
                raise                                  # autre erreur que "doublon" : on s'arrête
            dup += len(errs)
            inserted += len(docs) - len(errs)
        print(f"  insérés: {inserted:,}  doublons ignorés: {dup:,}", end="\r")

    # Provenance : une fiche par capture
    cap_id = Path(a.csv).stem
    meta_file = Path(a.csv).with_suffix(".quality.json")
    meta = json.loads(meta_file.read_text()) if meta_file.exists() else {"capture_id": cap_id}
    meta["ingested_at"] = datetime.now(timezone.utc)
    meta["rows_in_mongo"] = flows.count_documents({"capture_id": meta["capture_id"]})
    captures.replace_one({"capture_id": meta["capture_id"]}, meta, upsert=True)
    print(f"\n{cap_id}: {inserted:,} insérés, {dup:,} doublons, total Mongo = {meta['rows_in_mongo']:,}")


if __name__ == "__main__":
    main()
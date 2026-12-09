"""Lance parse + ingestion sur toutes les captures d'un dossier, mesure les temps,
et produit results/ingest_times.csv + results/quality_summary.csv (pour le rapport).

Usage:
  python run_all.py raw/                    # toutes les captures trouvées dans raw/
  python run_all.py raw/ --max-mb 3000      # ignore les fichiers de plus de 3000 Mo
  python run_all.py raw/ --force            # refait le parse même si le CSV nettoyé existe

L'identifiant de capture = nom du dossier (ex: CTU-IoT-Malware-Capture-34-1, Somfy-01).
Un journal complet est écrit dans results/run_log.txt.
"""
import argparse, csv, json, subprocess, sys, time
from datetime import datetime
from pathlib import Path


def log(msg, fh):
    print(msg, flush=True)
    fh.write(msg + "\n")
    fh.flush()


def find_logs(root: Path):
    for p in sorted(root.rglob("conn.log.labeled")):
        # .../<capture>/bro/conn.log.labeled
        yield p.parent.parent.name, p, p.stat().st_size / (1024 * 1024)


def run(cmd):
    t = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, time.perf_counter() - t, (r.stderr or "")[-1500:]


def write_csv(path, rows):
    if rows:
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw_dir")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--max-mb", type=float, default=None, help="ignore les logs plus gros que N Mo")
    ap.add_argument("--uri", default="mongodb://localhost:27017")
    a = ap.parse_args()

    Path("results").mkdir(exist_ok=True)
    Path("clean").mkdir(exist_ok=True)
    fh = open("results/run_log.txt", "a", encoding="utf-8")
    log(f"\n##### Lancement {datetime.now().isoformat(timespec='seconds')} "
        f"(max-mb={a.max_mb}, force={a.force})", fh)

    times, failed, skipped = [], [], []
    for cid, src, size_mb in find_logs(Path(a.raw_dir)):
        log(f"== {cid}  ({size_mb:,.1f} Mo)", fh)
        if a.max_mb is not None and size_mb > a.max_mb:
            log("   ignorée (fichier plus gros que --max-mb)", fh)
            skipped.append(cid)
            continue
        out = Path("clean") / f"{cid}.csv"
        qf = Path("clean") / f"{cid}.quality.json"
        if out.exists() and qf.exists() and not a.force:
            log("   CSV déjà présent, parse ignoré (temps de parse = 0)", fh)
            t_parse = 0.0
        else:
            rc, t_parse, err = run([sys.executable, str(Path(__file__).parent / "parse_iot23.py"), str(src)])
            if rc:
                log(f"   ERREUR parse: {err}", fh)
                failed.append(cid)
                continue
        rc, t_ing, err = run([sys.executable, str(Path(__file__).parent / "ingest_mongo.py"), str(out), "--uri", a.uri])
        if rc:
            log(f"   ERREUR ingestion: {err}", fh)
            failed.append(cid)
            continue
        q = json.loads(qf.read_text())
        n = q["rows_kept"]
        times.append({"capture": cid, "file_mb": round(size_mb, 1), "rows": n,
                      "parse_s": round(t_parse, 2), "ingest_s": round(t_ing, 2),
                      "ingest_rows_per_s": round(n / t_ing) if t_ing else 0})
        write_csv("results/ingest_times.csv", times)      # écrit au fur et à mesure
        log(f"   {n:,} lignes, parse {t_parse:.1f}s, ingestion {t_ing:.1f}s", fh)

    # Résumé qualité (déséquilibre des classes par capture)
    summary = []
    for qf in sorted(Path("clean").glob("*.quality.json")):
        q = json.loads(qf.read_text())
        mal, ben = q["labels"].get("malicious", 0), q["labels"].get("benign", 0)
        tot = mal + ben
        summary.append({"capture": q["capture_id"], "sha256": q.get("sha256", ""),
                        "rows_raw": q["rows_raw"], "rows_bad_lines": q.get("rows_bad_lines", 0),
                        "rows_kept": q["rows_kept"], "dropped_invalid": q["rows_dropped_invalid"],
                        "duplicates": q["duplicate_uid_in_chunks"],
                        "benign": ben, "malicious": mal,
                        "pct_malicious": round(100 * mal / tot, 2) if tot else None})
    write_csv("results/quality_summary.csv", summary)

    log(f"\nTerminé : {len(times)} capture(s) traitée(s), {len(skipped)} ignorée(s) (taille), "
        f"{len(failed)} en échec {failed if failed else ''}", fh)
    log("Résumés écrits dans results/", fh)


if __name__ == "__main__":
    main()

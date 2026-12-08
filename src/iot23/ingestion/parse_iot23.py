"""Étape 1 : conn.log.labeled (Zeek brut, IoT-23) -> CSV nettoyé + rapport qualité JSON.

Usage:
  python parse_iot23.py raw/.../CTU-IoT-Malware-Capture-34-1/bro/conn.log.labeled
  (l'identifiant de capture est déduit du nom du dossier ; --capture permet de le forcer)
"""
import argparse, hashlib, json
from pathlib import Path
import pandas as pd

RENAME = {
    "id.orig_h": "src_ip", "id.orig_p": "src_port",
    "id.resp_h": "dst_ip", "id.resp_p": "dst_port",
    "orig_bytes": "src_bytes", "resp_bytes": "dst_bytes",
    "orig_pkts": "src_pkts", "resp_pkts": "dst_pkts",
    "orig_ip_bytes": "src_ip_bytes", "resp_ip_bytes": "dst_ip_bytes",
    "detailed-label": "detailed_label",
}
NUMERIC = ["src_port", "dst_port", "duration", "src_bytes", "dst_bytes", "missed_bytes",
           "src_pkts", "src_ip_bytes", "dst_pkts", "dst_ip_bytes"]
INT_COLS = [c for c in NUMERIC if c != "duration"]   # entiers (duration reste décimal)
UNSET = ["-", "(empty)", ""]


def sha256(path, bs=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(bs):
            h.update(chunk)
    return h.hexdigest()


def read_columns(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#fields"):
                return line.rstrip("\r\n").split("\t")[1:]
    raise ValueError("Ligne #fields introuvable : ce n'est pas un conn.log.labeled Zeek")


def clean_chunk(df):
    # Dernière colonne Zeek = "tunnel_parents   label   detailed-label" (séparés par des espaces)
    tail = df.pop(df.columns[-1]).astype(str).str.strip()
    parts = tail.str.split(r"\s+", n=2, expand=True, regex=True)
    parts = parts.reindex(columns=[0, 1, 2])
    df["label"] = parts[1]
    df["detailed-label"] = parts[2]
    df = df.replace(UNSET, pd.NA).rename(columns=RENAME)
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in INT_COLS:
        df[c] = df[c].astype("Int64")          # pas de "0.0" ; valeur absente = vide
    ts_num = pd.to_numeric(df["ts"], errors="coerce")
    df["ts_epoch"] = ts_num                    # valeur d'origine exacte (ordre, replay Redis)
    df["ts"] = pd.to_datetime(ts_num, unit="s", utc=True).dt.round("us")
    df["label"] = df["label"].str.strip().str.lower()
    df["detailed_label"] = df["detailed_label"].fillna("none")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw_file")
    ap.add_argument("--capture", default=None, help="par défaut : nom du dossier de la capture")
    ap.add_argument("--out", default="clean")
    ap.add_argument("--chunksize", type=int, default=500_000)
    a = ap.parse_args()
    a.capture = a.capture or Path(a.raw_file).resolve().parent.parent.name

    Path(a.out).mkdir(exist_ok=True)
    out_csv = Path(a.out) / f"{a.capture}.csv"
    cols = read_columns(a.raw_file)
    if out_csv.exists():
        out_csv.unlink()

    # Nombre réel de lignes de données (hors lignes # de Zeek) pour détecter toute perte silencieuse
    with open(a.raw_file, encoding="utf-8", errors="replace") as f:
        data_lines = sum(1 for l in f if l.strip() and not l.startswith("#"))

    q = {"capture_id": a.capture, "source_file": str(a.raw_file), "sha256": sha256(a.raw_file),
         "data_lines_in_file": data_lines,
         "rows_raw": 0, "rows_bad_lines": 0, "rows_kept": 0, "rows_dropped_invalid": 0,
         "duplicate_uid_in_chunks": 0,
         "labels": {}, "detailed_labels": {}, "missing": {}}
    first = True
    if data_lines > 0:
        reader = pd.read_csv(a.raw_file, sep="\t", comment="#", names=cols, header=None,
                             dtype=str, chunksize=a.chunksize, on_bad_lines="skip",
                             engine="c", encoding_errors="replace")
        for chunk in reader:
            q["rows_raw"] += len(chunk)
            df = clean_chunk(chunk)
            valid = df["ts"].notna() & df["src_ip"].notna() & df["dst_ip"].notna() \
                & df["uid"].notna() & df["label"].isin(["benign", "malicious"])
            q["rows_dropped_invalid"] += int((~valid).sum())
            df = df[valid]
            before = len(df)
            df = df.drop_duplicates(subset="uid")
            q["duplicate_uid_in_chunks"] += before - len(df)
            df.insert(0, "capture_id", a.capture)
            q["rows_kept"] += len(df)
            for k, v in df["label"].value_counts().items():
                q["labels"][k] = q["labels"].get(k, 0) + int(v)
            for k, v in df["detailed_label"].value_counts().items():
                q["detailed_labels"][k] = q["detailed_labels"].get(k, 0) + int(v)
            for k, v in df.isna().sum().items():
                q["missing"][k] = q["missing"].get(k, 0) + int(v)
            df.to_csv(out_csv, mode="w" if first else "a", header=first, index=False)
            first = False
            print(f"  {q['rows_raw']:,} lignes lues...", end="\r")

    # Lignes présentes dans le fichier mais ignorées par pandas (mal formées)
    q["rows_bad_lines"] = data_lines - q["rows_raw"]
    (Path(a.out) / f"{a.capture}.quality.json").write_text(json.dumps(q, indent=2))
    print(f"\n{a.capture}: {q['rows_kept']:,}/{data_lines:,} lignes gardées "
          f"({q['rows_bad_lines']} mal formées) -> {out_csv}")


if __name__ == "__main__":
    main()
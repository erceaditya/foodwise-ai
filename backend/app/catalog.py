"""Basis pengetahuan bahan dan resep (dibaca dari backend/data)."""
import csv
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def _load_items():
    items = {}
    with open(DATA / "bahan.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="|"):
            r["kulkas"], r["ruang"] = int(r["kulkas"]), int(r["ruang"])
            r["kg_unit"], r["harga_kg"] = float(r["kg_unit"]), int(r["harga_kg"])
            r["alias"] = [a.strip() for a in r["alias"].split(";")]
            items[r["id"]] = r
    return items


def _load_recipes():
    out = []
    for line in (DATA / "resep.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        nama, menit, wajib, opsi, langkah = line.split("|")
        out.append(dict(nama=nama, menit=int(menit), wajib=wajib.split(","),
                        opsi=[o for o in opsi.split(",") if o], langkah=langkah.split(";")))
    return out


ITEMS = _load_items()
RECIPES = _load_recipes()
ALIAS = {a: i for i, r in ITEMS.items() for a in r["alias"]}

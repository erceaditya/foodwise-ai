"""Evaluasi CLIP pada foto asli.

Susun foto per bahan:  data/foto_uji/<id_bahan>/*.jpg   (id lihat backend/data/bahan.csv)
Jalankan:              python eval/evaluasi_foto.py data/foto_uji
"""
import json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from app.catalog import ITEMS
from app.vision import skor_gambar

akar = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/foto_uji")
foto = [(p, p.parent.name) for p in sorted(akar.glob("*/*")) if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")]
if not foto: sys.exit(f"Belum ada foto di {akar}/<id_bahan>/")
asing = {l for _, l in foto} - set(ITEMS)
if asing: sys.exit(f"Folder tidak dikenal: {asing}")
t1, t3, per, salah = [], [], defaultdict(list), []
for p, l in foto:
    s, ids = skor_gambar([ImageOps.exif_transpose(Image.open(p)).convert("RGB")])
    u = [ids[i] for i in s[0, :len(ids)].argsort()[::-1][:3]]
    t1.append(u[0] == l); t3.append(l in u); per[l].append(u[0] == l)
    if u[0] != l: salah.append(dict(foto=p.name, label=l, prediksi=u))
r = np.random.default_rng(1); b = [r.choice(t1, len(t1)).mean() for _ in range(2000)]
h = dict(n=len(foto), kelas=len(per), top1=round(100 * np.mean(t1), 1), ci95=[round(100 * x, 1) for x in np.percentile(b, [2.5, 97.5])],
         top3=round(100 * np.mean(t3), 1), tebak_acak=round(100 / len(ITEMS), 1), per_kelas={k: f"{sum(v)}/{len(v)}" for k, v in per.items()}, salah=salah)
(ROOT / "eval/hasil_foto.json").write_text(json.dumps(h, ensure_ascii=False, indent=1)); print(json.dumps(h, ensure_ascii=False, indent=1))

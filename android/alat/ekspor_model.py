"""Mengekspor katalog dan bobot pengklasifikasi Python ke assets Android (data.js).
Jalankan ulang setelah bahan.csv, resep.txt, atau matcher.py berubah."""
import base64, json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "backend"))
from app import matcher, planner
from app.catalog import ALIAS, ITEMS, RECIPES
m = matcher.model_ml(); v, lr = m.steps[0][1], m.steps[1][1]
skala = float(np.abs(lr.coef_).max() / 32767)
vok = [k for k, _ in sorted(v.vocabulary_.items(), key=lambda x: x[1])]
d = dict(bahan=ITEMS, resep=RECIPES, alias=list(ALIAS.items()), nonPangan=sorted(matcher.NON_PANGAN), olahan=sorted(matcher.OLAHAN), noise=sorted(matcher.NOISE),
         risiko=sorted(planner.RISIKO_TINGGI),
         model=dict(kelas=list(map(str, lr.classes_)), vok=vok, idf=[round(float(x), 6) for x in v.idf_], b=[float(x) for x in lr.intercept_], skala=skala,
                    w=base64.b64encode(np.round(lr.coef_ / skala).astype("<i2").tobytes()).decode()))
o = ROOT / "android/app/src/main/assets/data.js"
o.write_text("const DATA=" + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print(o, round(o.stat().st_size / 1e6, 2), "MB", lr.coef_.shape, lr.multi_class if hasattr(lr, "multi_class") else "multinomial")

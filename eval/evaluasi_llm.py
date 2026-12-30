"""Uji LLM lokal: tingkat lolos validator dan latensi. Perlu `ollama serve`. python eval/evaluasi_llm.py [n]"""
import json, random, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from app import llm, planner
from app.catalog import ITEMS
r = random.Random(4); H = []
for i in range(int(sys.argv[1]) if len(sys.argv) > 1 else 30):
    stok = {b: r.randint(0, 6) for b in r.sample(list(ITEMS), 10)}
    alergi = r.sample(["telur", "udang", "susu", "kedelai"], r.randint(0, 1)); m = planner.rekomendasi(stok, alergi, k=1)
    if not m: continue
    t = time.time(); h = llm.variasi(m[0], stok, alergi); H.append(dict(resep=m[0]["nama"], ok=h["ok"], alasan=h["alasan"], detik=round(time.time() - t, 1), hasil=h.get("hasil"))); print(i, H[-1]["ok"], H[-1]["alasan"], H[-1]["detik"])
s = dict(model=llm.MODEL, n=len(H), lolos_pct=round(100 * sum(x["ok"] for x in H) / len(H), 1), median_detik=sorted(x["detik"] for x in H)[len(H) // 2], rincian=H)
(ROOT / "eval/hasil_llm.json").write_text(json.dumps(s, ensure_ascii=False, indent=1)); print({k: v for k, v in s.items() if k != "rincian"})

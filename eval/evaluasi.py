"""Evaluasi FoodWise AI. Jalankan: python eval/evaluasi.py  -> eval/hasil.json"""
import io, json, random, re, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
from app import planner, receipt
from app.catalog import ALIAS, ITEMS, RECIPES
from app.matcher import cocokkan, model_ml, norm
from data_uji import BUKAN, PANGAN, UJI


def ci(x, seed=1):
    r = np.random.default_rng(seed); x = np.asarray(x, float)
    b = [r.choice(x, len(x)).mean() for _ in range(2000)]
    return [round(float(v) * 100, 1) for v in (x.mean(), *np.percentile(b, [2.5, 97.5]))]


def uji_matcher():
    out = {}
    for m in ("persis", "fuzzy", "ml", "hybrid"):
        h = [cocokkan(t, None, m) for t, _ in PANGAN]
        b = [cocokkan(t, None, m) for t, _ in BUKAN]
        ok = [x[0] == y for x, (_, y) in zip(h, PANGAN)]
        tp, fp = sum(ok), sum(x[0] is not None and x[0] != y for x, (_, y) in zip(h, PANGAN)) + sum(x[0] is not None for x in b)
        p, r = tp / (tp + fp), tp / len(PANGAN)
        out[m] = dict(akurasi=ci(ok), salah_kelas=round(100 * mean(x[0] not in (None, y) for x, (_, y) in zip(h, PANGAN)), 1),
                      terlewat=round(100 * mean(x[0] is None for x in h), 1), fp=round(100 * mean(x[0] is not None for x in b), 1),
                      f1=round(200 * p * r / (p + r), 1))
        if m == "hybrid":
            dik = lambda t: any(re.search(rf"\b{a}\b", norm(t)) for a in ALIAS)
            out["strata"] = {n: dict(n=len(s), akurasi=round(100 * mean(s), 1)) for n, s in
                             (("nama utuh", [o for o, (t, _) in zip(ok, PANGAN) if dik(t)]), ("singkatan", [o for o, (t, _) in zip(ok, PANGAN) if not dik(t)]))}
            y = [(x[1] >= .8, x[0] == lab) for x, (_, lab) in zip(h + b, UJI) if x[0]]
            out["keyakinan"] = {k: dict(n=len(s), benar=round(100 * mean(s), 1) if s else None) for k, s in
                                (("yakin", [o for q, o in y if q]), ("periksa", [o for q, o in y if not q]))}
            out["galat"] = [dict(teks=t, label=l, prediksi=x[0]) for x, (t, l) in zip(h + b, UJI) if (x[0] or "-") != l]
    return out


# ---- OCR: struk sintetis dirender menjadi gambar lalu dirusak ----
HURUF = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/System/Library/Fonts/Menlo.ttc", "C:/Windows/Fonts/consola.ttf"]
KONDISI = {"bersih": {}, "miring_buram": dict(rot=3, blur=1.1, noise=8), "bayangan": dict(rot=1, blur=.7, noise=8, bayang=.55),
           "pudar": dict(rot=1.5, blur=.8, noise=10, kontras=.3), "berat": dict(rot=4, blur=1.3, noise=14, bayang=.5, kontras=.45)}


def render(seed, kond):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    r = random.Random(seed); nr = np.random.default_rng(seed); k = KONDISI[kond]
    isi = r.sample(PANGAN, 6) + r.sample([x for x in BUKAN[10:]], 3); r.shuffle(isi)
    f = ImageFont.truetype(next(p for p in HURUF if Path(p).exists()), 20)
    teks = ["  TOKO SEGAR JAYA", "  JL MELATI NO 8", "-" * 34]
    label = []
    for t, l in isi:
        h = r.randrange(30, 900) * 100
        teks.append(f"{t[:24]:<24}{f'{h:,}'.replace(',', '.'):>10}")
        if l != "-": label.append((l, h))
    teks += ["-" * 34, f"{'TOTAL':<24}{'250.000':>10}", f"{'TUNAI':<24}{'300.000':>10}", "     TERIMA KASIH"]
    im = Image.new("L", (470, 40 + 27 * len(teks)), 246); d = ImageDraw.Draw(im)
    tinta = int(246 - 216 * k.get("kontras", 1))
    for i, s in enumerate(teks): d.text((24, 20 + 27 * i), s, font=f, fill=tinta)
    im = im.rotate(r.choice([-1, 1]) * k.get("rot", 0), expand=True, fillcolor=246, resample=Image.BICUBIC)
    if k.get("blur"): im = im.filter(ImageFilter.GaussianBlur(k["blur"]))
    a = np.asarray(im, float)
    if k.get("bayang"): a = a * np.linspace(1, k["bayang"], a.shape[1])[None]
    if k.get("noise"): a = a + nr.normal(0, k["noise"], a.shape)
    b = io.BytesIO(); Image.fromarray(a.clip(0, 255).astype("uint8")).save(b, "JPEG", quality=70)
    return b.getvalue(), label


def satu_ocr(a):
    seed, kond, pra = a
    data, label = render(seed, kond); t = time.time()
    teks = receipt.ocr(data, pra); ms = (time.time() - t) * 1000
    h = receipt.baca_baris(teks); sisa = [(x["bahan"], x["harga"]) for x in h]
    tp = hrg = 0
    for l, p in label:
        c = [x for x in sisa if x[0] == l]
        if c:
            pil = next((x for x in c if x[1] == p), c[0]); sisa.remove(pil); tp += 1; hrg += pil[1] == p
    return kond, pra, tp, len(label), len(h), hrg, ms


def uji_ocr(n=40):
    kerja = [(s, k, p) for k in KONDISI for p in (False, True) for s in range(n)]
    with ProcessPoolExecutor(4) as ex: h = list(ex.map(satu_ocr, kerja, chunksize=5))
    out = {}
    for k in KONDISI:
        for p in (False, True):
            s = [x for x in h if x[0] == k and x[1] == p]
            tp, g, pr = (sum(x[i] for x in s) for i in (2, 3, 4)); P, R = tp / max(pr, 1), tp / g
            out[f"{k}|{'pra' if p else 'mentah'}"] = dict(presisi=round(100 * P, 1), recall=round(100 * R, 1), f1=round(200 * P * R / max(P + R, 1e-9), 1),
                harga=round(100 * sum(x[5] for x in s) / max(tp, 1), 1), median_ms=round(float(np.median([x[6] for x in s]))))
    return out


def riwayat(r, n=600, T=26):
    """Konsumsi mingguan sintetis: dasar, tren, minggu nol, dan lonjakan tamu."""
    H = []
    for _ in range(n):
        d = r.uniform(.2, 2.5); tr = r.normal(0, .012); nol = r.choice([0, .1, .3], p=[.5, .3, .2]); cv = r.uniform(.12, .4)
        x = d * (1 + tr * np.arange(T)) * r.lognormal(-cv ** 2 / 2, cv, T) * (r.random(T) > nol)
        H.append(np.maximum(0, x * np.where(r.random(T) < .04, 2, 1)))
    return np.array(H)


def uji_prakiraan():
    from sklearn.ensemble import HistGradientBoostingRegressor
    r = np.random.default_rng(11); latih, uji = riwayat(r, 1500), riwayat(r, 600)
    def fitur(H, t):
        L = H[:, t - 8:t]; m = L.mean(1, keepdims=True) + 1e-6
        return np.c_[L / m, L.std(1, keepdims=True) / m, (L == 0).mean(1)], m[:, 0]
    X, y = [], []
    for t in range(8, 26):
        f, m = fitur(latih, t); X.append(f); y.append(latih[:, t] / m)
    gb = HistGradientBoostingRegressor(loss="absolute_error", max_iter=150, learning_rate=.05, random_state=0).fit(np.vstack(X), np.concatenate(y))
    gal = {k: [] for k in ("naif", "rata4", "ses", "otomatis", "gb")}
    for t in range(14, 26):
        f, m = fitur(uji, t); pg = np.maximum(0, gb.predict(f) * m)
        for i, h in enumerate(uji):
            L = list(h[:t])
            for k in ("naif", "rata4", "ses"): gal[k].append(abs(planner.METODE[k](L) - h[t]))
            gal["otomatis"].append(abs(planner.METODE[planner.pilih_metode(L)](L) - h[t])); gal["gb"].append(abs(pg[i] - h[t]))
    tot = uji[:, 14:26].sum()
    return {k: dict(mae=round(float(np.mean(v)), 3), wape=round(100 * float(np.sum(v)) / tot, 1)) for k, v in gal.items()}


def uji_resep(n=1000):
    r = random.Random(5); out = {k: [] for k in ("urgensi", "lengkap", "acak")}; siap = {k: [] for k in out}
    for _ in range(n):
        stok = {b: r.randint(0, max(1, ITEMS[b][ITEMS[b]["simpan"]])) for b in r.sample(list(ITEMS), r.randint(6, 14))}
        gawat = {b for b, s in stok.items() if s <= 2}
        if not gawat: continue
        for m in out:
            if m == "acak":
                c = [x for x in RECIPES if set(x["wajib"] + x["opsi"]) & set(stok)]
                pil = [dict(pakai=[b for b in x["wajib"] + x["opsi"] if b in stok], kurang=[b for b in x["wajib"] if b not in stok]) for x in r.sample(c, min(3, len(c)))]
            else: pil = planner.rekomendasi(stok, k=3, mode=m)
            out[m].append(len(gawat & {b for p in pil for b in p["pakai"]}) / len(gawat)); siap[m].append(mean(len(p["kurang"]) for p in pil))
    return dict(n=len(out["urgensi"]), **{k: dict(terpakai=ci(v), kurang=round(mean(siap[k]), 2)) for k, v in out.items()})


def simulasi(lebih, z, patuh=.6, n=300, seed=3, sistem=True):
    """12 minggu, belanja tiap 3 hari. lebih: rentang faktor belanja rumah tanpa sistem."""
    r = np.random.default_rng(seed); kel = ["bayam", "tomat", "ayam", "tahu", "tempe", "wortel", "pisang", "ikan"]
    beli = buang = nilai = butuh = kurang = 0.
    for _ in range(n):
        f = r.uniform(*lebih)
        for b in kel:
            d, hr = r.uniform(.05, .22), ITEMS[b][ITEMS[b]["simpan"]]; L, hist, acc = [], [], 0.
            for t in range(84):
                L2 = [x for x in L if t - x[0] <= hr * r.uniform(.8, 1.2)]; b0 = sum(x[1] for x in L) - sum(x[1] for x in L2); L = L2
                buang += b0; nilai += b0 * ITEMS[b]["harga_kg"]
                if t % 3 == 0:
                    if t: hist.append(acc)
                    acc = 0; s = sum(x[1] for x in L)
                    if sistem and len(hist) >= 2: q = planner.saran_belanja(hist[-12:], s, z)["beli"]
                    else: q = d * 3 * f if (not sistem or t == 0) else max(0, d * 3 * f - s)
                    if q > 0: L.append([t, q]); beli += q
                need = max(0, r.normal(d, d * .35)); butuh += need; acc += need
                L.sort(key=lambda x: x[0])
                if not (sistem and r.random() < patuh): r.shuffle(L)
                for x in L:
                    k = min(x[1], need); x[1] -= k; need -= k
                L = [x for x in L if x[1] > 1e-6]; kurang += need
    return dict(beli=round(beli / n, 1), buang_pct=round(100 * buang / beli, 1), nilai=round(nilai / n), kurang_pct=round(100 * kurang / butuh, 1))


if __name__ == "__main__":
    model_ml(); H = {}
    for nama, fn in dict(matcher=uji_matcher, ocr=uji_ocr, prakiraan=uji_prakiraan, resep=uji_resep).items():
        t = time.time(); H[nama] = fn(); print(nama, round(time.time() - t, 1), "s"); print(json.dumps(H[nama], ensure_ascii=False, indent=1))
    H["simulasi"] = {f"boros {a}-{b}": dict(tanpa=simulasi((a, b), 0, sistem=False), **{f"z{z}": simulasi((a, b), z) for z in (0, .7, 1.3)}) for a, b in ((1.2, 1.6), (1.0, 1.2))}
    H["kepatuhan"] = {str(p): simulasi((1.2, 1.6), .7, p) for p in (0, .3, .9)}
    print(json.dumps(H["simulasi"], indent=1), json.dumps(H["kepatuhan"], indent=1))
    (ROOT / "eval/hasil.json").write_text(json.dumps(H, ensure_ascii=False, indent=1))

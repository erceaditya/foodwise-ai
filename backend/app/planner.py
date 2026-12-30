"""Masa simpan, peringkat resep, dan prakiraan belanja."""
from datetime import date, timedelta
from statistics import mean, pstdev

from .catalog import ITEMS, RECIPES

RISIKO_TINGGI = {"ayam", "daging_sapi", "ikan", "udang", "santan", "tahu", "bakso", "susu"}


def kedaluwarsa(bid, beli: date, simpan=None, geser=0):
    hari = ITEMS[bid][simpan or ITEMS[bid]["simpan"]]
    return beli + timedelta(days=max(0, hari + geser))


def status(sisa):
    return "lewat" if sisa < 0 else "segera" if sisa <= 1 else "waspada" if sisa <= 3 else "aman"


def geser_simpan(umpan):
    """Kalibrasi masa simpan per bahan dari umpan balik (-1 busuk lebih cepat, +1 masih layak).

    Bahan berisiko tinggi hanya boleh diperpendek, tidak pernah diperpanjang.
    """
    out = {}
    for bid, nilai in umpan.items():
        if len(nilai) >= 3:
            g = round(mean(nilai) * 2)
            out[bid] = min(g, 0) if bid in RISIKO_TINGGI else max(-3, min(g, 3))
    return out


def urgensi(sisa):
    return 1 / (1 + max(sisa, 0))


def skor_resep(r, stok, mode="urgensi"):
    """stok: {bahan: sisa_hari terkecil}, hanya bahan yang belum lewat."""
    punya = [b for b in r["wajib"] + r["opsi"] if b in stok]
    kurang = [b for b in r["wajib"] if b not in stok]
    lengkap = 1 - len(kurang) / len(r["wajib"])
    if mode == "lengkap":
        return lengkap + .01 * len(punya) - .15 * len(kurang)
    return sum(urgensi(stok[b]) for b in punya) * lengkap - .15 * len(kurang)


def rekomendasi(stok, alergi=(), k=4, mode="urgensi"):
    stok = {b: s for b, s in stok.items() if s >= 0}
    calon = []
    for r in RECIPES:
        semua = r["wajib"] + r["opsi"]
        if any(ITEMS[b]["alergen"] in alergi for b in r["wajib"] if ITEMS[b]["alergen"]):
            continue
        aman = dict(r, opsi=[b for b in r["opsi"] if ITEMS[b]["alergen"] not in alergi or not ITEMS[b]["alergen"]])
        if not any(b in stok for b in semua):
            continue
        calon.append((skor_resep(aman, stok, mode), aman))
    calon.sort(key=lambda x: -x[0])
    out, terpakai = [], set()
    while calon and len(out) < k:      # diversifikasi: kurangi nilai bahan yang sudah diselamatkan
        s, r = max(calon, key=lambda c: c[0] - (.6 * sum(urgensi(stok[b]) for b in c[1]["wajib"] + c[1]["opsi"]
                                                          if b in terpakai and b in stok) if mode == "urgensi" else 0))
        calon = [c for c in calon if c[1] is not r]
        pakai = [b for b in r["wajib"] + r["opsi"] if b in stok]
        terpakai |= set(pakai)
        out.append(dict(nama=r["nama"], menit=r["menit"], langkah=r["langkah"], skor=round(s, 3), pakai=pakai,
                        kurang=[b for b in r["wajib"] if b not in stok],
                        darurat=[b for b in pakai if stok[b] <= 2],
                        perhatian=[b for b in pakai if b in RISIKO_TINGGI and stok[b] <= 1]))
    return out


# ---- prakiraan konsumsi mingguan ----
def naif(h): return h[-1]
def rata4(h): return mean(h[-4:])
def ses(h, a=.4):
    x = h[0]
    for v in h[1:]:
        x = a * v + (1 - a) * x
    return x


METODE = {"naif": naif, "rata4": rata4, "ses": ses}


def pilih_metode(h):
    """Pemilihan otomatis per bahan. Hanya dipakai pada evaluasi: tidak lebih baik dari SES (lihat eval/hasil.json)."""
    if len(h) < 6:
        return "ses"
    galat = {n: mean(abs(f(h[:t]) - h[t]) for t in range(3, len(h))) for n, f in METODE.items()}
    return min(galat, key=galat.get)


def saran_belanja(h, stok_layak, z=.7):
    """Prakiraan + cadangan z x simpangan galat, dikurangi stok yang masih layak."""
    if not h:
        return None
    pred = ses(h)
    galat = [h[t] - ses(h[:t]) for t in range(1, len(h))]
    cad = z * (pstdev(galat) if len(galat) > 1 else .25 * pred)
    return dict(prakiraan=round(pred, 2), cadangan=round(cad, 2), beli=round(max(0, pred + cad - stok_layak), 2))

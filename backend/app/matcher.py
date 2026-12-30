"""Pencocokan nama bahan dari teks struk.

Hybrid tiga tahap: (1) koreksi pengguna dan alias persis, (2) fuzzy matching,
(3) pengklasifikasi TF-IDF n-gram karakter + regresi logistik yang dilatih pada
singkatan sintetis. Keputusan disertai skor keyakinan; di bawah AMBANG_TANYA
hasil tidak dipakai, di antara dua ambang pengguna diminta memeriksa.
"""
import random
import re
from functools import lru_cache

from rapidfuzz import fuzz

from .catalog import ALIAS, ITEMS

AMBANG_TANYA = 0.55
AMBANG_YAKIN = 0.80
NON_PANGAN = set("""total subtotal tunai kembali kembalian diskon ppn kasir debit kredit qris member
poin struk npwp telp jl jalan terima kasih sabun shampo sampo deterjen tisu tissue pasta gigi sikat plastik
kantong rokok baterai pewangi pembersih popok pembalut masker lampu hemat bayar voucher item qty harga jual
kritik saran layanan konsumen tanggal pembulatan kartu bank detergen pelembut""".split())
# Produk olahan yang memuat nama bahan segar tetapi bukan bahan segar
OLAHAN = set("""keripik kripik chips saus sauce sambal kecap bumbu penyedap kaldu instan instant sirup permen
biskuit wafer rasa minuman kaleng abon kerupuk krupuk snack teh kopi mi mie indomie""".split())
NOISE = set("kg gr g gram ml l ltr pcs pc pck pack btr butir ikat bks x sgr segar fresh lokal curah prm premium".split())


def norm(t: str) -> str:
    t = t.lower().replace("0", "o") if re.search(r"[a-z]0|0[a-z]", t.lower()) else t.lower()
    t = re.sub(r"[^a-z\s]", " ", re.sub(r"\d+[.,]?\d*\s*(kg|gr|g|ml|l|ltr|pcs|s)?\b", " ", t))
    return " ".join(w for w in t.split() if w not in NOISE and len(w) > 1)


def singkat(nama: str, rng: random.Random) -> str:
    """Membangkitkan singkatan gaya struk untuk data LATIH."""
    out = []
    for w in nama.split():
        k = rng.random()
        if k < .30 and len(w) > 3:
            w = w[0] + re.sub("[aiueo]", "", w[1:])
        elif k < .50 and len(w) > 4:
            w = w[:rng.randint(3, 4)]
        elif k < .60 and len(w) > 4:
            i = rng.randrange(1, len(w)); w = w[:i] + w[i + 1:]
        elif k < .70:
            i = rng.randrange(len(w)); w = w[:i] + rng.choice("abcdeghiklmnoprstu") + w[i + 1:]
        out.append(w)
    return " ".join(out)


@lru_cache(1)
def model_ml():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    rng = random.Random(7)
    X, y = [], []
    for a, i in ALIAS.items():
        for _ in range(60):
            pre = rng.choice(["", "", "", "sayur ", "buah ", "bh ", "syr "])
            X.append(pre + singkat(a, rng)); y.append(i)
    neg = sorted(NON_PANGAN | OLAHAN)
    for _ in range(3500):
        X.append(singkat(" ".join(rng.sample(neg, rng.randint(1, 2))), rng)); y.append("_bukan")
    m = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), sublinear_tf=True),
                      LogisticRegression(C=20, max_iter=400))
    return m.fit(X, y)


def fuzzy(t: str):
    best, skor = None, 0.0
    tok = t.split()
    for a, i in ALIAS.items():
        n = len(a.split())
        for j in range(max(1, len(tok) - n + 1)):
            s = fuzz.ratio(" ".join(tok[j:j + n]), a) / 100
            if len(a) <= 4 and s < 1:      # kata pendek rawan salah kelas (tunai -> nasi)
                s *= .8
            s += len(a) * 1e-4             # alias lebih panjang menang saat seri
            if s > skor:
                best, skor = i, s
    return best, min(skor, 1.0)


def cocokkan(teks: str, koreksi: dict | None = None, metode="hybrid"):
    """Mengembalikan (id_bahan | None, keyakinan, sumber)."""
    t = norm(teks)
    if not t:
        return None, 0.0, "kosong"
    if koreksi and t in koreksi:
        return koreksi[t], 1.0, "koreksi"
    if metode == "persis":
        for a in sorted(ALIAS, key=len, reverse=True):
            if re.search(rf"\b{a}\b", t):
                return ALIAS[a], 1.0, "alias"
        return None, 0.0, "alias"
    tok = set(t.split())
    if metode in ("hybrid", "fuzzy") and (tok & NON_PANGAN or (tok & OLAHAN and not re.search(r"\bmie? (basah|kuning|telur)\b", t))):
        return None, 0.0, "filter"
    f_id, f_s = fuzzy(t)
    if metode == "fuzzy":
        return (f_id, f_s, "fuzzy") if f_s >= AMBANG_YAKIN else (None, f_s, "fuzzy")
    m = model_ml()
    p = m.predict_proba([t])[0]
    k = p.argmax(); m_id, m_s = m.classes_[k], float(p[k])
    if metode == "ml":
        return (m_id, m_s, "ml") if m_id != "_bukan" and m_s >= AMBANG_TANYA else (None, m_s, "ml")
    if f_s >= .92:
        return f_id, f_s, "fuzzy"
    if m_id == f_id:
        s = 1 - (1 - f_s) * (1 - m_s)
        return (f_id, s, "hybrid") if s >= AMBANG_TANYA else (None, s, "hybrid")
    if m_id != "_bukan" and m_s >= .60:
        return m_id, min(m_s, .79), "ml"      # tidak sepakat -> selalu minta diperiksa
    if m_id != "_bukan" and f_s >= AMBANG_YAKIN:
        return f_id, .60, "fuzzy"
    return None, max(m_s, f_s) * .5, "hybrid"

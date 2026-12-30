"""Ekstraksi struk: praproses gambar, OCR Tesseract, lalu baris -> bahan."""
import io
import re

from .catalog import ITEMS
from .matcher import AMBANG_YAKIN, cocokkan, norm


def praproses(img):
    import cv2
    import numpy as np
    g = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2GRAY)
    if g.shape[1] < 1000:
        k = 1000 / g.shape[1]
        g = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
    # luruskan: cari sudut dengan variansi proyeksi baris tertinggi
    kecil = cv2.resize(255 - g, None, fx=.35, fy=.35)
    h, w = kecil.shape
    def skor(a):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1)
        return np.var(np.diff(cv2.warpAffine(kecil, M, (w, h)).sum(1, dtype=np.float64)))
    a = max(np.arange(-6, 6.1, .5), key=skor)
    if abs(a) >= .5:
        H, W = g.shape
        g = cv2.warpAffine(g, cv2.getRotationMatrix2D((W / 2, H / 2), float(a), 1), (W, H), borderValue=int(np.median(g)))
    # redam derau hanya bila kontras tinta rendah atau citra berderau
    derau = float(np.median(np.abs(cv2.Laplacian(g, cv2.CV_64F))))
    if derau > 4:
        g = cv2.bilateralFilter(cv2.medianBlur(g, 3), 7, 40, 5)
    latar = cv2.medianBlur(cv2.dilate(g, np.ones((15, 15), np.uint8)), 31)   # hilangkan bayangan
    g = 255 - cv2.absdiff(g, latar)
    lo, hi = np.percentile(g, (.5, 60))
    g = np.clip((g.astype(np.float32) - lo) / max(hi - lo, 8) * 255, 0, 255).astype(np.uint8)
    return cv2.GaussianBlur(g, (5, 5), 0)


def ocr(data: bytes, pra=True) -> str:
    import pytesseract
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    img = img.convert("RGB")
    img.thumbnail((2400, 4000))
    return pytesseract.image_to_string(praproses(img) if pra else img, lang="ind+eng", config="--psm 6", timeout=20)


def _angka(s):
    return int(re.sub(r"\D", "", s) or 0)


def jumlah_kg(teks: str, bid: str):
    """Jumlah dalam kg. Mengembalikan (kg, eksplisit)."""
    t = teks.lower()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|gram|gr|g|ltr|liter|l|ml)\b", t)
    unit = ITEMS[bid]["kg_unit"]
    kali = re.search(r"\b(\d{1,2})\s*(?:x|@|btr|butir|pcs|pc|ikat|bks|buah|potong|papan)\b", t)
    n = int(kali.group(1)) if kali else 1
    if m:
        v = float(m.group(1).replace(",", "."))
        kg = v if m.group(2) in ("kg", "ltr", "liter", "l") else v / 1000
        return round(max(.01, min(kg * n, 25)), 3), True
    # kemasan telur "isi 10" / "10S"
    isi = re.search(r"(?:isi\s*|\b)(\d{1,2})\s*s\b|isi\s*(\d{1,2})", t)
    if isi and bid == "telur":
        n *= int(isi.group(1) or isi.group(2))
    return round(n * unit, 3), bool(kali or isi)


HARGA = r"\d{1,3}(?:[.,]\d{3})+|\d{4,7}"


def baca_baris(teks: str, koreksi=None, metode="hybrid"):
    hasil = []
    for raw in teks.splitlines():
        raw = raw.strip()
        if len(re.sub(r"[^A-Za-z]", "", raw)) < 3:
            continue
        raw = re.sub(r"\b(\d{1,2}[05]0)6\b", r"\1G", raw)     # galat OCR umum: 250G terbaca 2506
        nama = re.sub(HARGA, " ", raw)
        bid, s, src = cocokkan(nama, koreksi, metode)
        if not bid:
            continue
        kg, eks = jumlah_kg(nama, bid)
        harga = [_angka(x) for x in re.findall(HARGA, raw)]
        hasil.append(dict(teks=raw, kunci=norm(nama), bahan=bid, nama=ITEMS[bid]["nama"], kg=kg,
                          harga=harga[-1] if harga else None, yakin=round(s, 3), sumber=src,
                          periksa=s < AMBANG_YAKIN or not eks))
    return hasil


def baca_manual(teks: str, koreksi=None):
    return baca_baris(re.sub(r"[,;](?!\d)|\bdan\b", "\n", teks), koreksi)

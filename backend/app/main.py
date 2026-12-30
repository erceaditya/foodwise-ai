"""API FoodWise AI."""
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm, monitoring, planner, receipt, vision
from .catalog import ITEMS
from .db import db, init

init()
app = FastAPI(title="FoodWise AI", version="2.0")
WEB = Path(__file__).resolve().parents[2] / "frontend"
MAKS = 8 * 1024 * 1024
ALERGEN = sorted({r["alergen"] for r in ITEMS.values() if r["alergen"]})
_laju = defaultdict(deque)


@app.middleware("http")
async def keamanan(req: Request, nxt):
    r = await nxt(req)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    return r


def batasi(kunci, n, detik=60):
    q, t = _laju[kunci], time.time()
    while q and q[0] < t - detik:
        q.popleft()
    if len(q) >= n:
        raise HTTPException(429, "Terlalu banyak permintaan. Coba lagi sebentar.")
    q.append(t)


def hash_sandi(s, garam=None):
    garam = garam or secrets.token_hex(16)
    return garam + "$" + hashlib.pbkdf2_hmac("sha256", s.encode(), bytes.fromhex(garam), 300_000).hex()


def rumah(authorization: str = Header("")):
    tok = hashlib.sha256(authorization.removeprefix("Bearer ").encode()).hexdigest()
    with db() as c:
        r = c.execute("SELECT r.* FROM sesi s JOIN rumah r ON r.id=s.rumah WHERE token=? AND habis>?",
                      (tok, datetime.now().isoformat())).fetchone()
    if not r:
        raise HTTPException(401, "Silakan masuk kembali.")
    return dict(r)


def buat_sesi(c, rid):
    t = secrets.token_urlsafe(32)
    c.execute("INSERT INTO sesi VALUES(?,?,?)", (hashlib.sha256(t.encode()).hexdigest(), rid,
                                                 (datetime.now() + timedelta(days=30)).isoformat()))
    return dict(token=t)


class Daftar(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=120)
    sandi: str = Field(min_length=8, max_length=100)
    setuju: bool


class Masuk(BaseModel):
    email: str
    sandi: str


class Teks(BaseModel):
    teks: str = Field(max_length=8000)


class Baris(BaseModel):
    bahan: str
    kg: float = Field(gt=0, le=25)
    harga: int | None = Field(None, ge=0, le=10_000_000)
    kunci: str = Field("", max_length=200)
    tebakan: str | None = None
    yakin: float = 1
    hapus: bool = False
    simpan: Literal["kulkas", "ruang"] | None = None


class Simpan(BaseModel):
    jalur: Literal["struk", "manual", "foto"]
    tanggal: date | None = None
    baris: list[Baris] = Field(max_length=80)


class Pakai(BaseModel):
    kg: float | None = Field(None, gt=0)
    jenis: Literal["dimasak", "dibuang"]


class Umpan(BaseModel):
    nilai: Literal[-1, 1]


class Alergi(BaseModel):
    alergi: list[str]


class Masak(BaseModel):
    nama: str


@app.post("/api/daftar")
def daftar(b: Daftar, req: Request):
    batasi(("auth", req.client.host), 20)
    if not b.setuju:
        raise HTTPException(400, "Persetujuan pemrosesan data diperlukan.")
    with db() as c:
        if c.execute("SELECT 1 FROM rumah WHERE email=?", (b.email.lower(),)).fetchone():
            raise HTTPException(409, "Email sudah terdaftar.")
        rid = c.execute("INSERT INTO rumah(email,sandi,setuju_at) VALUES(?,?,?)",
                        (b.email.lower(), hash_sandi(b.sandi), datetime.now().isoformat())).lastrowid
        return buat_sesi(c, rid)


@app.post("/api/masuk")
def masuk(b: Masuk, req: Request):
    batasi(("auth", req.client.host), 20)
    with db() as c:
        r = c.execute("SELECT * FROM rumah WHERE email=?", (b.email.lower(),)).fetchone()
        if not r or not hmac.compare_digest(r["sandi"], hash_sandi(b.sandi, r["sandi"].split("$")[0])):
            raise HTTPException(401, "Email atau kata sandi salah.")
        return buat_sesi(c, r["id"])


@app.post("/api/demo")
def demo(req: Request):
    """Akun contoh berisi data fiktif untuk peragaan."""
    if os.getenv("FOODWISE_DEMO", "1") != "1":
        raise HTTPException(404)
    batasi(("auth", req.client.host), 20)
    hari = date.today()
    with db() as c:
        rid = c.execute("INSERT INTO rumah(email,sandi,setuju_at) VALUES(?,?,?)",
                        (f"demo-{secrets.token_hex(5)}@contoh.id", hash_sandi(secrets.token_hex(8)), "demo")).lastrowid
        for b, kg, lalu in [("bayam", .5, 2), ("tahu", .4, 3), ("ayam", 1, 1), ("wortel", .5, 6), ("telur", .6, 5),
                            ("tempe", .3, 4), ("bawang_putih", .25, 9), ("bawang_merah", .25, 9), ("tomat", .4, 5)]:
            d = hari - timedelta(days=lalu)
            c.execute("INSERT INTO stok(rumah,bahan,kg,awal,harga,beli,exp,simpan) VALUES(?,?,?,?,?,?,?,?)",
                      (rid, b, kg, kg, int(kg * ITEMS[b]["harga_kg"]), str(d), str(planner.kedaluwarsa(b, d)), ITEMS[b]["simpan"]))
        pola = {"bayam": [.5, .25, .5, .5, .75, .5, .5], "ayam": [1, 1.2, .8, 1, 1.1, .9, 1], "telur": [.6, .5, .7, .6, .6, .5, .6],
                "tempe": [.3, .6, .3, .3, .6, .3, .3], "wortel": [.2, .3, .25, .3, .2, .3, .3]}
        for b, h in pola.items():
            for w, kg in enumerate(reversed(h)):
                c.execute("INSERT INTO pakai(rumah,bahan,kg,nilai,jenis,tgl) VALUES(?,?,?,?,?,?)",
                          (rid, b, kg, int(kg * ITEMS[b]["harga_kg"]), "dimasak", str(hari - timedelta(days=7 * w + 3))))
        for w, (b, kg) in enumerate([("bayam", .1), ("tahu", .2), ("bayam", .25), ("ayam", .3), ("tomat", .3)]):
            c.execute("INSERT INTO pakai(rumah,bahan,kg,nilai,jenis,tgl) VALUES(?,?,?,?,?,?)",
                      (rid, b, kg, int(kg * ITEMS[b]["harga_kg"]), "dibuang", str(hari - timedelta(days=7 * w + 2))))
        return buat_sesi(c, rid)


@app.get("/api/katalog")
def katalog():
    return dict(bahan={i: dict(nama=r["nama"], kg_unit=r["kg_unit"], simpan=r["simpan"]) for i, r in ITEMS.items()}, alergen=ALERGEN)


def koreksi_rumah(rid):
    with db() as c:
        return {r["kunci"]: r["bahan"] for r in c.execute("SELECT * FROM koreksi WHERE rumah=?", (rid,)) if r["bahan"] in ITEMS}


def catat(rid, modul, yakin, hasil, ms=0):
    with db() as c:
        c.execute("INSERT INTO log_ai(rumah,modul,yakin,hasil,ms) VALUES(?,?,?,?,?)", (rid, modul, yakin, hasil, ms))


def rapikan(baris):
    """Harga yang jauh dari kisaran wajar dianggap salah baca dan diganti harga acuan."""
    for x in baris:
        acuan = x["kg"] * ITEMS[x["bahan"]]["harga_kg"]
        if x["harga"] and not acuan / 5 <= x["harga"] <= acuan * 5:
            x["harga"], x["periksa"] = None, True
    return baris


def baca_gambar(f: UploadFile):
    data = f.file.read(MAKS + 1)
    if len(data) > MAKS:
        raise HTTPException(413, "Ukuran gambar maksimal 8 MB.")
    if not (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[8:12] == b"WEBP"):
        raise HTTPException(415, "Gunakan gambar JPG, PNG, atau WEBP.")
    return data


@app.post("/api/baca/struk")
def baca_struk(berkas: UploadFile = File(...), r=Depends(rumah)):
    batasi(("ai", r["id"]), 20)
    data, t = baca_gambar(berkas), time.time()
    try:
        teks = receipt.ocr(data)
    except Exception:
        raise HTTPException(422, "Gambar tidak dapat dibaca. Foto ulang dengan cahaya cukup, atau ketik manual.")
    catat(r["id"], "ocr", 1, "ok", (time.time() - t) * 1000)
    return dict(jalur="struk", baris=rapikan(receipt.baca_baris(teks, koreksi_rumah(r["id"]))))


@app.post("/api/baca/teks")
def baca_teks(b: Teks, r=Depends(rumah)):
    struk = b.teks.count("\n") >= 2
    f = receipt.baca_baris if struk else receipt.baca_manual
    return dict(jalur="struk" if struk else "manual", baris=rapikan(f(b.teks, koreksi_rumah(r["id"]))))


@app.post("/api/baca/foto")
def baca_foto(berkas: UploadFile = File(...), r=Depends(rumah)):
    batasi(("ai", r["id"]), 20)
    data = baca_gambar(berkas)
    try:
        return dict(jalur="foto", baris=vision.kenali(data))
    except vision.VisionTidakTersedia:
        raise HTTPException(503, "Pengenalan foto belum aktif di server ini. Gunakan struk atau ketik manual.")
    except Exception:
        raise HTTPException(422, "Foto tidak dapat dibaca. Coba foto lain atau ketik manual.")


@app.post("/api/stok")
def simpan(b: Simpan, r=Depends(rumah)):
    tgl, n = b.tanggal or date.today(), 0
    with db() as c:
        umpan = defaultdict(list)
        for u in c.execute("SELECT bahan,nilai FROM umpan_simpan WHERE rumah=?", (r["id"],)):
            umpan[u["bahan"]].append(u["nilai"])
        geser = planner.geser_simpan(umpan)
        for x in b.baris:
            if x.bahan not in ITEMS:
                raise HTTPException(422, "Bahan tidak dikenal.")
            hasil = "dihapus" if x.hapus else "diubah" if x.tebakan and x.tebakan != x.bahan else "diterima"
            c.execute("INSERT INTO log_ai(rumah,modul,yakin,hasil,ms) VALUES(?,?,?,?,0)", (r["id"], b.jalur, x.yakin, hasil))
            if x.hapus:
                continue
            if hasil == "diubah" and x.kunci:
                c.execute("INSERT OR REPLACE INTO koreksi VALUES(?,?,?)", (r["id"], x.kunci, x.bahan))
            tempat = x.simpan or ITEMS[x.bahan]["simpan"]
            harga = x.harga if x.harga is not None else int(x.kg * ITEMS[x.bahan]["harga_kg"])
            c.execute("INSERT INTO stok(rumah,bahan,kg,awal,harga,beli,exp,simpan) VALUES(?,?,?,?,?,?,?,?)",
                      (r["id"], x.bahan, x.kg, x.kg, harga, str(tgl),
                       str(planner.kedaluwarsa(x.bahan, tgl, tempat, geser.get(x.bahan, 0))), tempat))
            n += 1
    return dict(tersimpan=n)


def ambil_stok(rid):
    with db() as c:
        out = [dict(x) for x in c.execute("SELECT * FROM stok WHERE rumah=? AND kg>0.001 ORDER BY exp", (rid,))]
    for x in out:
        x["sisa"] = (date.fromisoformat(x["exp"]) - date.today()).days
        x["status"], x["nama"] = planner.status(x["sisa"]), ITEMS[x["bahan"]]["nama"]
        x["berisiko"] = x["bahan"] in planner.RISIKO_TINGGI
    return out


@app.get("/api/stok")
def lihat_stok(r=Depends(rumah)):
    return ambil_stok(r["id"])


def _pakai(c, rid, s, kg, jenis):
    kg = min(kg or s["kg"], s["kg"])
    c.execute("UPDATE stok SET kg=? WHERE id=?", (round(s["kg"] - kg, 4), s["id"]))
    c.execute("INSERT INTO pakai(rumah,bahan,kg,nilai,jenis,tgl) VALUES(?,?,?,?,?,?)",
              (rid, s["bahan"], kg, int((s["harga"] or 0) * kg / s["awal"]), jenis, str(date.today())))


@app.post("/api/stok/{sid}/pakai")
def pakai(sid: int, b: Pakai, r=Depends(rumah)):
    with db() as c:
        s = c.execute("SELECT * FROM stok WHERE id=? AND rumah=? AND kg>0", (sid, r["id"])).fetchone()
        if not s:
            raise HTTPException(404, "Stok tidak ditemukan.")
        _pakai(c, r["id"], s, b.kg, b.jenis)
    return dict(ok=True)


@app.post("/api/stok/{sid}/kondisi")
def kondisi(sid: int, b: Umpan, r=Depends(rumah)):
    with db() as c:
        s = c.execute("SELECT bahan FROM stok WHERE id=? AND rumah=?", (sid, r["id"])).fetchone()
        if not s:
            raise HTTPException(404, "Stok tidak ditemukan.")
        c.execute("INSERT INTO umpan_simpan VALUES(?,?,?)", (r["id"], s["bahan"], b.nilai))
    return dict(ok=True)


def stok_menu(rid):
    out = {}
    for x in ambil_stok(rid):
        if x["sisa"] >= 0:
            out[x["bahan"]] = min(out.get(x["bahan"], 999), x["sisa"])
    return out


@app.get("/api/menu")
def menu(r=Depends(rumah)):
    out = planner.rekomendasi(stok_menu(r["id"]), [a for a in r["alergi"].split(",") if a])
    for m in out:
        for k in ("pakai", "kurang", "darurat", "perhatian"):
            m[k] = [ITEMS[b]["nama"] for b in m[k]]
    return out


@app.post("/api/menu/masak")
def masak(b: Masak, r=Depends(rumah)):
    """Mencatat satu porsi unit dari setiap bahan resep, batch paling mendesak dahulu."""
    res = next((x for x in planner.RECIPES if x["nama"] == b.nama), None)
    if not res:
        raise HTTPException(404, "Resep tidak ditemukan.")
    n = 0
    with db() as c:
        for bid in res["wajib"] + res["opsi"]:
            s = c.execute("SELECT * FROM stok WHERE rumah=? AND bahan=? AND kg>0.001 AND exp>=? ORDER BY exp LIMIT 1",
                          (r["id"], bid, str(date.today()))).fetchone()
            if s:
                _pakai(c, r["id"], s, ITEMS[bid]["kg_unit"] * (3 if bid == "telur" else 1), "dimasak"); n += 1
    return dict(bahan=n)


@app.post("/api/menu/variasi")
def variasi(b: Masak, r=Depends(rumah)):
    batasi(("llm", r["id"]), 6)
    res = next((x for x in planner.RECIPES if x["nama"] == b.nama), None)
    if not res:
        raise HTTPException(404, "Resep tidak ditemukan.")
    t = time.time()
    h = llm.variasi(res, stok_menu(r["id"]), [a for a in r["alergi"].split(",") if a])
    catat(r["id"], "llm", 1, "ok" if h["ok"] else h["alasan"][:80], (time.time() - t) * 1000)
    return h


def riwayat(rid):
    """Konsumsi per minggu (terlama dahulu), termasuk minggu bernilai nol setelah pemakaian pertama."""
    h = defaultdict(lambda: defaultdict(float))
    with db() as c:
        for x in c.execute("SELECT bahan,kg,tgl FROM pakai WHERE rumah=? AND jenis='dimasak'", (rid,)):
            w = (date.today() - date.fromisoformat(x["tgl"])).days // 7
            if 0 <= w < 26:
                h[x["bahan"]][w] += x["kg"]
    return {b: [m.get(w, 0) for w in range(max(m), -1, -1)] for b, m in h.items()}


@app.get("/api/belanja")
def belanja(r=Depends(rumah)):
    layak = defaultdict(float)
    for x in ambil_stok(r["id"]):
        if x["sisa"] >= 2:
            layak[x["bahan"]] += x["kg"]
    out = []
    for b, h in riwayat(r["id"]).items():
        s = planner.saran_belanja(h, layak[b])
        out.append(dict(s, bahan=b, nama=ITEMS[b]["nama"], stok=round(layak[b], 2), minggu=len(h),
                        perkiraan=int(s["beli"] * ITEMS[b]["harga_kg"])))
    return sorted(out, key=lambda x: -x["beli"])


@app.get("/api/dampak")
def dampak(r=Depends(rumah)):
    out = []
    with db() as c:
        for w in range(5, -1, -1):
            a, z = date.today() - timedelta(days=7 * w + 6), date.today() - timedelta(days=7 * w)
            d = {x["jenis"]: x for x in c.execute("SELECT jenis,SUM(kg) kg,SUM(nilai) nilai FROM pakai WHERE rumah=? AND tgl BETWEEN ? AND ? GROUP BY jenis",
                                                  (r["id"], str(a), str(z)))}
            out.append(dict(minggu=a.strftime("%d/%m"), dimasak=d["dimasak"]["nilai"] if "dimasak" in d else 0,
                            dibuang=d["dibuang"]["nilai"] if "dibuang" in d else 0))
    return out


@app.get("/api/pantau")
def pantau(r=Depends(rumah)):
    """Kualitas AI untuk rumah tangga ini. Agregat lintas rumah hanya lewat skrip admin."""
    with db() as c:
        return monitoring.ringkas([dict(x) for x in c.execute("SELECT * FROM log_ai WHERE rumah=? ORDER BY id", (r["id"],))])


@app.get("/api/profil")
def profil(r=Depends(rumah)):
    return dict(email=r["email"], alergi=[a for a in r["alergi"].split(",") if a])


@app.put("/api/profil/alergi")
def set_alergi(b: Alergi, r=Depends(rumah)):
    if set(b.alergi) - set(ALERGEN):
        raise HTTPException(422, "Alergen tidak dikenal.")
    with db() as c:
        c.execute("UPDATE rumah SET alergi=? WHERE id=?", (",".join(b.alergi), r["id"]))
    return dict(ok=True)


@app.get("/api/akun/ekspor")
def ekspor(r=Depends(rumah)):
    with db() as c:
        return {t: [dict(x) for x in c.execute(f"SELECT * FROM {t} WHERE rumah=?", (r["id"],))]
                for t in ("stok", "pakai", "koreksi", "umpan_simpan", "log_ai")}


@app.delete("/api/akun")
def hapus(r=Depends(rumah)):
    with db() as c:
        c.execute("DELETE FROM rumah WHERE id=?", (r["id"],))
    return dict(ok=True)


@app.get("/api/sehat")
def sehat():
    return dict(status="ok", versi=app.version)


@app.get("/")
def beranda():
    return FileResponse(WEB / "index.html")

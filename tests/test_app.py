import os, sys, tempfile
from datetime import date, timedelta
from pathlib import Path
os.environ["FOODWISE_DB"] = os.path.join(tempfile.mkdtemp(), "uji.db")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from fastapi.testclient import TestClient
from app import llm, monitoring, planner, receipt
from app.catalog import ITEMS, RECIPES
from app.main import app

k = TestClient(app)


def akun(email):
    t = k.post("/api/daftar", json=dict(email=email, sandi="rahasia123", setuju=True)).json()["token"]
    return {"Authorization": f"Bearer {t}"}


def test_katalog_konsisten():
    assert all(b in ITEMS for r in RECIPES for b in r["wajib"] + r["opsi"])
    assert set(ITEMS) == {b for r in RECIPES for b in r["wajib"] + r["opsi"]}   # setiap bahan punya resep


def test_parser_struk():
    h = receipt.baca_baris("BAYAM SEGAR 250GR 5.000\nTELUR AYAM 10S 28.500\nTUNAI 50.000\nTOTAL 33.500")
    assert [(x["bahan"], x["kg"], x["harga"]) for x in h] == [("bayam", .25, 5000), ("telur", .6, 28500)]


def test_input_manual():
    h = receipt.baca_manual("2 butir telur, ayam 1,5 kg dan bayam")
    assert [(x["bahan"], x["kg"]) for x in h] == [("telur", .12), ("ayam", 1.5), ("bayam", .25)]


def test_wajib_masuk_dan_persetujuan():
    assert k.get("/api/stok").status_code == 401
    assert k.post("/api/daftar", json=dict(email="x@y.id", sandi="rahasia123", setuju=False)).status_code == 400


def test_alur_lengkap_dan_isolasi():
    a, b = akun("a@uji.id"), akun("b@uji.id")
    baris = [dict(bahan="bayam", kg=.5), dict(bahan="bawang_merah", kg=.2)]
    assert k.post("/api/stok", headers=a, json=dict(jalur="manual", baris=baris)).json()["tersimpan"] == 2
    s = k.get("/api/stok", headers=a).json()
    assert k.get("/api/stok", headers=b).json() == []
    assert k.post(f"/api/stok/{s[0]['id']}/pakai", headers=b, json=dict(jenis="dibuang")).status_code == 404
    assert k.get("/api/menu", headers=a).json()[0]["nama"] == "Sayur bening bayam"
    k.post("/api/menu/masak", headers=a, json=dict(nama="Sayur bening bayam"))
    assert k.get("/api/belanja", headers=a).json()
    assert k.delete("/api/akun", headers=a).json()["ok"] and k.get("/api/stok", headers=a).status_code == 401


def test_belajar_dari_koreksi():
    a = akun("c@uji.id")
    teks = "SYRN HJ XQ 5000\nTOTAL 5000\nTUNAI 5000\n"
    kunci = receipt.norm("SYRN HJ XQ")
    k.post("/api/stok", headers=a, json=dict(jalur="struk", baris=[dict(bahan="sawi", tebakan="bayam", kunci=kunci, kg=.2)]))
    assert k.post("/api/baca/teks", headers=a, json=dict(teks=teks)).json()["baris"][0]["bahan"] == "sawi"


def test_bahan_lewat_dan_alergi_tidak_direkomendasikan():
    assert planner.rekomendasi({"bayam": -1}) == []
    for m in planner.rekomendasi({"telur": 1, "tahu": 1, "tempe": 2, "kentang": 3}, alergi=["telur", "kedelai"], k=10):
        assert not {"telur", "tahu", "tempe"} & set(m["pakai"])


def test_masa_simpan_berisiko_tidak_diperpanjang():
    assert planner.geser_simpan({"ayam": [1, 1, 1], "wortel": [1, 1, 1]}) == {"ayam": 0, "wortel": 2}
    assert planner.kedaluwarsa("ayam", date(2026, 1, 1)) == date(2026, 1, 3)


def test_validator_llm():
    ok = dict(judul="Tumis bayam", alasan="cepat", langkah=["Tumis bawang merah", "Masukkan bayam"])
    assert llm.validasi(ok, ["bayam", "bawang_merah"]) == []
    assert llm.validasi(dict(ok, langkah=["Masukkan udang", "Aduk"]), ["bayam"], ["udang"])
    assert "keamanan pangan" in llm.validasi(dict(ok, langkah=["Sajikan ayam setengah matang", "Aduk"]), ["ayam", "bayam"])
    assert llm.validasi("bukan json", []) == ["format"]


def test_llm_mati_tidak_merusak_aplikasi():
    class Mati:
        def post(self, *a, **k): raise ConnectionError
    assert llm.variasi(RECIPES[0], ["kangkung"], klien=Mati())["ok"] is False


def test_monitoring_alarm():
    b = [dict(modul="struk", yakin=.9, hasil="diterima", ms=0)] * 40 + [dict(modul="struk", yakin=.5, hasil="diubah", ms=0)] * 40
    assert len(monitoring.ringkas(b)["alarm"]) == 2


def test_unggahan_ditolak():
    a = akun("d@uji.id")
    assert k.post("/api/baca/struk", headers=a, files=dict(berkas=("x.jpg", b"bukan gambar"))).status_code == 415


def test_foto_tanpa_model_memberi_pesan_jelas(monkeypatch):
    import io
    from PIL import Image
    from app import vision
    def gagal(): raise vision.VisionTidakTersedia("uji")
    monkeypatch.setattr(vision, "_muat", gagal)
    b = io.BytesIO(); Image.new("RGB", (60, 60)).save(b, "JPEG")
    r = k.post("/api/baca/foto", headers=akun("e@uji.id"), files=dict(berkas=("x.jpg", b.getvalue())))
    assert r.status_code == 503

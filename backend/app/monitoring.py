"""Pemantauan model dari log pemakaian (tanpa menyimpan gambar atau teks struk)."""
import math

ATURAN = {"tingkat_koreksi": .15, "psi": .20, "gagal_llm": .20, "p95_ms": 5000}


def psi(ref, kini, n=5):
    """Population Stability Index atas skor keyakinan."""
    if len(ref) < 30 or len(kini) < 30:
        return None
    def bagi(x):
        h = [0] * n
        for v in x:
            h[min(n - 1, int(v * n))] += 1
        return [max(k / len(x), 1e-3) for k in h]
    return sum((b - a) * math.log(b / a) for a, b in zip(bagi(ref), bagi(kini)))


def ringkas(baris):
    out, alarm = {}, []
    for mod in ("struk", "manual", "foto"):
        b = [r for r in baris if r["modul"] == mod]
        if not b:
            continue
        kor = sum(r["hasil"] in ("diubah", "dihapus") for r in b) / len(b)
        y = [r["yakin"] for r in b]
        ps = psi(y[:len(y) // 2], y[len(y) // 2:])
        out[mod] = dict(n=len(b), tingkat_koreksi=round(kor, 3), yakin=round(sum(y) / len(y), 3),
                        psi=None if ps is None else round(ps, 3))
        if len(b) >= 30 and kor > ATURAN["tingkat_koreksi"]:
            alarm.append(f"{mod}: koreksi {kor:.0%} melewati batas 15%")
        if ps and ps > ATURAN["psi"]:
            alarm.append(f"{mod}: pergeseran distribusi keyakinan (PSI {ps:.2f})")
    ocr = sorted(r["ms"] for r in baris if r["modul"] == "ocr")
    if ocr:
        p95 = ocr[min(len(ocr) - 1, int(.95 * len(ocr)))]
        out["ocr"] = dict(n=len(ocr), p95_ms=round(p95))
        if p95 > ATURAN["p95_ms"]:
            alarm.append(f"ocr: p95 {p95:.0f} ms")
    ll = [r for r in baris if r["modul"] == "llm"]
    if ll:
        g = sum(r["hasil"] != "ok" for r in ll) / len(ll)
        out["llm"] = dict(n=len(ll), gagal=round(g, 3))
        if len(ll) >= 10 and g > ATURAN["gagal_llm"]:
            alarm.append(f"llm: {g:.0%} keluaran ditolak")
    return dict(modul=out, alarm=alarm)

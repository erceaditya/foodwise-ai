"""Variasi menu dengan LLM lokal melalui Ollama (opsional).

LLM hanya memvariasikan resep yang SUDAH dipilih mesin urgensi. Keluaran harus
lolos validator; bila gagal, aplikasi memakai resep asli.
"""
import json
import os
import re

import httpx

from .catalog import ALIAS, ITEMS

URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")
SKEMA = {"type": "object", "required": ["judul", "alasan", "langkah"],
         "properties": {"judul": {"type": "string"}, "alasan": {"type": "string"},
                        "langkah": {"type": "array", "items": {"type": "string"}}}}
TERLARANG = r"\b(mentah|setengah matang|sudah busuk|berjamur|berlendir)\b"


def validasi(out, stok, alergi=()):
    """Mengembalikan daftar pelanggaran; kosong berarti lolos."""
    salah = []
    if not isinstance(out, dict) or not out.get("judul") or not isinstance(out.get("langkah"), list):
        return ["format"]
    if not 2 <= len(out["langkah"]) <= 12:
        salah.append("jumlah langkah")
    teks = (out["judul"] + " " + out.get("alasan", "") + " " + " ".join(map(str, out["langkah"]))).lower()
    if re.search(TERLARANG, teks):
        salah.append("keamanan pangan")
    sebut = set()
    for a in sorted(ALIAS, key=len, reverse=True):
        if re.search(rf"\b{a}\b", teks):
            sebut.add(ALIAS[a]); teks = re.sub(rf"\b{a}\b", " ", teks)
    if any(ITEMS[b]["alergen"] in alergi for b in sebut if ITEMS[b]["alergen"]):
        salah.append("alergen")
    luar = sebut - set(stok)
    if luar:
        salah.append("bahan di luar stok: " + ", ".join(sorted(luar)))
    return salah


def variasi(resep, stok, alergi=(), klien=None):
    boleh = [ITEMS[b]["nama"] for b in stok]
    prompt = (f"Resep dasar: {resep['nama']}. Langkah: {'; '.join(resep['langkah'])}.\n"
              f"Bahan yang boleh dipakai: {', '.join(boleh)}, ditambah air, garam, gula, lada, minyak, kecap, tepung.\n"
              f"Alergi: {', '.join(alergi) or 'tidak ada'}.\nBuat satu variasi sederhana dalam bahasa Indonesia. "
              "Jangan menyebut bahan lain. Protein hewani harus dimasak sampai matang.")
    try:
        r = (klien or httpx).post(f"{URL}/api/chat", timeout=90, json={
            "model": MODEL, "stream": False, "think": False, "format": SKEMA, "options": {"temperature": .4},
            "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        out = json.loads(r.json()["message"]["content"])
    except Exception as e:
        return dict(ok=False, alasan=f"LLM tidak tersedia ({type(e).__name__})")
    v = validasi(out, stok, alergi)
    return dict(ok=not v, hasil=out if not v else None, alasan="; ".join(v))

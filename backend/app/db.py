"""SQLite untuk MVP. Skema ditulis agar mudah dipindah ke PostgreSQL."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

PATH = os.getenv("FOODWISE_DB", str(Path(__file__).resolve().parents[1] / "foodwise.db"))
SKEMA = """
CREATE TABLE IF NOT EXISTS rumah(id INTEGER PRIMARY KEY, email TEXT UNIQUE, sandi TEXT, alergi TEXT DEFAULT '',
  setuju_at TEXT, dibuat TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sesi(token TEXT PRIMARY KEY, rumah INTEGER REFERENCES rumah ON DELETE CASCADE, habis TEXT);
CREATE TABLE IF NOT EXISTS stok(id INTEGER PRIMARY KEY, rumah INTEGER REFERENCES rumah ON DELETE CASCADE, bahan TEXT,
  kg REAL, awal REAL, harga INTEGER, beli TEXT, exp TEXT, simpan TEXT);
CREATE TABLE IF NOT EXISTS pakai(id INTEGER PRIMARY KEY, rumah INTEGER REFERENCES rumah ON DELETE CASCADE, bahan TEXT,
  kg REAL, nilai INTEGER, jenis TEXT, tgl TEXT);
CREATE TABLE IF NOT EXISTS koreksi(rumah INTEGER REFERENCES rumah ON DELETE CASCADE, kunci TEXT, bahan TEXT,
  PRIMARY KEY(rumah,kunci));
CREATE TABLE IF NOT EXISTS umpan_simpan(rumah INTEGER REFERENCES rumah ON DELETE CASCADE, bahan TEXT, nilai INTEGER);
CREATE TABLE IF NOT EXISTS log_ai(id INTEGER PRIMARY KEY, rumah INTEGER REFERENCES rumah ON DELETE CASCADE, modul TEXT,
  yakin REAL, hasil TEXT, ms REAL, tgl TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS i_stok ON stok(rumah,exp);
CREATE INDEX IF NOT EXISTS i_pakai ON pakai(rumah,bahan,tgl);
"""


@contextmanager
def db():
    c = sqlite3.connect(PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SKEMA)

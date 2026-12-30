/* Mesin FoodWise AI di perangkat. Padanan matcher.py, receipt.py, planner.py, monitoring.py, dan main.py. */
"use strict";
const Mesin = (() => {
  const B = DATA.bahan, NP = new Set(DATA.nonPangan), OL = new Set(DATA.olahan), NO = new Set(DATA.noise), RT = new Set(DATA.risiko);
  const TANYA = .55, YAKIN = .80, M = DATA.model, VOK = new Map(M.vok.map((v, i) => [v, i]));
  const W = (() => { const s = atob(M.w), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return new Int16Array(u.buffer); })();
  const bulat = (x, n) => Math.round(x * 10 ** n) / 10 ** n;
  const bulatGenap = x => { const f = Math.floor(x), d = x - f; return d > .5 || (d === .5 && f % 2 !== 0) ? f + 1 : f; };
  const rata = a => a.reduce((x, y) => x + y, 0) / a.length;

  function norm(t) {
    t = t.toLowerCase(); if (/[a-z]0|0[a-z]/.test(t)) t = t.replace(/0/g, "o");
    t = t.replace(/\d+[.,]?\d*\s*(kg|gr|g|ml|l|ltr|pcs|s)?\b/g, " ").replace(/[^a-z\s]/g, " ");
    return t.split(/\s+/).filter(w => w.length > 1 && !NO.has(w)).join(" ");
  }
  function rasio(a, b) {                       // sama dengan rapidfuzz.fuzz.ratio (Indel)
    let p = new Array(b.length + 1).fill(0);
    for (const x of a) { const q = [0]; for (let j = 1; j <= b.length; j++) q[j] = x === b[j - 1] ? p[j - 1] + 1 : Math.max(p[j], q[j - 1]); p = q; }
    return a.length + b.length ? 2 * p[b.length] / (a.length + b.length) : 1;
  }
  function fuzzy(t) {
    let id = null, skor = 0; const k = t.split(" ");
    for (const [a, i] of DATA.alias) {
      const n = a.split(" ").length;
      for (let j = 0; j < Math.max(1, k.length - n + 1); j++) {
        let s = rasio(k.slice(j, j + n).join(" "), a);
        if (a.length <= 4 && s < 1) s *= .8;
        s += a.length * 1e-4;
        if (s > skor) { id = i; skor = s; }
      }
    }
    return [id, Math.min(skor, 1)];
  }
  function ml(t) {
    const tf = new Map();
    for (const w0 of t.split(" ")) { const w = " " + w0 + " ";
      for (let n = 1; n <= 4; n++) { let o = 0, g; const add = () => { g = VOK.get(w.slice(o, o + n)); if (g !== undefined) tf.set(g, (tf.get(g) || 0) + 1); };
        add(); while (o + n < w.length) { o++; add(); } if (o === 0) break; } }
    let z = 0; const x = []; for (const [g, c] of tf) { const v = (1 + Math.log(c)) * M.idf[g]; x.push([g, v]); z += v * v; } z = Math.sqrt(z) || 1;
    const nf = M.vok.length, l = M.kelas.map((_, k) => { let s = 0; for (const [g, v] of x) s += v / z * W[k * nf + g]; return s * M.skala + M.b[k]; });
    const mx = Math.max(...l), e = l.map(v => Math.exp(v - mx)), T = e.reduce((a, b) => a + b), k = l.indexOf(mx);
    return [M.kelas[k], e[k] / T];
  }
  function cocokkan(teks, kor) {
    const t = norm(teks); if (!t) return [null, 0, "kosong"];
    if (kor && Object.hasOwn(kor, t)) return [kor[t], 1, "koreksi"];
    const k = t.split(" ");
    if (k.some(w => NP.has(w)) || (k.some(w => OL.has(w)) && !/\bmie? (basah|kuning|telur)\b/.test(t))) return [null, 0, "filter"];
    const [f, fs] = fuzzy(t), [m, ms] = ml(t);
    if (fs >= .92) return [f, fs, "fuzzy"];
    if (m === f) { const s = 1 - (1 - fs) * (1 - ms); return [s >= TANYA ? f : null, s, "hybrid"]; }
    if (m !== "_bukan" && ms >= .60) return [m, Math.min(ms, .79), "ml"];
    if (m !== "_bukan" && fs >= YAKIN) return [f, .60, "fuzzy"];
    return [null, Math.max(ms, fs) * .5, "hybrid"];
  }
  function jumlahKg(teks, id) {
    const t = teks.toLowerCase(), u = B[id].kg_unit, m = t.match(/(\d+(?:[.,]\d+)?)\s*(kg|gram|gr|g|ltr|liter|l|ml)\b/);
    const kali = t.match(/\b(\d{1,2})\s*(?:x|@|btr|butir|pcs|pc|ikat|bks|buah|potong|papan)(?![a-z0-9_])/); let n = kali ? +kali[1] : 1;
    if (m) { const v = parseFloat(m[1].replace(",", ".")), kg = ["kg", "ltr", "liter", "l"].includes(m[2]) ? v : v / 1000; return [bulat(Math.max(.01, Math.min(kg * n, 25)), 3), true]; }
    const isi = t.match(/(?:isi\s*|\b)(\d{1,2})\s*s\b|isi\s*(\d{1,2})/); if (isi && id === "telur") n *= +(isi[1] || isi[2]);
    return [bulat(n * u, 3), !!(kali || isi)];
  }
  const HRG = /\d{1,3}(?:[.,]\d{3})+|\d{4,7}/g;
  function bacaBaris(teks, kor) {
    const out = [];
    for (let raw of teks.split(/\r?\n/)) {
      raw = raw.trim(); if (raw.replace(/[^A-Za-z]/g, "").length < 3) continue;
      raw = raw.replace(/\b(\d{1,2}[05]0)6\b/g, "$1G"); const nama = raw.replace(HRG, " "), [id, s, src] = cocokkan(nama, kor); if (!id) continue;
      const [kg, eks] = jumlahKg(nama, id), h = raw.match(HRG);
      out.push({ teks: raw, kunci: norm(nama), bahan: id, nama: B[id].nama, kg, harga: h ? +h[h.length - 1].replace(/\D/g, "") : null, yakin: bulat(s, 3), sumber: src, periksa: s < YAKIN || !eks });
    }
    return out;
  }
  const bacaManual = (t, kor) => bacaBaris(t.replace(/[,;](?!\d)|\bdan\b/g, "\n"), kor);
  const rapikan = b => { for (const x of b) { const a = x.kg * B[x.bahan].harga_kg; if (x.harga && !(a / 5 <= x.harga && x.harga <= a * 5)) { x.harga = null; x.periksa = true; } } return b; };

  /* ML Kit memisahkan nama dan harga menjadi kotak berbeda; satukan kembali per baris struk. */
  function susunBaris(kotak) {
    const k = kotak.filter(x => x.t.trim()); if (!k.length) return "";
    const pj = k.filter(x => x.w > x.h * 3), sud = (pj.length ? pj : k).map(x => x.a || 0).sort((a, b) => a - b), a = sud[sud.length >> 1] * Math.PI / 180;
    const p = k.map(x => ({ t: x.t, h: x.h, u: x.x * Math.cos(a) + x.y * Math.sin(a), v: -x.x * Math.sin(a) + x.y * Math.cos(a) })).sort((x, y) => x.v - y.v), baris = [];
    for (const x of p) { let c = null, d = 1e9; for (const r of baris) { const e = Math.abs(r.v - x.v); if (e < .55 * Math.min(r.h, x.h) && e < d) { c = r; d = e; } }
      if (c) { c.i.push(x); c.v = rata(c.i.map(z => z.v)); c.h = rata(c.i.map(z => z.h)); } else baris.push({ v: x.v, h: x.h, i: [x] }); }
    return baris.sort((x, y) => x.v - y.v).map(r => r.i.sort((x, y) => x.u - y.u).map(x => x.t).join(" ")).join("\n");
  }

  /* ---- perencana ---- */
  const urg = s => 1 / (1 + Math.max(s, 0));
  function rekomendasi(st, al = [], k = 4) {
    const stok = {}; for (const b in st) if (st[b] >= 0) stok[b] = st[b];
    const aman = b => !B[b].alergen || !al.includes(B[b].alergen); let c = [];
    for (const r of DATA.resep) { if (r.wajib.some(b => !aman(b)) || !r.wajib.concat(r.opsi).some(b => b in stok)) continue;
      const q = { ...r, opsi: r.opsi.filter(aman) }, pk = q.wajib.concat(q.opsi).filter(b => b in stok), kr = q.wajib.filter(b => !(b in stok));
      c.push([pk.reduce((a, b) => a + urg(stok[b]), 0) * (1 - kr.length / q.wajib.length) - .15 * kr.length, q]); }
    c.sort((x, y) => y[0] - x[0]); const out = [], pakai = new Set();
    while (c.length && out.length < k) { let bi = 0, bs = -1e9;
      c.forEach(([s, r], i) => { const v = s - .6 * r.wajib.concat(r.opsi).reduce((a, b) => a + (pakai.has(b) && b in stok ? urg(stok[b]) : 0), 0); if (v > bs) { bs = v; bi = i; } });
      const [s, r] = c.splice(bi, 1)[0], p = r.wajib.concat(r.opsi).filter(b => b in stok); p.forEach(b => pakai.add(b));
      out.push({ nama: r.nama, menit: r.menit, langkah: r.langkah, skor: bulat(s, 3), pakai: p, kurang: r.wajib.filter(b => !(b in stok)), darurat: p.filter(b => stok[b] <= 2), perhatian: p.filter(b => RT.has(b) && stok[b] <= 1) }); }
    return out;
  }
  const ses = h => h.reduce((x, v, i) => i ? .4 * v + .6 * x : v, 0);
  function saranBelanja(h, layak, z = .7) { const p = ses(h), g = []; for (let t = 1; t < h.length; t++) g.push(h[t] - ses(h.slice(0, t)));
    const m = g.length ? rata(g) : 0, c = z * (g.length > 1 ? Math.sqrt(rata(g.map(x => (x - m) ** 2))) : .25 * p); return { prakiraan: bulat(p, 2), cadangan: bulat(c, 2), beli: bulat(Math.max(0, p + c - layak), 2) }; }
  function geserSimpan(u) { const o = {}; for (const b in u) if (u[b].length >= 3) { const g = bulatGenap(rata(u[b]) * 2); o[b] = RT.has(b) ? Math.min(g, 0) : Math.max(-3, Math.min(g, 3)); } return o; }

  /* ---- penyimpanan lokal ---- */
  const hariKe = d => { const [y, m, g] = d.split("-").map(Number); return Date.UTC(y, m - 1, g) / 864e5; };
  const tgl = n => new Date(n * 864e5).toISOString().slice(0, 10);
  const kini = () => { const d = new Date(); return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 864e5; };
  const baru = () => ({ v: 1, id: 1, alergi: [], stok: [], pakai: [], koreksi: {}, umpan: {}, log: [] });
  let S = null;
  const KUNCI = "foodwise-v1";
  const muat = () => { try { S = JSON.parse(localStorage.getItem(KUNCI)); } catch (e) { S = null; } return !!S; };
  const tulis = () => { S.log = S.log.slice(-2000); localStorage.setItem(KUNCI, JSON.stringify(S)); };
  const exp = (b, n, tempat, g = 0) => tgl(n + Math.max(0, B[b][tempat || B[b].simpan] + g));
  const galat = t => { const e = new Error(t); e.pesan = t; throw e; };
  const catatPakai = (s, kg, jenis) => { kg = Math.min(kg || s.kg, s.kg); s.kg = bulat(s.kg - kg, 4); S.pakai.push({ bahan: s.bahan, kg, nilai: Math.trunc((s.harga || 0) * kg / s.awal), jenis, tgl: tgl(kini()) }); S.stok = S.stok.filter(x => x.kg > .001); };
  const tambahStok = (b, kg, harga, n, tempat, g) => S.stok.push({ id: S.id++, bahan: b, kg, awal: kg, harga, beli: tgl(n), exp: exp(b, n, tempat, g), simpan: tempat || B[b].simpan });

  function mulaiContoh() {
    S = baru(); const h = kini();
    for (const [b, kg, l] of [["bayam", .5, 2], ["tahu", .4, 3], ["ayam", 1, 1], ["wortel", .5, 6], ["telur", .6, 5], ["tempe", .3, 4], ["bawang_putih", .25, 9], ["bawang_merah", .25, 9], ["tomat", .4, 5]]) tambahStok(b, kg, Math.trunc(kg * B[b].harga_kg), h - l);
    const P = { bayam: [.5, .25, .5, .5, .75, .5, .5], ayam: [1, 1.2, .8, 1, 1.1, .9, 1], telur: [.6, .5, .7, .6, .6, .5, .6], tempe: [.3, .6, .3, .3, .6, .3, .3], wortel: [.2, .3, .25, .3, .2, .3, .3] };
    for (const b in P) [...P[b]].reverse().forEach((kg, w) => S.pakai.push({ bahan: b, kg, nilai: Math.trunc(kg * B[b].harga_kg), jenis: "dimasak", tgl: tgl(h - 7 * w - 3) }));
    [["bayam", .1], ["tahu", .2], ["bayam", .25], ["ayam", .3], ["tomat", .3]].forEach(([b, kg], w) => S.pakai.push({ bahan: b, kg, nilai: Math.trunc(kg * B[b].harga_kg), jenis: "dibuang", tgl: tgl(h - 7 * w - 2) }));
    tulis();
  }
  const lihatStok = () => S.stok.map(x => { const sisa = hariKe(x.exp) - kini(); return { ...x, sisa, nama: B[x.bahan].nama, berisiko: RT.has(x.bahan), status: sisa < 0 ? "lewat" : sisa <= 1 ? "segera" : sisa <= 3 ? "waspada" : "aman" }; }).sort((a, b) => a.sisa - b.sisa);
  const stokMenu = () => { const o = {}; for (const x of lihatStok()) if (x.sisa >= 0) o[x.bahan] = Math.min(o[x.bahan] ?? 999, x.sisa); return o; };
  function riwayat() { const h = {}; for (const x of S.pakai) if (x.jenis === "dimasak") { const w = Math.floor((kini() - hariKe(x.tgl)) / 7); if (w >= 0 && w < 26) { h[x.bahan] = h[x.bahan] || {}; h[x.bahan][w] = (h[x.bahan][w] || 0) + x.kg; } }
    const o = {}; for (const b in h) { const m = Math.max(...Object.keys(h[b]).map(Number)); o[b] = []; for (let w = m; w >= 0; w--) o[b].push(h[b][w] || 0); } return o; }
  function pantau() {
    const modul = {}, alarm = [], psi = (a, b) => { if (a.length < 30 || b.length < 30) return null; const g = x => { const h = [0, 0, 0, 0, 0]; x.forEach(v => h[Math.min(4, Math.floor(v * 5))]++); return h.map(k => Math.max(k / x.length, 1e-3)); }, p = g(a), q = g(b); return p.reduce((s, v, i) => s + (q[i] - v) * Math.log(q[i] / v), 0); };
    for (const m of ["struk", "manual"]) { const b = S.log.filter(r => r.m === m); if (!b.length) continue; const k = b.filter(r => r.h !== "diterima").length / b.length, y = b.map(r => r.y), ps = psi(y.slice(0, y.length >> 1), y.slice(y.length >> 1));
      modul[m] = { n: b.length, tingkat_koreksi: k }; const nm = m === "struk" ? "Struk" : "Ketik manual"; if (b.length >= 30 && k > .15) alarm.push(`${nm}: koreksi ${Math.round(k * 100)}% melewati batas 15%`); if (ps > .2) alarm.push(`${nm}: pola keyakinan berubah (PSI ${ps.toFixed(2)})`); }
    const o = S.log.filter(r => r.m === "ocr").map(r => r.ms).sort((a, b) => a - b); if (o.length) modul.ocr = { n: o.length, p95_ms: o[Math.min(o.length - 1, Math.floor(.95 * o.length))] };
    return { modul, alarm };
  }
  function simpan(b) {
    const g = geserSimpan(S.umpan); let n = 0;
    for (const x of b.baris) { if (!B[x.bahan]) galat("Bahan tidak dikenal."); if (!x.hapus && !(x.kg > 0 && x.kg <= 25)) galat("Jumlah harus antara 0,01 dan 25 kg."); }
    for (const x of b.baris) { const h = x.hapus ? "dihapus" : x.tebakan && x.tebakan !== x.bahan ? "diubah" : "diterima"; S.log.push({ m: b.jalur, y: x.yakin ?? 1, h }); if (x.hapus) continue;
      if (h === "diubah" && x.kunci) S.koreksi[x.kunci] = x.bahan; tambahStok(x.bahan, x.kg, x.harga ?? Math.trunc(x.kg * B[x.bahan].harga_kg), kini(), null, g[x.bahan] || 0); n++; }
    return { tersimpan: n };
  }
  /* Rute yang sama dengan API web agar antarmukanya dapat dipakai bersama. */
  function panggil(p, m = "GET", b) {
    let q; const nama = a => a.map(x => B[x].nama), cari = i => S.stok.find(s => s.id === +i) || galat("Stok tidak ditemukan.");
    const r = (() => {
      if (p === "katalog") return { bahan: B, alergen: [...new Set(Object.values(B).map(x => x.alergen).filter(Boolean))].sort() };
      if (p === "baca/struk") { S.log.push({ m: "ocr", ms: b.ms }); return { jalur: "struk", baris: rapikan(bacaBaris(susunBaris(b.kotak), S.koreksi)) }; }
      if (p === "baca/teks") { const st = (b.teks.match(/\n/g) || []).length >= 2; return { jalur: st ? "struk" : "manual", baris: rapikan((st ? bacaBaris : bacaManual)(b.teks, S.koreksi)) }; }
      if (p === "stok") return m === "POST" ? simpan(b) : lihatStok();
      if ((q = p.match(/^stok\/(\d+)\/pakai$/))) { catatPakai(cari(q[1]), null, b.jenis); return { ok: true }; }
      if ((q = p.match(/^stok\/(\d+)\/kondisi$/))) { const s = cari(q[1]); (S.umpan[s.bahan] = S.umpan[s.bahan] || []).push(b.nilai); return { ok: true }; }
      if (p === "menu") return rekomendasi(stokMenu(), S.alergi).map(x => ({ ...x, pakai: nama(x.pakai), kurang: nama(x.kurang), darurat: nama(x.darurat), perhatian: nama(x.perhatian) }));
      if (p === "menu/masak") { const r = DATA.resep.find(x => x.nama === b.nama) || galat("Resep tidak ditemukan."); let n = 0;
        for (const i of r.wajib.concat(r.opsi)) { const s = lihatStok().find(x => x.bahan === i && x.sisa >= 0); if (s) { catatPakai(cari(s.id), B[i].kg_unit * (i === "telur" ? 3 : 1), "dimasak"); n++; } } return { bahan: n }; }
      if (p === "belanja") { const l = {}, h = riwayat(); for (const x of lihatStok()) if (x.sisa >= 2) l[x.bahan] = (l[x.bahan] || 0) + x.kg;
        return Object.keys(h).map(i => { const s = saranBelanja(h[i], l[i] || 0); return { ...s, bahan: i, nama: B[i].nama, stok: bulat(l[i] || 0, 2), perkiraan: Math.trunc(s.beli * B[i].harga_kg) }; }).sort((x, y) => y.beli - x.beli); }
      if (p === "dampak") { const o = []; for (let w = 5; w >= 0; w--) { const a = kini() - 7 * w - 6, f = j => S.pakai.filter(x => x.jenis === j && hariKe(x.tgl) >= a && hariKe(x.tgl) <= a + 6).reduce((s, x) => s + x.nilai, 0), d = tgl(a); o.push({ minggu: d.slice(8) + "/" + d.slice(5, 7), dimasak: f("dimasak"), dibuang: f("dibuang") }); } return o; }
      if (p === "pantau") return pantau();
      if (p === "profil") return { alergi: S.alergi };
      if (p === "profil/alergi") { S.alergi = b.alergi; return { ok: true }; }
      if (p === "akun/ekspor") return S;
      galat("Fitur tidak tersedia.");
    })();
    if (m !== "GET" || p.startsWith("baca")) tulis(); return r;
  }
  return { muat, mulaiContoh, mulaiKosong() { S = baru(); tulis(); }, hapus() { S = null; localStorage.removeItem(KUNCI); }, panggil, cocokkan, bacaBaris, bacaManual, susunBaris, rekomendasi, saranBelanja, geserSimpan, norm };
})();
if (typeof module !== "undefined") module.exports = Mesin;

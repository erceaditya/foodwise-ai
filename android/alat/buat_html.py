"""Menurunkan assets/index.html dari frontend/index.html agar tampilan web dan Android tetap sama."""
import re
from pathlib import Path
R = Path(__file__).resolve().parents[2]; s = (R / "frontend/index.html").read_text(encoding="utf-8")
def ganti(a, b, akhir=None):
    global s
    if akhir:
        i = s.index(a); j = s.index(akhir, i); s = s[:i] + b + s[j:]
    else:
        assert s.count(a) == 1, (s.count(a), a[:60]); s = s.replace(a, b)
ganti("<script>\nconst $", '<script src="data.js"></script><script src="mesin.js"></script><script>\nconst $')
ganti("let tok='',K=null", "let K=null"); ganti("try{tok=localStorage.getItem('fw')||''}catch(e){}\n", "const HP=window.FW;\n")
ganti("async function api(", """async function api(p,m='GET',b){try{return Mesin.panggil(p,m,b)}catch(e){toast(e.pesan||'Terjadi kesalahan pada penyimpanan.');throw 0}}
""", "function keluar()")
ganti("function keluar()", "", "function masuk()")
ganti("function masuk()", """function masuk(){$('#n').hidden=true;M.innerHTML=`<div class="hero"><h1>Masak yang ada sebelum terbuang</h1><p>FoodWise mencatat bahan dari foto struk, mengingatkan yang hampir busuk, dan memilihkan menu.</p><button class="btn full" id="mk">Mulai dengan dapur saya</button></div><button class="btn s full" id="dm">Lihat dengan data contoh</button>
<div class="card" style="margin-top:14px"><b>Data tetap di HP ini</b><p style="margin:6px 0 0">Struk dibaca di perangkat dan fotonya tidak disimpan. Aplikasi tidak memakai internet. Bila aplikasi dihapus, catatannya ikut hilang.</p></div>`;
 $('#mk').onclick=()=>{Mesin.mulaiKosong();tab='Tambah';mulai()};$('#dm').onclick=()=>{Mesin.mulaiContoh();tab='Stok';mulai()}}
""", "async function mulai()")
ganti("""<div class="src"><label>""", """<div class="src"><button class="ft" id="fk">Foto struk<small>buka kamera</small></button><button class="ft" id="fg">Pilih gambar<small>dari galeri</small></button></div>
""", "<h2><label for=\"tx\"")
ganti(" const up=async", " const am=k=>HP?HP.ambilStruk(k):toast('Kamera hanya tersedia di aplikasi Android.');$('#fk').onclick=()=>am(true);$('#fg').onclick=()=>am(false);", "$('#bt').onclick")
ganti("function hasil(j)", """window.hasilOcr=async r=>{if(r.galat)return toast(r.galat);if(!Mesin.muat())return;tab='Tambah';D=null;await mulai();hasil(await api('baca/struk','POST',r))};
window.pesan=toast;window.kembali=()=>{if($('#n').hidden||(tab=='Stok'&&!D))return HP&&HP.tutup();if(D){D=null;tab='Tambah'}else tab='Stok';mulai()};
function hasil(j)""")
ganti("""<h2>Akun</h2><div class="row"><button class="btn sm s" id="ek">Unduh data saya</button><button class="btn sm s" id="kl">Keluar</button><button class="btn x" id="hp">Hapus akun</button></div>""",
      """<h2>Data saya</h2><div class="row"><button class="btn sm s" id="ek">Bagikan salinan data</button><button class="btn x" id="hp">Hapus semua data</button></div>""")
ganti("$('#kl').onclick=keluar;$('#ek').onclick=async()=>{", "$('#ek').onclick=async()=>{const t=JSON.stringify(await api('akun/ekspor'),null,1);if(HP)HP.bagikan(t);else console.log(t)};", "\n $('#hp').onclick")
ganti("await api('akun','DELETE');keluar();toast('Akun dan data dihapus')", "Mesin.hapus();masuk();toast('Semua data dihapus')")
ganti('<button class="btn sm s" data-v="${i}">Buat variasi (AI)</button>', ""); ganti('<div id="v${i}"></div>', "")
ganti("\n M.querySelectorAll('[data-v]')", "}", "\nasync function belanja()")
ganti("tok?mulai().catch(()=>{}):masuk();", "Mesin.muat()?mulai():masuk();if(HP)HP.siap();")
ganti(".src label:focus-within", ".ft{border:2px dashed #9fb3a5;border-radius:14px;padding:18px 10px;background:#fff;font-weight:600;min-height:84px}.src label:focus-within")
assert "fetch(" not in s and "tok" not in re.sub(r"stok|toko|pokok|Stok|token", "", s), re.findall(r".{20}\btok\b.{20}", s)
(R / "android/app/src/main/assets/index.html").write_text(s, encoding="utf-8"); print("index.html", len(s))

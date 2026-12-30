"""Pengenalan bahan dari foto dengan CLIP zero-shot (lokal, tanpa API).

Foto dipotong menjadi beberapa petak agar satu foto dapat menghasilkan lebih dari
satu bahan. Hasil SELALU melewati layar konfirmasi pengguna.
"""
import io
import os
from functools import lru_cache

from .catalog import ITEMS

MODEL = os.getenv("CLIP_MODEL", "openai/clip-vit-base-patch32")
LATAR = ["an empty refrigerator shelf", "a kitchen table", "a plastic container", "a person's hand", "a bottle of drink"]


class VisionTidakTersedia(RuntimeError):
    pass


@lru_cache(1)
def _muat():
    try:
        import torch
        from transformers import CLIPModel, CLIPProcessor
        proc = CLIPProcessor.from_pretrained(MODEL)
        model = CLIPModel.from_pretrained(MODEL).eval()
    except Exception as e:
        raise VisionTidakTersedia(f"Model CLIP belum terpasang: {type(e).__name__}") from e
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    ids = list(ITEMS)
    prompts = [f"a photo of {ITEMS[i]['en']}, a food ingredient" for i in ids] + [f"a photo of {x}" for x in LATAR]
    return model.to(dev), proc, dev, ids, prompts


def petak(img):
    w, h = img.size
    out = [img]
    for n in (2, 3):
        cw, ch = int(w / n * 1.15), int(h / n * 1.15)
        for r in range(n):
            for c in range(n):
                x, y = min(int(c * w / n), w - cw), min(int(r * h / n), h - ch)
                out.append(img.crop((x, y, x + cw, y + ch)))
    return out


def skor_gambar(gambar: list):
    model, proc, dev, ids, prompts = _muat()
    import torch
    x = proc(text=prompts, images=gambar, return_tensors="pt", padding=True).to(dev)
    with torch.no_grad():
        return model(**x).logits_per_image.softmax(-1).cpu().numpy(), ids


def kenali(data: bytes, ambang=.35, banyak=True):
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img.thumbnail((1280, 1280))
    p, ids = skor_gambar(petak(img) if banyak else [img])
    best = p[:, :len(ids)].max(0)
    top = [(ids[k], float(best[k])) for k in best.argsort()[::-1][:8] if best[k] >= ambang]
    return [dict(teks="foto", kunci="", bahan=i, nama=ITEMS[i]["nama"], kg=ITEMS[i]["kg_unit"], harga=None,
                 yakin=round(s, 3), sumber="clip", periksa=True) for i, s in top]

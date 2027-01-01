# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""1234'te uretilen ham gorselleri GUI dokularina cevirir.

- orb_raw.png   -> assets/art/orb.png         (siyah zemin seffaflaga, dairesel kirpma)
- panel_raw.png -> assets/art/panel_glass.png (400x408, koyulastik, yuvarlak kose maskesi)
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "assets" / "art"


def make_orb():
    im = Image.open(ART / "orb_raw.png").convert("RGB")
    lum = im.convert("L").point(lambda v: 255 if v > 24 else 0)
    bbox = ImageOps.invert(lum).getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        side = int(max(x1 - x0, y1 - y0) * 1.04)
        box = (max(0, cx - side // 2), max(0, cy - side // 2), min(im.width, cx + side // 2), min(im.height, cy + side // 2))
        im = im.crop(box)
    S = 512
    im = im.resize((S, S), Image.LANCZOS).convert("RGB")
    from PIL import ImageEnhance
    im = ImageEnhance.Color(im).enhance(0.82)          # doygunluk %82
    im = Image.blend(im, Image.new("RGB", im.size, (10, 132, 255)), 0.25)  # #0A84FF karisimi
    im = im.convert("RGBA")
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([2, 2, S - 3, S - 3], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(3))
    im.putalpha(mask)
    im.save(ART / "orb.png")
    print("orb.png hazir", im.size)


def make_panel():
    src = Image.open(ART / "panel_raw.png").convert("RGB")
    src = src.crop((0, int(src.height * 0.38), src.width, src.height))  # kosegen huzmeyi kirp
    im = src.resize((400, 426), Image.LANCZOS)
    from PIL import ImageEnhance
    im = ImageEnhance.Brightness(im).enhance(0.38)     # %62 koyulastir
    solid = Image.new("RGB", im.size, (14, 34, 64))  # #0E2240
    im = Image.blend(solid, im, 0.22).convert("RGBA")  # %22 karisim
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 400, 426], radius=24, fill=255)
    im.putalpha(mask)
    im.save(ART / "panel_glass.png")
    print("panel_glass.png hazir", im.size)


if __name__ == "__main__":
    make_orb()
    make_panel()

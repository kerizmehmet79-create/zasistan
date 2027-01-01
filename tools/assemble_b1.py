# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Zasistan B1 tasinabilir paketini olusturur: ../Zasistan-B1/
Model dikte edilmez; beyin modeli/URL/API kullanicinin ayarlarina birakilir.
Pakete dahil: kod, Piper TR sesi, uretilmis gorseller, kurulum betikleri.
Haric: .venv, uygulama indeksi (hedefte kurulur), loglar, test ciktilari.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT.parent / "Zasistan-B1"

FILES = ["zasistan.py", "baslat.bat", "baslat_gui.bat", "install.bat", "requirements.txt",
         "README-B1.md", "TASARIM.md", "PLAN.md"]
DIRS = [
    ("zasistan", ["*.py"]),
    ("assets/art", ["orb.png", "panel_glass.png"]),
    ("data/piper", ["*.onnx", "*.onnx.json"]),
    ("tools", ["make_art.py", "download_whisper.py"]),
]

def main():
    if DEST.exists():
        shutil.rmtree(DEST)
    for f in FILES:
        src = ROOT / f
        if src.exists():
            (DEST).mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, DEST / f)
            print(f"[kopya] {f}")
    for d, pats in DIRS:
        for pat in pats:
            for src in sorted((ROOT / d).glob(pat)):
                dst = DEST / d / src.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                print(f"[kopya] {d}/{src.name} ({src.stat().st_size/1e6:.1f} MB)")
    total = sum(f.stat().st_size for f in DEST.rglob("*") if f.is_file())
    print(f"\nPaket: {DEST}  toplam {total/1e6:.0f} MB")

if __name__ == "__main__":
    main()

# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Piper Turkce sesi indirir (kurulumda cagirilir; kodlama dosyasi repoda tutulmaz).

Model: rhasspy/piper-voices -> tr/tr_TR/dfki/medium/tr_TR-dfki-medium (~63 MB)
Hedef: data/piper/
"""
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "data" / "piper"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/tr/tr_TR/dfki/medium"
FILES = {"tr_TR-dfki-medium.onnx": 63221984, "tr_TR-dfki-medium.onnx.json": 6240}


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    ok = True
    for name, size in FILES.items():
        target = DEST / name
        if target.exists() and target.stat().st_size == size:
            print(f"[atlandi] {name}")
            continue
        print(f"[iniyor] {name} ({size/1e6:.0f} MB) ...", flush=True)
        try:
            urllib.request.urlretrieve(f"{BASE}/{name}", target)
        except Exception as e:
            print(f"[HATA] {name}: {e}")
            ok = False
            continue
        got = target.stat().st_size
        print(f"  -> {got} bayt {'OK' if got == size else 'UYUSMUYOR!'}")
        if got != size:
            ok = False
    print("TAMAM" if ok else "EKSIK VAR")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

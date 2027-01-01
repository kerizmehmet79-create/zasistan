# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Whisper ONNX modellerini indirir (kurulumda cagirilir; tasinabilirlik icin).

Kullanım: python tools/download_whisper.py [--small|--turbo|--both]
Hedef: data/whisper/<klasor>/  (config.whisper_dir burayi once arar)
Dosya listesi/sabiti Freefall local_speech kataloguyla ayni (onnx-community repolari).
"""
import argparse
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "whisper"

MODELS = {
    "small": {
        "folder": "whisper-small-quantized",
        "repo": "onnx-community/whisper-small",
        "rev": "36050c46d777d46dc4b5f43f6d90574fc38f8732",
        "files": {
            "config.json": 2227, "vocab.json": 1036584, "added_tokens.json": 34604,
            "encoder_model_quantized.onnx": 92326160,
            "decoder_model_merged_quantized.onnx": 156750845,
        },
    },
    "turbo": {
        "folder": "whisper-large-v3-turbo-quantized",
        "repo": "onnx-community/whisper-large-v3-turbo",
        "rev": "360ebcde2559d60bb474678bed01a",
        "files": {
            "config.json": 1332, "vocab.json": 1036558, "added_tokens.json": 34648,
            "encoder_model_quantized.onnx": 644822195,
            "decoder_model_merged_quantized.onnx": 439936716,
        },
    },
}
# turbo rev tam hali (Freefall katalogundan):
MODELS["turbo"]["rev"] = "360ebcde2559d60bb474678be3c1de9ef347d01a"

REMOTE = {
    "encoder_model_quantized.onnx": "onnx/encoder_model_quantized.onnx",
    "decoder_model_merged_quantized.onnx": "onnx/decoder_model_merged_quantized.onnx",
}


def download_one(spec_name: str) -> bool:
    spec = MODELS[spec_name]
    dest = OUT / spec["folder"]
    dest.mkdir(parents=True, exist_ok=True)
    ok = True
    for fname, size in spec["files"].items():
        target = dest / fname
        if target.exists() and target.stat().st_size == size:
            print(f"[atlandi] {fname}")
            continue
        remote = REMOTE.get(fname, fname)
        url = f"https://huggingface.co/{spec['repo']}/resolve/{spec['rev']}/{remote}"
        print(f"[iniyor] {fname} ({size/1e6:.0f} MB) ...", flush=True)
        try:
            urllib.request.urlretrieve(url, target)
        except Exception as e:
            print(f"[HATA] {fname}: {e}")
            ok = False
            continue
        got = target.stat().st_size
        print(f"  -> {got} bayt {'OK' if got == size else 'UYUSMUYOR!'}")
        if got != size:
            ok = False
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--small", action="store_true")
    ap.add_argument("--turbo", action="store_true")
    ap.add_argument("--both", action="store_true")
    a = ap.parse_args()
    todo = []
    if a.both or (not a.small and not a.turbo):
        todo = ["small", "turbo"] if a.both else ["small"]
    if a.small:
        todo.append("small")
    if a.turbo:
        todo.append("turbo")
    success = all(download_one(n) for n in dict.fromkeys(todo))
    print("TAMAM" if success else "EKSIK VAR")
    sys.exit(0 if success else 1)

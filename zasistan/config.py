# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Yapılandırma (B1): taşınabilir ayarlar data/settings.json'da.
Beyin modeli dikte edilmez — kullanıcı yerel (LM Studio) ya da API sağlayıcısı seçer, modeli kendisi girer/seçer."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # Zasistan/
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
SETTINGS_FILE = DATA / "settings.json"

HOME = Path.home()

# --- Ayarlar (kullanıcı arayüzden değiştirir; env değişkenleri öncelikli) ---
_DEFAULTS = {
    "brain_provider": "local",               # local (LM Studio) | api (OpenAI uyumlu)
    "brain_base_url": "http://127.0.0.1:1235/v1",
    "brain_api_key": "",
    "brain_model": "qwen/qwen3-vl-4b",
    "whisper_model": "turbo",                # turbo | small
    "mode": "approve",                       # dry | approve | live
    "glow": True,
    "reduced_motion": False,
}

def _load_settings() -> dict:
    cfg = dict(_DEFAULTS)
    if SETTINGS_FILE.exists():
        try:
            cfg.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    # ortam degiskenleri en ustte
    if os.environ.get("ZASISTAN_LMS_URL"):
        cfg["brain_base_url"] = os.environ["ZASISTAN_LMS_URL"]
    if os.environ.get("ZASISTAN_BRAIN_MODEL"):
        cfg["brain_model"] = os.environ["ZASISTAN_BRAIN_MODEL"]
    if os.environ.get("ZASISTAN_API_KEY"):
        cfg["brain_api_key"] = os.environ["ZASISTAN_API_KEY"]
    if os.environ.get("ZASISTAN_MODE"):
        cfg["mode"] = os.environ["ZASISTAN_MODE"]
    return cfg

SETTINGS = _load_settings()

def save_settings(updates: dict) -> dict:
    SETTINGS.update({k: v for k, v in updates.items() if k in _DEFAULTS})
    try:
        SETTINGS_FILE.write_text(json.dumps(SETTINGS, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return SETTINGS

# --- Kulak: Whisper ONNX — arama sirası: proje data/whisper > kullanici override > Freefall paylasimi ---
def _whisper_candidates(which: str):
    folder = {"turbo": "whisper-large-v3-turbo-quantized", "small": "whisper-small-quantized"}[which]
    cands = []
    if os.environ.get("ZASISTAN_WHISPER_DIR"):
        cands.append(Path(os.environ["ZASISTAN_WHISPER_DIR"]) / folder)
    cands.append(DATA / "whisper" / folder)                       # B1 paketiyle gelen/indirilen (tasinabilir)
    if os.environ.get("FREEFALL_MODELS_DIR"):
        cands.append(Path(os.environ["FREEFALL_MODELS_DIR"]) / folder)
    cands.append(HOME / ".freefall" / "models" / folder)          # gelistirme makinesindeki paylasim
    cands.append(HOME / ".zasistan" / "models" / folder)
    return cands

def whisper_dir(which: str | None = None) -> Path:
    which = which or SETTINGS.get("whisper_model", "turbo")
    for w in (which, "small", "turbo"):
        for cand in _whisper_candidates(w):
            if cand.exists():
                return cand
    return _whisper_candidates("small")[0]

WHISPER_MODELS = {"turbo": _whisper_candidates("turbo")[0], "small": _whisper_candidates("small")[0]}

# --- Beyin ---
LMS_EXE = HOME / ".lmstudio" / "bin" / "lms.exe"
LMSTUDIO_URL = SETTINGS["brain_base_url"]
BRAIN_MODEL = SETTINGS["brain_model"]
BRAIN_PROVIDER = SETTINGS["brain_provider"]

def reload_brain_settings():
    """Ayarlar kaydedilince config'teki canli degerleri tazele."""
    global LMSTUDIO_URL, BRAIN_MODEL, BRAIN_PROVIDER
    LMSTUDIO_URL = SETTINGS["brain_base_url"]
    BRAIN_MODEL = SETTINGS["brain_model"]
    BRAIN_PROVIDER = SETTINGS["brain_provider"]

# --- El: uygulama indeksi ---
INDEX_DB = DATA / "app_index.sqlite3"

# --- Agiz: Piper sesi (data/piper/*.onnx) ---
PIPER_DIR = DATA / "piper"
PIPER_DIR.mkdir(exist_ok=True)

def piper_voice() -> Path | None:
    voices = sorted(PIPER_DIR.glob("*.onnx"))
    return voices[0] if voices else None

def piper_config(voice: Path) -> Path:
    return voice.with_suffix(".onnx.json")

# --- Guvenlik modu ---
DEFAULT_MODE = SETTINGS.get("mode", "approve")

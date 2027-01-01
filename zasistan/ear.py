# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Kulak: mikrofondan bas-konuş kayıt + Whisper (ONNX, onnx-asr) ile Türkçe transkript.

Model dosyaları ~/.freefall/models altından paylaşılır (Freefall Voice ile aynı).
"""
import threading
import wave
from pathlib import Path

import numpy as np

from . import config

SR = 16000
_asr = None
_asr_which = None

def _load(which: str = "turbo"):
    global _asr, _asr_which
    if _asr is not None and _asr_which == which:
        return _asr
    import onnx_asr
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    opts.log_severity_level = 3
    _asr = onnx_asr.load_model("whisper", str(config.whisper_dir(which)),
                               quantization="quantized", sess_options=opts,
                               providers=["CPUExecutionProvider"])
    _asr_which = which
    return _asr

def _speech_gate(x: np.ndarray) -> bool:
    """Konuşma var mı? Yoksa Whisper hiç çağrılmaz — sessizlikte/gürültüde uydurma cümle üretir."""
    if len(x) < SR // 2:
        return False
    frame = SR // 50  # 20 ms
    n = len(x) // frame
    if n == 0:
        return False
    rms = np.sqrt(np.mean(x[: n * frame].reshape(n, frame).astype(np.float64) ** 2, axis=1))
    p95 = float(np.percentile(rms, 95))
    if p95 < 0.004:            # pratik sessizlik (mikrofon taban gürültüsü genelde altında)
        return False
    voiced_s = float(np.sum(rms > max(0.008, 0.25 * p95))) * (frame / SR)
    return voiced_s >= 0.25

def _clean_wave(x: np.ndarray) -> np.ndarray:
    """Sessizliği kırp; seviyeyi SADECE konuşma varsa ve yumuşakça yükselt (gürültüyü büyütme!)."""
    x = np.asarray(x, dtype=np.float32)
    if len(x) == 0:
        return x
    peak = float(np.max(np.abs(x)))
    if peak < 1e-4:
        return x
    idx = np.where(np.abs(x) > 0.03 * peak)[0]
    if len(idx):
        a = max(0, idx[0] - SR // 5); b = min(len(x), idx[-1] + SR // 5)
        x = x[a:b]
    peak2 = float(np.max(np.abs(x))) if len(x) else 0.0
    if 0 < peak2 < 0.25:                      # en fazla ~4x kazanç (12 dB), tepede 0.9'a değil
        x = x * min(4.0, 0.9 / peak2)
    return x.astype(np.float32)

# Whisper'ın sessizlikte/gürültüde uydurduğu tedbirli halüsinasyon kalıpları
_HALLUCINATION = ("altyazı", "izlediğiniz için teşekkür", "izlediğin için teşekkür",
                  "teşekkürler, izlediğiniz", "thank you for watching", "please subscribe",
                  "abone olmayı unutmayın", "bir sonraki videoda görüşmek", "müzik çalıyor")

def _is_hallucination(text: str) -> bool:
    t = text.lower().strip()
    return any(h in t for h in _HALLUCINATION)

# Whisper'a bağlam olarak verdiğimiz uygulama sözlüğü (İngilizce adların bozulmasını azaltır)
_PROMPT_WORDS = ["Steam", "Ollama", "Zemodel", "Chrome", "Discord", "Spotify", "LM Studio",
                 "Qwen", "Freefall", "Zasistan", "Not Defteri", "WhatsApp", "Telegram", "Zoom"]

def _prompt() -> str:
    try:
        from . import appindex
        names = appindex.top_names(40)
        words = _PROMPT_WORDS + [n for n in names if n not in _PROMPT_WORDS]
    except Exception:
        words = _PROMPT_WORDS
    return ", ".join(words[:50])

def transcribe_wave(wave_f32: np.ndarray, lang: str = "tr", which: str = "turbo") -> str:
    x = np.asarray(wave_f32, dtype=np.float32)
    if not _speech_gate(x):
        return ""
    asr = _load(which)
    x = _clean_wave(x)
    opts = {"language": lang} if lang else {}
    try:
        opts["initial_prompt"] = _prompt()
    except Exception:
        pass
    raw = str(asr.recognize(x, sample_rate=SR, **opts)).strip()
    if _is_hallucination(raw):
        return ""
    return correct_app_names(raw)

# Sık yanlış duymalar -> kanonik ad (örn. küçük model "Zasistan"ı "Azistan" duyuyor)
_CORRECTIONS = {
    "azistan": "Zasistan", "zasıstan": "Zasistan", "zasistana": "Zasistan'a",
    "sitim": "Steam", "sıteam": "Steam", "isteam": "Steam", "stıym": "Steam", "steamı": "Steam'i",
    "steam": "Steam", "ollama": "Ollama", "olama": "Ollama",
    "zemodel": "Zemodel", "zmodel": "Zemodel", "zemodıl": "Zemodel",
    "krom": "Chrome", "chrome": "Chrome", "kırom": "Chrome",
    "visper": "Whisper", "vapır": "Whisper",
    "firi": "Freefall", "firifol": "Freefall",
    "notpad": "Notepad", "notpet": "Notepad",
    "discord": "Discord", "diskord": "Discord", "spotify": "Spotify", "spotifay": "Spotify",
    "stam": "Steam", "stiym": "Steam", "vatsap": "WhatsApp", "telegıram": "Telegram", "zum": "Zoom",
    "oğlama": "Ollama",
    "payton": "Python", "vindovs": "Windows",
}

def correct_app_names(text: str) -> str:
    """Token token, bilinen uygulama adlarının sık yanlış duyuluşlarını düzelt."""
    import re as _re
    def repl(m):
        w = m.group(0)
        key = w.lower().strip("'’")
        # ekli hal: steam'i / ollama'yı -> gövdeyi düzelt, eki geri koy
        for suf in ("'i", "'ı", "'u", "'ü", "'yi", "'yı", "'yu", "'yu", "'ye", "'ya"):
            if key.endswith(suf):
                base = key[: -len(suf)]
                if base in _CORRECTIONS:
                    return _CORRECTIONS[base] + w[len(w) - len(suf):] if "'" in w else _CORRECTIONS[base]
        return _CORRECTIONS.get(key, w)
    return _re.sub(r"[A-Za-zÇĞİÖŞÜçğıöşü]+(?:'[A-Za-zÇĞİÖŞÜçğıöşü]+)?", repl, text)

def load_wav(path: str | Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        n = w.getnframes()
        raw = w.readframes(n)
        ch = w.getnchannels(); sr = w.getframerate()
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if sr != SR and len(x):
        idx = np.arange(int(len(x) * SR / sr)) * (sr / SR)
        x = np.interp(idx, np.arange(len(x)), x).astype(np.float32)
    return x

def transcribe_file(path: str | Path, lang: str = "tr", which: str = "turbo") -> str:
    return transcribe_wave(load_wav(path), lang, which)

def record_push_to_talk(prompt: str = "Konuş... bitirmek için Enter (vazgeçmek için Esc)") -> np.ndarray | None:
    """Enter'a basılana kadar mikrofondan kayıt al. Esc -> None."""
    import msvcrt
    import sounddevice as sd

    print(prompt)
    chunks: list[np.ndarray] = []
    stop = threading.Event()

    def cb(indata, frames, t, status):
        chunks.append(indata[:, 0].copy())

    with sd.InputStream(samplerate=SR, channels=1, dtype="float32", callback=cb):
        while not stop.is_set():
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch == "\r":
                    break
                if ch == "\x1b":
                    return None
            stop.wait(0.05)
    if not chunks:
        return None
    return np.concatenate(chunks)

def record_while_active(is_active, level_cb=None, max_s: float = 60.0, partial_cb=None) -> np.ndarray | None:
    """GUI için: is_active() False olana kadar kaydet. level_cb(0..1) ses seviyesini bildirir.
    partial_cb(np_sessiz_kopya) her ~1.5 sn'de birikmiş sesi bildirir (canlı transkript)."""
    import sounddevice as sd
    import time as _t
    chunks: list[np.ndarray] = []
    state = {"last_partial": 0.0}
    def cb(indata, frames, t, status):
        chunk = indata[:, 0].copy()
        chunks.append(chunk)
        if level_cb:
            try:
                level_cb(float(np.sqrt(np.mean(chunk.astype(np.float64) ** 2))))
            except Exception:
                pass
        if partial_cb and _t.time() - state["last_partial"] > 1.5 and sum(len(c) for c in chunks) > SR:
            state["last_partial"] = _t.time()
            try:
                partial_cb(np.concatenate(chunks))
            except Exception:
                pass
    start = _t.time()
    with sd.InputStream(samplerate=SR, channels=1, dtype="float32", callback=cb):
        while is_active() and (_t.time() - start) < max_s:
            _t.sleep(0.05)
    if not chunks:
        return None
    return np.concatenate(chunks)

def hear_once(lang: str = "tr", which: str = "turbo") -> str:
    wave = record_push_to_talk()
    if wave is None or len(wave) < SR // 5:
        return ""
    return transcribe_wave(wave, lang, which)

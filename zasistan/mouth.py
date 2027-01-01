# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Ağız: Piper (yerel TR ses) ile konuşma; ses yoksa Windows SAPI'ye düşer (en-US uyarısıyla).

Önemli: Beynin ürettiği metin olduğu gibi Piper'a verilmez. Yollar, URL'ler, JSON/markdown
artıkları, sayılar, kısaltmalar ve İngilizce özel adlar önce konuşulur Türkçe'ye çevrilir
(clean_for_speech) — yoksa TR ses bunları hece hece saçmalayarak okur.
"""
import re
import subprocess
import sys
import threading
import wave

from . import config

_playing = threading.Event()
_thread: threading.Thread | None = None

# --- Metni konuşulur hale getir -------------------------------------------------
_PHRASES = [
    (r"\bQwen3-VL-4B\b", "Kuen üç VL dört"), (r"\bQwen3-VL\b", "Kuen üç VL"),
    (r"\bQwen3-14B\b", "Kuen üç on dört"), (r"\bQwen3-4B\b", "Kuen üç dört"),
    (r"\bQwen2\.5\b", "Kuen iki buçuk"), (r"\bQwen2\b", "Kuen iki"),
    (r"\bLM\s*Studio\b", "El Em Stüdyo"),
    (r"\bLMS\b", "el em es"),
    (r"\bQwen3?-?VL\b", "Kuen üç VL"), (r"\bQwen\b", "Kuen"),
    (r"\bWhisper\b", "Visper"), (r"\bPiper\b", "Payper"), (r"\bFreefall\b", "Firi fol"),
    (r"\bOllama\b", "Ollama"), (r"\bZasistan\b", "Zasistan"),
    (r"\bNotepad\b", "Notpet"), (r"\bChrome\b", "Krom"), (r"\bGoogle\b", "Gugıl"),
    # Piper TR telaffuz testiyle doğrulanan yazımlar (Steam->"Stam" okunuyordu, "Stiym" doğru):
    (r"\bSteam\b", "Stiym"), (r"\bWhatsApp\b", "Vatsap"), (r"\bTelegram\b", "Telegıram"),
    (r"\bZoom\b", "Zum"), (r"\bDiscord\b", "Diskord"),
    (r"\bWindows\b", "Vindovs"), (r"\bPython\b", "Payton"), (r"\bGitHub\b", "Git hap"),
    (r"\bWi-?Fi\b", "vay fay"), (r"\bUSB\b", "yu es bi"),
    # Beyin ara sıra İngilizce kalıp yazarsa TR ses harf harf okumasın diye çevir
    (r"\bplease open\b", "lütfen aç"), (r"\bopening\b", "açılıyor"), (r"\bopened\b", "açıldı"),
    (r"\bnot found\b", "bulunamadı"), (r"\berror\b", "hata"), (r"\bplease\b", "lütfen"),
    (r"\bVRAM\b", "ekran kartı belleği"), (r"\bRAM\b", "bellek"),
    (r"\bCPU\b", "işlemci"), (r"\bGPU\b", "ekran kartı"),
    (r"\bGB\b", "gigabayt"), (r"\bMB\b", "megabayt"), (r"\bKB\b", "kilobayt"), (r"\bTB\b", "terabayt"),
    (r"\bAI\b", "yapay zekâ"), (r"\bPC\b", "bilgisayar"),
    (r"\bURL\b", "bağlantı"), (r"\bAPI\b", "uygulama arayüzü"),
]

_ONES = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]

def _num_tr(n: int) -> str:
    if n == 0:
        return "sıfır"
    if n < 0:
        return "eksi " + _num_tr(-n)
    parts = []
    if n >= 1_000_000:
        q, n = divmod(n, 1_000_000)
        parts.append((_num_tr(q) + " " if q > 1 else "") + "milyon")
    if n >= 1_000:
        q, n = divmod(n, 1_000)
        parts.append((_num_tr(q) + " " if q > 1 else "") + "bin")
    if n >= 100:
        q, n = divmod(n, 100)
        parts.append((_num_tr(q) + " " if q > 1 else "") + "yüz")
    if n >= 10:
        q, n = divmod(n, 10)
        parts.append(_TENS[q])
    if n:
        parts.append(_ONES[n])
    return " ".join(p for p in parts if p)

def _expand_numbers(text: str) -> str:
    def repl(m):
        s = m.group(0)
        if "," in s and "." in s:      # 1.234,5 veya 1,234.5
            return s
        if "," in s:                    # ondalık: 6,7 -> altı virgül yedi (TR kurallı; binlik ayracı sayılmaz)
            a, b = s.split(",")
            if len(b) == 3 and len(a) <= 3 and a != "0":
                return _num_tr(int(a + b))          # 1,234 binlik
            return _num_tr(int(a)) + " virgül " + " ".join(_ONES[int(d)] for d in b if d.isdigit())
        if "." in s and len(s.split(".")[-1]) == 3:   # 1.234 binlik
            return _num_tr(int(s.replace(".", "")))
        if "." in s:                    # 3.14 ondalık
            a, b = s.split(".", 1)
            return _num_tr(int(a)) + " virgül " + " ".join(_ONES[int(d)] for d in b if d.isdigit())
        return _num_tr(int(s))
    return re.sub(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+[.,]\d+|\d+", repl, text)

def clean_for_speech(text: str) -> str:
    """Beyin çıktısını Piper'ın düzgün okuyacağı sade Türkçe cümlelere çevir."""
    if not text:
        return ""
    t = text
    # Kod blokları ve URL'ler
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"https?://\S+|www\.\S+", " bağlantı ", t)
    # Windows yolları: sadece son bileşeni (klasör/dosya adı) söyle
    def _path_repl(m):
        p = m.group(0).rstrip(".,;:)")
        parts = [x for x in re.split(r"[\\/]+", p) if x]
        name = parts[-1] if parts else ""
        name = re.sub(r"\.[a-z0-9]{2,4}$", "", name)          # uzantıyı at
        name = re.sub(r"[-_]+", " ", name).strip()
        return f" {name} " if name else " "
    # Sürücü harfli yol (D:\...) veya harfle başlayan segmentler (/Apps/...) — /8 kesri yol değildir
    t = re.sub(r"[A-Za-z]:[\\/][^\s\"'<>]+|(?:[\\/][A-Za-z_][^\s\"'<>]*)+", _path_repl, t)
    # JSON artıkları: iç içe yapı kalmayana kadar katman katman sil + alan adı kalıntıları
    for _ in range(6):
        new = re.sub(r"\{[^{}]*\}|\[[^\[\]]*\]", " ", t)
        if new == t:
            break
        t = new
    t = re.sub(r'"(?:say|action|type|query|text|keys)"\s*:', " ", t)
    t = re.sub(r'"[a-z_]+"', " ", t)          # tırnaklı tek kelime kalıntıları (JSON anahtarı/değeri)
    # Markdown / semboller
    t = re.sub(r"[*_`#>~^|]+", " ", t)
    t = re.sub(r"^\s*[-•]\s*", "", t, flags=re.M)
    t = t.replace("…", ".").replace("...", ".")
    # Özel adlar ve kısaltmalar (sayıdan önce: "4B" gibi birimler bozulmasın)
    for pat, rep in _PHRASES:
        t = re.sub(pat, rep, t, flags=re.I)
    # Kesme işareti özel adları ikiye böldürüyor (Ollama'yı -> "oldamayı");
    # eki ayrı kelime gibi yazmak Piper'da doğru telaffuz ediliyor (testle doğrulandı).
    t = t.replace("'", " ").replace("’", " ")
    # % ve birimler (Türkçe: yüzde sayıdan ÖNCE gelir)
    t = re.sub(r"%\s*(\d+(?:[.,]\d+)?)", r"yüzde \1", t)
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*%", r"yüzde \1", t)
    # Rakam arası "/" -> bölü (6,7/8 gibi)
    t = re.sub(r"(\d)\s*/\s*(\d)", r"\1 bölü \2", t)
    # Saat formatı 14:30 -> "14 30" (sonra yazıya çevrilir; ":" arada kalırsa bozuk okunur)
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", r"\1 \2", t)
    # Sayıları yazıya çevir
    t = _expand_numbers(t)
    # Kalan semboller: tire/alt çizgi -> boşluk, parantez/tırnak at, diğerlerini sil
    t = re.sub(r"[-_/\\]+", " ", t)
    t = re.sub(r"[()\[\]{}<>\"“”‘’«»+*=]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    # Cümle sonu yoksa nokta koy; art arda noktaları tekle
    t = re.sub(r"\.{2,}", ".", t)
    if t and t[-1] not in ".!?":
        t += "."
    return t

def _play_wav(path: str):
    _playing.set()
    try:
        # Windows'un kendi oynatıcısı: sounddevice/PortAudio yolundaki takılmaları önler.
        # (Video incelemesinde aynı metnin wav'i temizken canlı sesin bozuk duyulması bunu işaret etti.)
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME)
        return
    except Exception:
        pass
    try:
        import sounddevice as sd
        with wave.open(path, "rb") as w:
            sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
            raw = w.readframes(n)
        import numpy as np
        x = np.frombuffer(raw, dtype=np.int16)
        if ch > 1:
            x = x.reshape(-1, ch)[:, 0]
        sd.play(x, samplerate=sr, blocking=True)
    finally:
        _playing.clear()

def speak_sync(text: str) -> str:
    """Temizlenmiş metni konuş. Döndürür: kullanılan kanal ('piper' | 'sapi').

    Denetim: Piper'a gerçekten giden metin ekrana + data/spoken.log'a yazılır;
    duyduğunuz şeyin kaynağı her zaman buradan doğrulanabilir.
    """
    cleaned = clean_for_speech(text)
    if cleaned != text.strip():
        print(f"[tts girdisi←] {text.strip()[:160]}")
    print(f"[tts girdisi→] {cleaned[:200]}")
    try:
        import time as _t
        with open(config.DATA / "spoken.log", "a", encoding="utf-8") as f:
            f.write(f"{_t.strftime('%H:%M:%S')} | {cleaned}\n")
    except Exception:
        pass
    text = cleaned
    if not text.strip():
        return "none"
    voice = config.piper_voice()
    if voice:
        wav = str(config.DATA / "_speak.wav")
        cfg = config.piper_config(voice)
        # length-scale 1.15: biraz yavaş = daha net telaffuz
        # KRİTİK: Piper alt süreci stdin'i ortam kodlamasıyla okur. PYTHONIOENCODING yoksa
        # Windows cp1254 ile okur, UTF-8 baytlar mojibake'e döner ve Türkçe harfler bozuk
        # (8 sn'lik çöp ses) üretilir. Bu yüzden alt sürece utf-8 zorunlu verilir.
        import os
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        r = subprocess.run([sys.executable, "-m", "piper", "-m", str(voice),
                            "-c", str(cfg), "-f", wav, "--length-scale", "1.15"],
                           input=text.encode("utf-8"), capture_output=True, env=env)
        if r.returncode == 0:
            try:
                import shutil
                shutil.copyfile(wav, config.DATA / "last_spoken.wav")  # kanıt: üretilen wav birebir saklanır
            except Exception:
                pass
            _play_wav(wav)
            return "piper"
    # Yedek: Windows SAPI (makinede sadece en-US Zira var — Türkçe bozuk okunabilir)
    ps = ("Add-Type -AssemblyName System.Speech; "
          "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          "$s.Rate=0; $s.Speak($args[0])")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps, text], capture_output=True)
    return "sapi"

def speak(text: str) -> threading.Thread:
    global _thread
    def run():
        try:
            speak_sync(text)
        except Exception as e:
            print(f"[tts hata] {e}")
    _thread = threading.Thread(target=run, daemon=True)
    _thread.start()
    return _thread

def wait_done(timeout: float | None = None):
    """TTS'in bitmesini bekle (mikrofon, asistanın kendi sesini duymasın diye şart)."""
    if _thread is not None and _thread.is_alive():
        _thread.join(timeout)

def stop_speaking():
    try:
        import sounddevice as sd
        sd.stop()
    except Exception:
        pass

def is_speaking() -> bool:
    return _playing.is_set()

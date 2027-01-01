# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Beyin: LM Studio yerel sunucusu (Qwen3-VL-4B) — metin + ekran görüntüsü.

Model ulaşılabilir değilse lms.exe ile sunucuyu/modeli otomatik başlatır.
Çıktı protokolü: {"say": "...", "action": {"type": "...", ...}}
"""
import base64
import io
import json
import subprocess
import time

import httpx

from . import config

SYSTEM = """Sen Zasistan'sın: bu bilgisayarda çalışan, Türkçe konuşan yerel bir asistansın.
Kullanıcının sesli komutunu yerine getirirsin. Her zaman TEK BİR JSON nesnesi döndür, başka metin yazma:
{"say": "<kullanıcıya söylenecek kısa Türkçe cevap>", "action": {"type": "<eylem>"}}
Eylem türleri:
- "none": sadece cevap ver (sohbet, soru, bilgi).
- "open_app": bir uygulama/dosya aç. {"type":"open_app","query":"<uygulama adı>"} — Kullanıcı bir şeyi "aç" dediğinde, varlığından emin olmasan bile HER ZAMAN bu eylemi üret; bulma işini araç yapar. "Açamam/bulamadım" deme, open_app üret.
- "look": ekran görüntüsüne bakıp anlat. {"type":"look"}
- "click": ekranda bir yere tıkla. {"type":"click","x":<0-1000>,"y":<0-1000>}
- "type": metin yaz. {"type":"type","text":"..."}
- "hotkey": tuş kombinasyonu. {"type":"hotkey","keys":["ctrl","s"]}
- "scroll": kaydır. {"type":"scroll","dy":-5}
Emin olmadığın tıklama koordinatı için önce "look" iste. Kısa ve net ol.
Bilmediğin şeyi UYDURMA: saat, hava durumu, haber, tarih gibi güncel/gerçek bilgiyi bilmiyorsan "Bunu bilmiyorum" de; asla tahminî değer söyleme.
Selamlaşmada doğal ol: kullanıcı "Nasılsın?" derse cevabın "İyiyim, teşekkürler. Sen nasılsın?" olsun; soruyu soruyla aynen yansıtma ("iyi miyim?" gibi).
"say" alanı SADECE konuşulacak sade Türkçe olsun: en fazla 2 kısa cümle; dosya yolu, URL, kod, markdown, parantez, kısaltma (GB, API gibi) ve İngilizce terim YAZMA; sayıları yazıyla yaz (ör. "altı virgül yedi gigabayt"); skor/pym puan gibi teknik detayları söyleme, sadece sonucu söyle (ör. "Zemodel bulundu, açayım mı?")."""

_ensured = False

def _headers():
    h = {"Content-Type": "application/json"}
    key = config.SETTINGS.get("brain_api_key", "")
    if key:
        h["Authorization"] = f"Bearer {key}"
    return h

def _api(path: str, timeout: float = 5.0):
    return httpx.get(config.LMSTUDIO_URL + path, timeout=timeout, headers=_headers())

def list_models() -> list[str]:
    """Saglayicinin /models listesindeki model kimlikleri (kullanici secimi icin)."""
    try:
        r = _api("/models", 10)
        if r.status_code == 200:
            return [m.get("id", "") for m in r.json().get("data", []) if m.get("id")]
    except Exception:
        pass
    return []

def server_up() -> bool:
    try:
        return _api("/models", 2).status_code == 200
    except Exception:
        return False

def ensure_server(wait_s: int = 30) -> bool:
    if config.BRAIN_PROVIDER != "local":
        return server_up()          # API saglayicisi: sunucu disarida, baslatma yok
    if server_up():
        return True
    if config.LMS_EXE.exists():
        from urllib.parse import urlparse
        _port = str(urlparse(config.LMSTUDIO_URL).port or 1234)
        subprocess.Popen([str(config.LMS_EXE), "server", "start", "-p", _port],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    for _ in range(wait_s):
        if server_up():
            return True
        time.sleep(1)
    return False

def loaded_models() -> str:
    if not config.LMS_EXE.exists():
        return ""
    try:
        r = subprocess.run([str(config.LMS_EXE), "ps"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=15)
        return r.stdout or ""
    except Exception:
        return ""

def ensure_model() -> bool:
    global _ensured
    if _ensured:
        return True
    if config.BRAIN_PROVIDER == "api":
        _ensured = server_up()
        return _ensured
    if not ensure_server():
        return False
    ps = loaded_models().lower()
    short = config.BRAIN_MODEL.split("/")[-1].lower()
    if short in ps or config.BRAIN_MODEL.lower() in ps:
        _ensured = True
        return True
    r = subprocess.run([str(config.LMS_EXE), "load", config.BRAIN_MODEL, "-y", "-c", "16384"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    _ensured = r.returncode == 0
    return _ensured

def _chat(messages: list, timeout: float = 300) -> str:
    r = httpx.post(config.LMSTUDIO_URL + "/chat/completions",
                   json={"model": config.BRAIN_MODEL, "messages": messages, "temperature": 0.4},
                   timeout=timeout, headers=_headers())
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"] or ""

def image_message(text: str, image_bytes_jpeg: bytes) -> list:
    b64 = base64.b64encode(image_bytes_jpeg).decode()
    return [{"role": "user", "content": [
        {"type": "text", "text": text},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
    ]}]

def ask(user_text: str, image_bytes_jpeg: bytes | None = None) -> dict:
    """Kullanıcı metnini beyne gönder, {'say':..., 'action':{...}} döndür (parse dayanıklı)."""
    if image_bytes_jpeg:
        msgs = [{"role": "system", "content": SYSTEM}] + image_message(user_text, image_bytes_jpeg)
    else:
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": user_text}]
    raw = _chat(msgs)
    return parse_action(raw), raw

def parse_action(raw: str) -> dict:
    """Ham çıktından {'say','action'} çıkar. Parse edilemezse HAM METNİ ASLA konuşturma:
    JSON parçaları/sistem kalıpları TTS'e giderse olmayan şeyler okunur. Onun yerine boş say döner."""
    dec = json.JSONDecoder()
    for i, ch in enumerate(raw):
        if ch != "{":
            continue
        try:
            obj, _ = dec.raw_decode(raw[i:])
        except Exception:
            continue
        if isinstance(obj, dict) and "say" in obj:
            obj.setdefault("action", {"type": "none"})
            return obj
    # Yedek: "say": "..." değerini tek başına yakala
    import re as _re
    m = _re.search(r'"say"\s*:\s*"', raw)
    if m:
        frag = raw[m.end():]
        endq = frag.find('"')
        if endq > 0:
            return {"say": frag[:endq].strip(), "action": {"type": "none"}}
    return {"say": "", "action": {"type": "none"}}

def jpeg_bytes(pil_image) -> bytes:
    buf = io.BytesIO()
    pil_image.convert("RGB").save(buf, format="JPEG", quality=80)
    return buf.getvalue()

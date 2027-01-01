# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Asistan döngüsü: dinle → (gör) → beyin → eylem (mode) → sesle raporla."""
import re

from . import brain, ear, mouth, tools

OPEN_HINT = re.compile(r"(aç|başlat|çalıştır|calistir)", re.I)
_OPEN_STOP = {"aç", "açar", "açarmısın", "açarmisin", "açabilir", "misin", "mısın", "musun", "müsün",
              "lütfen", "lutfen", "başlat", "başlatır", "çalıştır", "calistir", "uygulamayı",
              "uygulamasını", "programı", "programını", "şunu", "bunu", "i", "yi", "yi", "u", "yu"}

def _extract_open_query(text: str) -> str:
    t = text.lower().replace("'", " ").replace("’", " ")
    t = re.sub(r"[^a-z0-9çğıöşü ]+", " ", t)
    toks = [w for w in t.split() if w not in _OPEN_STOP]
    return " ".join(toks).strip()

def handle_text(text: str, mode: str, input_fn=input, speak: bool = True) -> dict:
    print(f"🗣️  Sen: {text}")
    # "ekrana bak / ekranda ne var" gibi komutlarda ekran görüntüsünü beyne ekle
    img = None
    low = text.lower()
    want_look = any(k in low for k in ("ekran", "gör", "gor", "bak", "ne var"))
    try:
        if want_look:
            img = tools.grab_screen()
            obj, raw = brain.ask(text, brain.jpeg_bytes(img))
        else:
            obj, raw = brain.ask(text)
    except Exception as e:
        obj = {"say": f"Beyne ulaşılamadı: {e}", "action": {"type": "none"}}

    say = obj.get("say", "")
    action = obj.get("action", {"type": "none"})
    result = {"ok": True, "say": say, "action": action}

    # Beyin eylem üretemediyse ve komut "aç" içeriyorsa indeks aracına düş (deterministik yedek)
    if action.get("type") == "none" and OPEN_HINT.search(text):
        query = _extract_open_query(text)
        if query:
            result = tools.tool_open_app(query, mode, input_fn)
            result["brain_say"] = say
            action = {"type": "open_app", "query": query}
    elif action.get("type") not in (None, "none"):
        if action["type"] == "look":
            img2 = tools.grab_screen()
            obj2, _ = brain.ask("Bu ekran görüntüsünde ne var? Kısa anlat.", brain.jpeg_bytes(img2))
            result = {"ok": True, "say": obj2.get("say", ""), "action": action}
        else:
            result = tools.execute(action, mode, input_fn)
            if result.get("say"):
                say = result["say"]
                result["brain_say"] = obj.get("say", "")

    final = result.get("say") or say
    if not final:
        final = "Anlayamadım, tekrar söyler misin?"
    if final:
        print(f"🤖 Zasistan: {final}")
        if speak:
            # Senkron konuş: mikrofon açıkken TTS çalarsa kendi sesini duyup yanlış anlar
            mouth.speak_sync(final)
    return result

def run_loop(mode: str = "approve", whisper: str = "turbo", lang: str = "tr"):
    print("Zasistan prototip — beyin hazırlanıyor...")
    if not brain.ensure_model():
        print("❌ LM Studio başlatılamadı / model yüklenemedi. 'zasistan check' çıktısına bak.")
        return
    print("Kulak (Whisper) hazırlanıyor...")
    try:
        ear._load(whisper)
    except Exception as e:
        print(f"⚠️ Whisper yüklenemedi ({e}); yine de metin modu çalışır.")
    mouth.speak_sync("Zasistan hazır. Dinliyorum.")
    print(f"\n— Bas-konuş modu ({mode}) —")
    print("   Konuşmak için Enter + konuş + Enter. Çıkış: Ctrl-C")
    print("   Not: Asistan konuşurken mikrofon kapalı sayılır; ses bitmeden konuşmaya başlama.")
    while True:
        mouth.wait_done()
        try:
            text = ear.hear_once(lang=lang, which=whisper)
        except KeyboardInterrupt:
            break
        if not text:
            print("(ses algılanamadı / anlaşılamadı — tekrar deneyin)")
            continue
        handle_text(text, mode)
    mouth.stop_speaking()
    print("Zasistan kapatıldı.")

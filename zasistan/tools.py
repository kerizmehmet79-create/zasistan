# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Göz + El araçları: ekran görüntüsü, uygulama açma, tıklama/yazma.

Güvenlik modu (kullanıcı seçer): dry (sadece söyler) | approve (sor) | live (yap)
"""
import time
from pathlib import Path

from . import appindex, config

def grab_screen(max_width: int = 1280):
    import mss
    from PIL import Image
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        img = Image.frombytes("RGB", shot.size, shot.rgb)
    if img.width > max_width:
        img = img.resize((max_width, int(img.height * max_width / img.width)))
    return img

def save_screen(path: str | None = None) -> Path:
    p = Path(path) if path else config.DATA / f"screen_{time.strftime('%H%M%S')}.png"
    grab_screen().save(p)
    return p

def _confirm(msg: str, mode: str, input_fn=input) -> bool:
    if mode == "live":
        return True
    if mode == "dry":
        print(f"[dry-run] {msg}")
        return False
    ans = input_fn(f"{msg} [Onaylıyor musun? Enter=evet / n=hayır] ")
    return ans.strip().lower() not in ("n", "no", "hayır", "h")

def find_app(query: str, limit: int = 5) -> list[dict]:
    return appindex.find(query, limit)

def tool_open_app(query: str, mode: str = "approve", input_fn=input) -> dict:
    hits = appindex.find(query, limit=5)
    if not hits:
        return {"ok": False, "say": f"'{query}' uygulamasını bulamadım. İndeksi yenileyebilirim."}
    top = hits[0]
    # Aynı puana yakın birden çok aday varsa ve mod live değilse ilkini onaya sun ama listeyi göster
    desc = f"'{top['name']}' bulunan yol: {top['path']} (skor {top['score']})"
    if len(hits) > 1 and hits[1]["score"] > top["score"] - 3:
        desc += "\nDiğer adaylar: " + "; ".join(f"{h['name']} → {h['path']}" for h in hits[1:3])
    if not _confirm(desc, mode, input_fn):
        # Konuşulacak metin kısa ve sade olmalı; yol/skor ekranada kalır (desc logda)
        return {"ok": False, "say": f"{top['name']} bulundu ama açmadım.",
                "candidates": hits}
    res = appindex.open_entry(top)
    return {"ok": True, "say": f"{top['name']} açıldı.", "candidates": hits, **res}

def tool_look(mode: str = "approve") -> dict:
    img = grab_screen()
    return {"ok": True, "image": img, "say": "Ekran görüntüsü alındı."}

def _rel_to_px(x: float, y: float):
    import pyautogui
    w, h = pyautogui.size()
    return int(x / 1000 * w), int(y / 1000 * h)

def tool_click(x: float, y: float, mode: str = "approve", input_fn=input) -> dict:
    px, py = _rel_to_px(x, y)
    if not _confirm(f"Ekranda ({px}, {py}) noktasına tıklanacak.", mode, input_fn):
        return {"ok": False, "say": "Tıklamadım."}
    import pyautogui
    pyautogui.click(px, py)
    return {"ok": True, "say": "Tıkladım."}

def tool_type(text: str, mode: str = "approve", input_fn=input) -> dict:
    if not _confirm(f"Şu metin yazılacak: {text!r}", mode, input_fn):
        return {"ok": False, "say": "Yazmadım."}
    import pyautogui
    pyautogui.write(text, interval=0.01)
    return {"ok": True, "say": "Yazdım."}

def tool_hotkey(keys: list[str], mode: str = "approve", input_fn=input) -> dict:
    if not _confirm(f"Tuş kombinasyonu: {'+'.join(keys)}", mode, input_fn):
        return {"ok": False, "say": "Tuş göndermedim."}
    import pyautogui
    pyautogui.hotkey(*[k.lower() for k in keys])
    return {"ok": True, "say": "Tuşları gönderdim."}

def tool_scroll(dy: int, mode: str = "approve", input_fn=input) -> dict:
    if not _confirm(f"Ekran {dy} birim kaydırılacak.", mode, input_fn):
        return {"ok": False, "say": "Kaydırmadım."}
    import pyautogui
    pyautogui.scroll(dy)
    return {"ok": True, "say": "Kaydırdım."}

def execute(action: dict, mode: str, input_fn=input) -> dict:
    """Beynin eylem JSON'unu ilgili araca bağla."""
    t = (action or {}).get("type", "none")
    if t == "open_app":
        return tool_open_app(action.get("query", ""), mode, input_fn)
    if t == "look":
        return tool_look(mode)
    if t == "click":
        return tool_click(float(action.get("x", 500)), float(action.get("y", 500)), mode, input_fn)
    if t == "type":
        return tool_type(str(action.get("text", "")), mode, input_fn)
    if t == "hotkey":
        return tool_hotkey(list(action.get("keys", [])), mode, input_fn)
    if t == "scroll":
        return tool_scroll(int(action.get("dy", -5)), mode, input_fn)
    return {"ok": True, "say": ""}

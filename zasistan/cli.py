# Bağımsız Doğu Türkistan · Filistin · Sudan · Somali · Küba · Ukrayna · İran
# Independent East Turkestan · Palestine · Sudan · Somalia · Cuba · Ukraine · Iran
"""Zasistan CLI.

  zasistan check                     ortam/model/GPU/mikrofon raporu
  zasistan index [--force]           uygulama indeksini kur/yenile
  zasistan find <sorgu>              indekste ara
  zasistan open <sorgu> [--mode M]   bul ve aç (M: dry|approve|live)
  zasistan screen                    ekran görüntüsü kaydet
  zasistan hear [--file x.wav]       mikrofondan (veya wav) Whisper transkript
  zasistan speak "<metin>"           sesli oku (Piper, yoksa SAPI)
  zasistan ask "<metin>" [--screen]  beyne tek soru (model JSON eylemiyle)
  zasistan loop [--mode M]           sesli asistan döngüsü (bas-konuş)
"""
import argparse
import importlib.util
import subprocess
import sys

from . import appindex, brain, config, ear, mouth, tools


def cmd_check(_):
    print("=== Zasistan ortam kontrolü ===")
    print(f"Python      : {sys.version.split()[0]}  ({sys.executable})")
    for m in ("sounddevice", "mss", "onnx_asr", "onnxruntime", "PIL", "numpy",
              "httpx", "pyautogui", "piper"):
        print(f"  {m:<12}: {'OK' if importlib.util.find_spec(m) else 'EKSİK'}")
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total",
                            "--format=csv,noheader"], capture_output=True, text=True, timeout=10)
        print(f"GPU         : {r.stdout.strip()}")
    except Exception:
        print("GPU         : nvidia-smi yok")
    for name, d in config.WHISPER_MODELS.items():
        print(f"Whisper {name:<6}: {'OK' if d.exists() else 'YOK'}  {d}")
    print(f"LM Studio   : {config.LMS_EXE} ({'OK' if config.LMS_EXE.exists() else 'YOK'})")
    print(f"  sunucu    : {'çalışıyor' if brain.server_up() else 'kapalı (gerekince otomatik başlar)'}")
    print(f"  model     : {config.BRAIN_MODEL}")
    v = config.piper_voice()
    print(f"Piper sesi  : {v if v else 'YOK (data/piper altına TR .onnx gerekli; değilse SAPI en-US)'}")
    age = appindex.index_age_days()
    print(f"Uygulama idx: {'var, yaş %.1f gün' % age if age is not None else 'yok — zasistan index'}")
    try:
        import sounddevice as sd
        print(f"Mikrofon    : {sd.query_devices(kind='input')['name']}")
    except Exception as e:
        print(f"Mikrofon    : hata ({e})")
    return 0


def cmd_index(a):
    n = appindex.build_index()
    print(f"İndeks kuruldu: {n} girdi → {config.INDEX_DB}")
    return 0


def cmd_find(a):
    hits = appindex.find(a.query)
    if not hits:
        print("Bulunamadı. 'zasistan index --force' deneyin.")
        return 1
    for h in hits:
        print(f"[{h['score']:5.1f}] {h['name']}  →  {h['path']}  ({h['kind']}/{h['source']})")
    return 0


def cmd_open(a):
    r = tools.tool_open_app(a.query, a.mode)
    print(r.get("say", ""))
    return 0 if r.get("ok") else 1


def cmd_screen(a):
    p = tools.save_screen(a.out)
    print(p)
    return 0


def cmd_hear(a):
    if a.file:
        text = ear.transcribe_file(a.file, which=a.model)
    else:
        text = ear.hear_once(which=a.model)
    print(text or "(boş)")
    return 0


def cmd_speak(a):
    ch = mouth.speak_sync(a.text)
    print(f"[kanal: {ch}] {a.text}")
    return 0


def cmd_ask(a):
    from . import assistant
    if not brain.ensure_model():
        print("❌ LM Studio / model hazır değil. Önce: lms server start + yükleme (otomatik denenir).")
        return 1
    assistant.handle_text(a.text, a.mode, speak=False)
    if a.screen:
        pass  # handle_text, komutta 'ekran' geçerse görüntüyü zaten ekler
    return 0


def cmd_loop(a):
    from . import assistant
    assistant.run_loop(mode=a.mode, whisper=a.model)
    return 0


def _cmd_gui():
    from . import gui
    gui.main()
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="zasistan", description="Zasistan — yerel sesli asistan prototipi")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check").set_defaults(fn=cmd_check)

    pi = sub.add_parser("index"); pi.add_argument("--force", action="store_true"); pi.set_defaults(fn=cmd_index)
    pf = sub.add_parser("find"); pf.add_argument("query"); pf.set_defaults(fn=cmd_find)
    po = sub.add_parser("open"); po.add_argument("query")
    po.add_argument("--mode", default="approve", choices=["dry", "approve", "live"]); po.set_defaults(fn=cmd_open)
    ps = sub.add_parser("screen"); ps.add_argument("--out"); ps.set_defaults(fn=cmd_screen)
    ph = sub.add_parser("hear"); ph.add_argument("--file"); ph.add_argument("--model", default="turbo")
    ph.set_defaults(fn=cmd_hear)
    psp = sub.add_parser("speak"); psp.add_argument("text"); psp.set_defaults(fn=cmd_speak)
    pa = sub.add_parser("ask"); pa.add_argument("text")
    pa.add_argument("--mode", default="dry", choices=["dry", "approve", "live"])
    pa.add_argument("--screen", action="store_true"); pa.set_defaults(fn=cmd_ask)
    pl = sub.add_parser("loop"); pl.add_argument("--mode", default=config.DEFAULT_MODE,
                                                 choices=["dry", "approve", "live"])
    pl.add_argument("--model", default="turbo"); pl.set_defaults(fn=cmd_loop)
    pg = sub.add_parser("gui"); pg.set_defaults(fn=lambda a: _cmd_gui())
    # (gui komutu aşağıda tanımlı _cmd_gui'yi kullanır)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())

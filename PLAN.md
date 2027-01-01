# Zasistan — Yerel Sesli Bilgisayar Asistanı: Uygulama Planı

**Amaç:** Tamamen yerelde çalışan; sesi dinleyen (STT), ekranı görüp anlayan (VLM),
bilgisayarı kontrol eden (tıklama/yazma/açma) ve sesle cevap veren (TTS) bir asistan.

**İlke:** Bulut/API anahtarı yok. Her şey localhost / bu makine.
(Not: Ollama'daki modellerin tamamı cloud manifesti — yerel ağırlık yok, bu yüzden beyin LM Studio'dan.)

---

## 1. Mimari — 5 parça

```
                 ┌─────────────────────────────────────────────┐
 Mikrofon ──────▶│ KULAK: Whisper (yerel ONNX)                 │
                 │  ~/.freefall/models/whisper-large-v3-turbo  │
                 │  (kuantize, ~1,1 GB, CPU, tr)               │
                 └──────────────┬──────────────────────────────┘
                                │ metin komutu
                                ▼
 Ekran ─────────▶│ GÖZ: mss ekran görüntüsü (küçültülmüş)     │
                 └──────────────┬──────────────────────────────┘
                                ▼
                 ┌─────────────────────────────────────────────┐
                 │ BEYİN: LM Studio (127.0.0.1:1234)           │
                 │  qwen3-vl-4b Q4_K_M + mmproj (2,5+0,8 GB)   │
                 │  → görür + planlar + eylem üretir (JSON)    │
                 └──────────────┬──────────────────────────────┘
                                │ eylem listesi
                                ▼
                 ┌─────────────────────────────────────────────┐
                 │ EL: Windows kontrol katmanı                 │
                 │  find_app / open_app, click / type / hotkey │
                 │  (güvenlik modu kullanıcı seçer: dry/Onaylı)│
                 └──────────────┬──────────────────────────────┘
                                │ sonuç / onay / hata
                                ▼
                 ┌─────────────────────────────────────────────┐
                 │ AĞIZ: Piper TTS Türkçe yerel ses            │
                 │  (SAPI'de TR ses yok — sadece en-US Zira)   │
                 └─────────────────────────────────────────────┘
```

### Parça kararları (envantere göre)

| Parça | Seçim | Neden / alternatif |
|---|---|---|
| Beyin | **Qwen3-VL-4B** (LM Studio) | Tek model hem görüyor hem konuşuyor; 3,3 GB, 8 GB VRAM'e rahat sığar. Inkling-2-Mini (18 GB) VRAM'i aşar, yedek bırakılır. Metin-only hız gerekirse Qwen3-4B-2507 ikinci model olabilir |
| Kulak | **Whisper-Turbo** (ONNX, mevcut) | Dosyalar zaten diskte; Freefall'da çalışıyor (onnx-asr). Küçük kardeşi Whisper-Small (0,25 GB) hız yedeği. Filee'deki ggml-base yedek |
| Göz | mss + PIL | Freefall venv'inde hazır; görüntüyü küçültüp base64 ile VLM'e gönder |
| El | Windows API / pyautogui katmanı | Eylemler JSON şemasıyla sınırlı; koordinatlar 0–1000 göreli |
| Ağız | **Piper (yerel TR ses)** | SAPI'de Türkçe yok; Piper tamamen offline. Edge-TTS bulut olduğu için elenir. Kokoro sonraki aşama kalite seçeneği |

### Uygulama indeksi + `find_app` / `open_app` aracı (EL'in ilk aracı)

Model yolu tahmin etmez. Önceden hazırlanmış bir **uygulama indeksi** üzerinde deterministik iki araç çalışır:

```
Kullanıcı: "Zemodel'i aç"
Model → find_app("zemodel") → adaylar (skorlu, örn. D:\Zemodel\sd-server.exe, E:\AI\Zemodel\...)
Model → open_app(<aday id>) → araç süreci başlatır; model terminale yol yazmaz
```

**İndeks kaynakları** (bütün disk değil — sadece çalıştırılabilirler):

| Kaynak | Ne verir |
|---|---|
| Başlat menüsü + Masaüstü `.lnk`'leri | Uygulama adı → hedef yol (en güvenilir, birincil kopya buradan) |
| Registry `App Paths` + Uninstall kayıtları | Kurulu programlar ve kurulum yolları |
| `PATH` + bilinen klasörler (`Program Files`, `E:\Apps`…) | Taşınabilir uygulamalar (Ollama, Comfy Desktop…) |
| Hedefli kök tarama (`.exe/.lnk/.bat/.cmd/.ps1`) | Yukarıdakilerin dışında kalanlar |

**Kurallar:**
- İndeks SQLite dosyasıdır (birkaç MB): ad, normalize ad, yol, tür (`exe/lnk/url/uwp`), kaynak, son görülme.
- Arama fuzzy'dir (Türkçe karakter + söyleyiş farkları tolere edilir); en çok kullanılan / kısayol tanımlı eşleşme öne çıkar. Aynı uygulamanın kopyaları (örn. Zemodel D: + E:) aday olarak döner, seçim model + güvenlik modu.
- Mağaza (UWP) uygulamaları `.exe` yolu yerine `shell:AppsFolder\<AUMID>` ile açılır.
- Açma terminale yazarak değil, `subprocess` (liste argümanı) ile yapılır — Türkçe karakterli yollarda kaçış sorunu ve komut enjeksiyonu riski olmaz.
- Sadece indekste kayıtlı ve uzantısı güvenli dosyalar açılır. Güvenlik modu bağlamı: `dry-run` sadece "buldum: yol" der, `onaylı` onay sorar, `onaysız` açar.
- İndeks tazeleme: başlangıçta eskiyse arka planda, aramada bulunamazsa o an hedefli tarama + indeksi güncelleme, elle `zasistan index refresh`.

## 2. Ortam notları (ölçüldü)

- GPU: RTX 4060 Laptop, 8 GB VRAM — Qwen3-VL-4B Q4_K_M + mmproj sığar
- LM Studio şu an çalışmıyor → Zasistan, `lms.exe server start` + model yüklemeyi kendisi yapacak (Freefall-Voice.ps1'deki desen)
- Sistem Python 3.11'de gerekli kütüphaneler yok; Freefall venv (Python 3.13) içinde
  `sounddevice, mss, onnxruntime, onnx-asr, freefall` mevcut → Zasistan'a kendi `.venv`'i (3.12/3.13) açılacak,
  model dosyaları `~/.freefall/models`'den paylaşılacak (tekrar indirme yok)
- Yeni kurulacaklar: `httpx/requests` (LM Studio API), `pyautogui` veya win32 input katmanı, Piper binary + TR ses

## 3. Güvenlik (kontrol katmanı için şart)

Güvenlik modu **kullanıcı tarafından seçilir** (başlangıçta ve/veya ayardan değiştirilebilir):

1. **Üç mod:** `dry-run` (sadece plan gösterir, tıklamaz) · `onaylı` (canlı eylem öncesi sesli/ekran onayı) · `onaysız` (komut duyulduğu anda uygular). Varsayılan başlangıç: `onaylı`.
2. **Acil durdurma:** Çift Esc (Freefall deseni) her modda her şeyi keser.
3. **Sınırlı eylem uzayı:** Sadece tanımlı eylemler; keyfi kod çalıştırma yok.
4. **Adım sınırı:** Görev başına azami eylem adımı (örn. 15), her adımda yeni ekran görüntüsü.
5. Her eylem loglanır (ne, ne zaman, hangi koordinata).

## 4. Fazlar ve kabul kriterleri

| Faz | İş | Kabul testi |
|---|---|---|
| 0 | Bu planın onayı + kararlar | (burası) |
| 1 | `.venv` kurulumu, bağımlılıklar, proje iskeleti, config (model yolları otomatik algılama) | `zasistan --check` yeşil: ortam/model/GPU raporu |
| 1.5 | **Uygulama indeksi:** kaynaklardan tarama (Başlat/Masaüstü .lnk, Registry App Paths + Uninstall, PATH, bilinen klasörler), SQLite indeks, `find_app` fuzzy arama | `zasistan find zemodel` ve `zasistan find ollama` doğru adayları skor sırasıyla döner; indeks tazeleme çalışır |
| 2 | Kulak: bas-konuş ile mikrofondan 16 kHz kayıt + Whisper-Turbo TR transkripte | Türkçe örnek cümle doğru yazıya dökülür; "turbo" modeli RAM'de sıcak kalır |
| 3 | Beyin: LM Studio'yu otomatik başlat + Qwen3-VL-4B yükle, metin sohbet | `lms` üzerinden canlı sohbet; VRAM/doluluk raporu |
| 4 | Ağız: Piper + TR ses indir, konuşma testi, araya girme (barge-in) kapısı | Türkçe cümle sesli okunur; uzun cevapken yeni komut keser |
| 5 | Göz: ekran görüntüsü al, küçült, VLM'e sor | "Ekranda ne var?" sorusuna doğru betimleme |
| 6 | El (dry-run): eylem JSON şeması + koordinat doğrulama (işaretli ekran görüntüsüyle); ilk araçlar `find_app` + `open_app` (indeks üzerinden, subprocess ile açma) | Planlanan tıklama noktaları ekran görüntüsünde doğru yerde işaretlenir; "X'i aç" komutu dry-run'da doğru yolu bulur |
| 7 | **MVP döngüsü:** sesli komut → gör → planla → (onay) → uygula → yeniden gör → sesle raporla | Örnek görevler: "Zemodel'i aç" (indeks aracıyla) ve "Not defterini aç, şu metni yaz" — onaylı modda tamamlanır |
| 8 | Sertleştirme: wake-word modu, durum paneli (overlay), loglar, oto-kapanma, hata toparlama | 10 dakikalık kesintisiz oturum, Esc ile anında duruş; iki tetikleme modu da çalışır |
| 9 | Sonraki: kalabalık görev hafızası, tray ikonu, alternatif TTS kalitesi | — |

## 5. Bilinen riskler

- **VLM koordinat hassasiyeti:** Qwen3-VL iyi ama kusursuz değil → Faz 6 dry-run doğrulaması şart, canlıya onaysız geçilmez.
- **STT gecikme:** Turbo onnx CPU'da — ilk yükleme birkaç sn, sonra warm. Small yedeği hazır.
- **Piper TR ses kalitesi:** Faz 4'te birden fazla TR aday ses dinlenecek, en iyisi seçilecek.
- **LM Studio tek model:** Aynı anda ikinci ağır model VRAM'i zorlar; beyin tek modelle başlar.
- **Uygulama indeksi güncelliği/kopyalar:** Aynı uygulamanın birden çok kopyası olabilir (Zemodel D:+E: gibi) → kısayol tanımlı yol birincil, diğerleri aday; indeks eskiyse aramada bulunamama durumunda hedefli tarama ile kendini onarır. Model rastgele .exe çalıştıramaz — sadece indeksli + güvenli uzantılı yollar.

## 6. Verilen kararlar (30 Ara 2026)

1. **Beyin:** Qwen3-VL-4B tek model (Q4_K_M + mmproj). İkinci model yok.
2. **Ağız:** Piper yerel Türkçe ses.
3. **Kontrol güvenliği:** Mod kullanıcı seçimi — `dry-run` / `onaylı` / `onaysız` arasında geçiş baştan/ayardan yapılır. Varsayılan: `onaylı`.
4. **Tetikleme:** İki mod da olacak, kullanıcı seçer — **bas-konuş** ve **sürekli dinleme + wake word**. Başlangıç varsayılanı: bas-konuş.
5. **Uygulama indeksi:** Evet — bütün disk değil, çalıştırılabilirler/kısayollar indekslenir (SQLite); model `find_app` ile bulur, `open_app` ile subprocess üzerinden açar. Faz 1.5'te inşa edilir, Faz 6'da EL'in ilk aracı olur.

Bu kararlarla Faz 1'e başlanabilir.

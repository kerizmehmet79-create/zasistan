# Zasistan — Arayüz Tasarım Planı (Cam Tasarımı)

**Karar:** Terminal yok. Uygulama, ekranın **üst-ortasında cam bir hap (pill)** olarak yaşar;
çalışırken **alt köşelerden mavi ışıma** yayar. Dil: Zlauncher Beta2.9.8 cam tasarım sistemi.

---

## 1. Zlauncher'dan alınan tasarım anlayışı

Zlauncher (Masaüstü\Zlauncher) incelendi — `zlauncher/theme.py`, `design.py`, `assets/art/` altındaki cam görseli, AGENTS.md notları:

| Kural | Zlauncher karşılığı | Zasistan'a uyarlama |
|---|---|---|
| Tek mavi hue ekseni | zemin `#071324` → kart `#0E2240` → vurgu `#0A84FF` (sistem mavisi), sadece WARN/DANGER anlamsal | Aynen: ışıma ve tüm durum renkleri bu eksende |
| Cam materyal | GlassPanel: fill %22, border %18, highlight %10; statik PIL görsel (üstte ince ışık + kıl kenar) | Hap ve panel aynı cam tarifiyle |
| Performans | Kare başına blur yok; cam önceden render; tween ≤12 kare | Işıma gradyanları önceden render PNG; animasyon 30 fps tavanlı |
| Hareket durum anlatır | 120–220 ms ease-out; süs yok (dönen ışıklar kaldırıldı) | Her hareket bir durumu bildirir (dinliyor/düşünüyor/konuşuyor) |
| Tipografi | 11 px altı yok; gövde 12–14, H1 28; Segoe UI Variable | Aynı ölçek, aynı font ailesi |
| Izgara | 8 px step; radius sm8 md12 lg20 xl28 | Hap radiusu tam yuvarlak (pill), panel lg20 |
| İkonlar | Tek aile, 16/18 px, şeffaf PNG (`assets/icons` deseni: 38 ikon) | Zasistan'a özel küçük set, aynı stil (çizgi ikonlar) |
| Ekran başına tek odak | Büyük tek sahne, sakin arayüz | Ekranın tek kalıcı öğesi üst hap; gerisi nefes alıyor |

## 2. Konsept: "Cam Hap + Köşe Işıması"

```
┌────────────────────────────── ekran ──────────────────────────────┐
│                    ╭───────────────────╮                          │
│                    │  ◉  Zasistan      │   ← üst-ortada cam hap   │
│                    ╰───────────────────╯     (her zaman üstte)    │
│                                                                     │
│                                                                     │
│        (genişleyince cam panel hapın altında açılır)               │
│                                                                     │
│  ╭─╮                                                     ╭─╮      │
│  │▓│  mavi ışıma (sol alt)                  mavi ışıma  │▓│      │
│  ╰─╯                                                     ╰─╯      │
└─────────────────────────────────────────────────────────────────────┘
```

### Hap durumları (Dynamic Island mantığı)

| Durum | Hap görünümü | Anlamı |
|---|---|---|
| **Boşta** | Küçük hap, soluk nabız noktası | Dinlemeye hazır (bas-konuş bekliyor) |
| **Dinliyor** | Hap genişler, ses seviyesi dalgası (canlı waveform) | Mikrofon aktif — mavi nabız sesle senkron |
| **Düşünüyor** | Üst kenarda ince sheen ışık kayar | Beyin cevap üretiyor |
| **Konuşuyor** | Waveform çubukları TTS ile birlikte hareket eder | Sesli cevap gidiyor |
| **Eylem istiyor** | Hap genişler: "Zemodel'i açayım mı? [Evet] [Hayır]" | Onay modu kartı (sesli evet/hayır da kabul) |
| **Hata** | Kısa amber flaş + mesaj | Anlamlı tek uyarı rengi |

### Köşe ışıması

- Alt sol + alt sağ köşede, ekrana **tık-geçişli** (click-through) mavi radyal ışıma
- Çalışma durumunda **nefes alır**: dinlerken ses seviyesine, konuşurken dalga genliğine tepki verir; boşta çok soluk sabit
- Önceden render edilmiş gradyan PNG şeritleri (kare başına hesap yok) — Zlauncher perf kuralı
- Ayar: ışıma yoğunluğu (Kapalı / Soluk / Normal / Güçlü), "hareketleri azalt" seçeneği

### Genişleyen panel (hap'a tıklayınca)

- Son konuşmalar (kullanıcı/asistan satırları, Zlauncher liste ritmi)
- Durum satırı: beyin hazır mı, model adı, mikrofon, **güvenlik modu** (dry/onaylı/live — segment kontrol)
- Büyük tek birincil eylem: **"Konuş"** butonu (basılı tut = bas-konuş)
- İkincil: Durdur, Mod, Ayarlar, Kapat (küçült = hap'a döner)

## 3. Teknik yol

| Katman | Seçim |
|---|---|
| Çerçeve | **Tkinter + Canvas** (Zlauncher ile aynı yığın; hazır desenler: GlassPanel, tween, events queue) — hızlı prototip |
| Cam efekti | Gerçek backdrop-blur Tkinter'da yok → Zlauncher deseni: statik PIL cam dokusu (gradyan + üst ışık + kıl kenar). İstenirse Düzey 2'de Windows Acrylic denemesi (ctypes `SetWindowCompositionAttribute`) |
| Işıma penceresi | Tek tam ekran şeffaf, click-through (`WS_EX_TRANSPARENT`), köşe gradyan PNG'leri |
| Durumlar arası köprü | Mevcut `assistant` döngüsü olay üretir (`queue`), UI ana thread'den okur — Zlauncher `events.put` deseni |
| Görseller | **LM Studio `127.0.0.1:1234/v1/images/generations`** (Zlauncher `tools/make_capes.py` deseni): hap kimlik görseli (orb), cam arka plan sanatı (cam dokusu tarzı). Not: FLUX/SD yüklemek için beyin modeli o an boşaltılıp geri yüklenir (8 GB VRAM) — üretim tek seferlik, sonradan dosyalar kullanılır |
| İkonlar | Çizgi ikon seti (16/18 px PNG, şeffaf) — Zlauncher `assets/icons` deseni |

## 4. Fazlar

| Faz | İş | Kabul |
|---|---|---|
| D0 | Bu planın onayı | — |
| D1 | Token katmanı (Zlauncher cam paleti kopyası) + cam hap iskeleti (frameless, always-on-top, sürüklenebilir) | Hap ekran üst-ortada cam dokusuyla görünür |
| D2 | Durumları: boşta/dinliyor (waveform)/düşünüyor (sheen)/konuşuyor + köşe ışıması (nefes alan gradyan) | Her durum görsel olarak ayırt edilir, 60 fps bütçesi aşılmaz |
| D3 | Panele genişleme + Konuş/Durdur/Mod kontrolleri; `assistant` döngüsüne durum olaylarıyla bağlama | Terminalsiz tam tur: hap→konuş→dinle→cevapla→onay |
| D4 | LM Studio ile görsel üretimi: orb kimlik + arka plan sanatı → `assets/art/` | Üretilen görseller hap/panelde |
| D5 | Cila: acrylic denemesi, çoklu monitör (v1 birincil ekran), ekran görüntüsüyle karşılaştırma döngüsü (Zlauncher capture deseni) | Yan yana karşılaştırma görseli |
| D6 | Paketleme: tek exe (PyInstaller, Zlauncher spec deseni) + masaüstü kısayolu | Çift tıkla çalışır, terminal açılmaz |

**Kabul kuralı (Zlauncher deseni):** Her faz ekran görüntüsüyle doğrulanır; "tasarım hissi" öznel değil, yan yana görsel karşılaştırmayla ölçülür.

## 5. Verilen kararlar (31 Ara 2026)

1. **Teknoloji:** Tkinter — Zlauncher yığını (GlassPanel/tween desenleri taşınır); cam efekti statik doku ile. Acrylic ayrı bir D5 denemesi olarak kalır.
2. **Köşe ışıması:** Duruma göre tepki verir — boşta soluk, dinlerken ses seviyesine, konuşurken dalgaya senkron nefes.
3. **Hap etkileşimi:** Tıklayınca genişler (hover ile açılmaz).

Bu kararlarla D1'e başlanabilir.

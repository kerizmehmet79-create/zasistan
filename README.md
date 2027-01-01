# Zasistan

![Demo](docs/demo.gif)

Yerel çalışan, sesle konuşan, ekranı görüp bilgisayarı kontrol eden bir masaüstü asistanı (Windows).

Ekranın üst-ortasında cam bir hap (pill) olarak yaşar: orb'u basılı tutup konuşursunuz, o dinler, görür, planlar, uygular ve sesle cevap verir. Alt köşelerden yayılan mavi ışıma durumu canlı gösterir.

## Özellikler

- **Kulak:** Yerel Whisper (ONNX) ile Türkçe konuşma → metin. Sessizlikte uydurma üretmeyen konuşma kapısı + halüsinasyon filtresi.
- **Beyin:** Model dikte edilmez — **Yerel (LM Studio)** veya herhangi bir **OpenAI uyumlu API** seçilebilir; model listesi sunucudan çekilir, API anahtarı arayüzden girilir.
- **Göz:** Ekran görüntüsü VLM'e gider ("Ekranda ne var?" sorusu).
- **El:** Uygulama indeksi (2098 giriş taranır, hedefte otomatik kurulur) üzerinden `find_app` / `open_app`, tıklama, yazma, tuş kombinasyonu, kaydırma. Güvenlik modu: **Kuru / Onaylı / Canlı**.
- **Ağız:** Piper yerel Türkçe ses (tr_TR-dfki-medium); beyin metni konuşmaya uygun Türkçe'ye çevrilerek okunur.
- **Arayüz:** Cam tasarımı — morphing hap, durum waveform'u, cam butonlar, sohbet balonları, köşe ışıması, hareket azaltma seçeneği.

## Kurulum

Gereksinim: Windows 10/11, Python 3.12/3.13.

1. `install.bat`'e çift tıklayın (sanal ortam + paketler + Whisper küçük model + Piper sesi indirilir).
2. `baslat.bat` ile başlatın (terminal açılmaz).

> GPU şart değil; model indirmek ve ilk kurulum için internet gerekir. Çalışma anında her şey yereldir (API sağlayıcısı seçerseniz yalnızca o adrese gidilir).

## Beyin modeli seçimi

Ayarlar (hap panelindeki dişli simgesi):

- Sağlayıcı: Yerel (LM Studio) / API
- Adres: örn. `http://127.0.0.1:1235/v1` (yerel) veya servis adresiniz
- API anahtarı: gerekirse (alan yıldızlı saklanır)
- Model: "Modelleri listele" → tıklayarak seçin veya elle yazın
- Whisper: Turbo / Küçük

Ayarlar `data/settings.json` dosyasına kaydedilir (repoya dahil değildir).

## İpucu: görsel sunucusu aynı anda

Görsel üretim sunucunuz (örn. stable-diffusion.cpp `sd-server`, varsayılan port **1234**) çalışıyorsa beyin adresini **1235** yapın; ikisi aynı anda çalışır.

## Proje yapısı

```
zasistan/        Uygulama paketi (ear/brain/mouth/tools/appindex/gui/cli)
assets/art/      Arayüz görselleri (orb, panel camı)
tools/           make_art.py, download_whisper.py, download_piper.py, assemble_b1.py
data/            Çalışma verileri (gitignore'da; hedefte oluşur)
install.bat      Kurulum
baslat.bat       Başlatıcı (terminalsiz GUI)
```

## Gizlilik

- Konuşma, ekran görüntüsü ve komutlarınız makinenizden çıkmaz (API sağlayıcısı seçmediğiniz sürece).
- API anahtarları yalnızca `data/settings.json` içinde saklanır; repoya girmez.
- Telemetri yok.

## Lisans

MIT — detay için [LICENSE](LICENSE). Üçüncü taraf ses modeli (Piper `tr_TR-dfki-medium`) repoya dahil değildir; kurulumda resmi kaynaktan (`rhasspy/piper-voices`) indirilir.

Diğer ürün adları ilgili sahiplerinin ticari markalarıdır; bu proje onlarla bağlantılı değildir, yalnızca yerel modellerle çalışmak üzere tasarlanmıştır.

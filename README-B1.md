# Zasistan B1

Yerel çalışan, sesle konuşan, ekranı görüp bilgisayarı kontrol eden asistan — **taşınabilir sürüm**.

## Kurulum (Windows)

1. `install.bat`'e çift tıklayın (Python 3.12/3.13 gerekir — yoksa kurulum sizi yönlendirir):
   - Sanal ortam + paketler kurulur
   - Küçük Whisper modeli iner (~260 MB); Turbo için: `.venv\Scripts\python.exe tools\download_whisper.py --turbo`
2. `baslat.bat` ile başlatın (terminal açılmaz).

## Beyin modeli — siz seçersiniz

Model dikte edilmez. Hapın panelindeki **Ayarlar** bölümünden:

- **Sağlayıcı:** `Yerel (LM Studio)` veya `API`
- **Adres:** LM Studio için `http://127.0.0.1:1235/v1` (1234 görsel sunucunuz için ayrılabilir), API için servis adresiniz
- **API anahtarı:** gerekirse girin (yerelde boş bırakın)
- **Model:** "Modelleri listele" ile sunucudaki modelleri çekin, birini tıklayın ya da elle yazın
- **Whisper:** Turbo (daha doğru) / Küçük (daha hızlı)

Ayarlar `data/settings.json` dosyasına kaydedilir; bu klasörü kopyalayan herkes kendi ayarlarıyla çalışır.

## Kullanım

- Üst-ortadaki cam hap: mini durum göstergesi
- **Orb'u basılı tut** = konuş, bırak = gönder · Kısa tık = panel · Sürükle = taşı
- Panel: sohbet balonları, **Konuş** düğmesi, mod seçimi (Kuru / Onaylı / Canlı), ışıma + hareket azaltma anahtarları
- Onay gereken eylemde kart çıkar: **Evet / Hayır** (veya sesle "evet")
- `Esc` = konuşmayı durdur

## Notlar

- İlk açılışta uygulama indeksi (2098 giriş bu makinede) sizin bilgisayarınızda otomatik kurulur.
- Görsel üretim için 1234'teki kendi sunucunuzu kullanırsanız beyin adresini 1235 yapın (Ayarlar'da hazır).
- GPU yoksa da çalışır (daha yavaş); 16K bağlam düşük VRAM'de sorun çıkarırsa LM Studio ayarından kısın (uygulama tarafında sabit 16384 ile yükler).
- İnternet yalnızca ilk kurulum + model indirmede gerekir; çalışma anında her şey yereldir (API sağlayıcısı seçerseniz o adrese gider).

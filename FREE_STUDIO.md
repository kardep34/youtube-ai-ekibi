# VORTEX 360 — ücretsiz üretim ve teslim

Mevcut beş bot, Google ücretsiz kullanım kontrolü, Algenib ses seçimi ve panel
şifresi korunur. Yeni ücretli servis, ödeme hesabı, abonelik veya ücretli yedek
model eklenmez. Botların yeni kuralları ek API çağrısı yapmaz.

## İçerik ve kurgu

- Beş bot aynı editoryal kuralları kullanır: onaylı metin, kaynak belirsizliği,
  gerçek kişi kimliği, dönem ve görsel tutarlılık, telaffuz, kısa altyazı,
  yanıltıcı olmayan başlık ve mevcut VORTEX 360 kapanışı.
- Görülmemiş medya için izleme/dinleme onayı veya profesyonellik sertifikası
  üretmemeleri istenir. Bu talimatlar olgusal doğrulamanın yerine geçmez.
- Konu, ses ve süre projeye göre değişir. Botlar kullanıcı istemeden konu veya
  ses seçimini değiştirmez. Model hatası ve kota hatası otomatik tekrarlanmaz;
  başarısız kuyruk görevleri kullanıcının tekrar denemesiyle çalışır.
- Yerel FFmpeg, fotoğraf ve klipleri 24 fps sabit zaman çizelgesinde birleştirir.
  Fotoğraflara yumuşak kamera hareketi ve ortadan kırpılan tam ekran kadraj
  varsayılandır. Tüm görseli koruyan kenar boşluklu kadraj ayrıca seçilebilir.
- Kısa klipler kullanıcı döngüyü açıkça seçmedikçe sessizce tekrarlanmaz.
  Bu durumda sahne süresi kısaltılmalı veya yeterli video yüklenmelidir.
- Ana çıktı seçilen formatın tam çözünürlüğüdür. Hızlı önizleme ayrıca seçilir.
  Kaynak çözünürlüğünü yükseltmek kayıp ayrıntıyı geri getirmez.
- Anlatım süresi ile planın toplamı arasında 0,12 saniyeden fazla fark varsa
  üretim durur. Kareler toplam sahne süresi üzerinden yuvarlanır; her sahnede
  ayrı yuvarlamanın biriken kayması önlenir.
- Son çıktı tüm kareler çözülerek kontrol edilir. Kare sayısı veya ses-görüntü
  süresi uyuşmuyorsa tamamlandı sayılmaz. Bu kontrol telaffuzu, gerçekleri,
  yüz tutarlılığını veya estetik kaliteyi otomatik onaylamaz.

## İndirme ve kurtarma

- Görev kuyruğundaki **Oturum görevlerini indir** dosyası, **İndirilmiş görevleri
  geri yükle → Görev yedeğini aç** ile yeniden açılır. Başarılı bot sonuçları
  korunur; eksikler yalnızca çalıştırma düğmesine basılınca üretilir. Mevcut
  aynı görev yedekle değiştirilmez. Yedek ses veya kaynak medya içermez;
  kendiliğinden kalıcı kayıt yapılmaz.
- Kuyruk botları önceki rollerin başarılı sonuçlarını alır. Kota veya erişim
  hatasında kalan bot istekleri durur; güvenli hata nedeni gösterilir. Ses
  üretiminde 401/403/429 yanıtları yedek modele otomatik geçişi durdurur.
- Başarısız bir yeni üretim, son başarılı çıktıyı silmez. Sonuç, geçici render
  klasörü kapandıktan sonra oturumun sahip olduğu ayrı klasörde kalır.
- MP4 ve ZIP aynı anda büyük byte kopyaları halinde tutulmaz. İndirmeler istek
  anında hazırlanır; indirme tıklaması uygulamayı yeniden çalıştırmaz.
- ZIP yalnız istendiğinde hazırlanır. MP4, proje JSON'u, SRT, kaynak metni ve
  teknik rapor içerir. Kaynak fotoğraflar/klipler ve özgün ses dosyaları ZIP'e
  gömülmez; yeniden kurgu için kaynak medyalar ayrıca saklanmalıdır.
- **İndirilmiş videoyu veya paketi yeniden aç** alanı, kaydedilmiş MP4 veya
  ZIP'teki tamamlanmış videoyu yeniden üretim ve kota harcamadan açar.
- MP4 teslimi/kurtarması en fazla 180 MB, ZIP yüklemesi 200 MB'dır. Büyük
  çıktılarda daha küçük bir önizleme alınabilir veya aynı kod yerelde çalışır.
- **Sunucu oturumu ve diski kalıcı arşiv değildir.** Oturum kopması, çıkış veya
  sunucu yeniden başlatılması dosyaları silebilir. MP4'ü veya kurtarma ZIP'ini
  cihazınıza indirin. Kalıcı bulut depolama yapılandırılmamıştır; varmış gibi
  bağlantı verilmez. Sohbetteki geçici dosya bağlantıları panelin arşivi değildir.

## Ücretsiz kullanım

Gemini anahtarının gerçek projesinde bağlı faturalandırma hesabı bulunmadığı,
salt okunur Google yetkisiyle her üretim öncesi doğrulanır. Yetki yoksa, hesap
bağlıysa veya durum belirsizse üretim durur. Başarılı kontrol ücretsiz kota,
model erişimi veya bölgesel uygunluk garantisi değildir. Ayrıntılar: REPAIR.md.

NASA ve Wikimedia Commons katalog araması; Pexels, YouTube Ses Kitaplığı,
Shotcut ve Audacity bağlantıları korunur. Sonuç seçmek kullanım haklarını
kendiliğinden doğrulamaz. Telif/atıf incelemesi ve uygun kaynak seçimi gerekir.
Pexels bağlantısı otomatik video üretim API'si veya ChatGPT eklentisi değildir.

## Kurulum ve kontrol

Streamlit Community Cloud mevcut requirements.txt ve packages.txt dosyalarını
kullanır. FFmpeg ve DejaVu fontları gerekir. Mevcut Google ayarları korunur;
yeni anahtar, ödeme veya ilave hesap gerekmez. Yetkilendirme akışı değişmez.

```sh
python -m pip install -r requirements.txt pytest
python -m pytest -q
streamlit run app.py
```

Testler gerçek Google isteği yapmaz. Ücretsiz bulutta sınırsız üretim, premium
AI hareketli video üretimi veya her konuda kendiliğinden profesyonel sonuç
vaat edilmez. Güçlü kaynak medya, anlatım ve son izleme kontrolü gereklidir.

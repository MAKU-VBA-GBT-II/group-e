# RetailE (Grup E) – Canlı Demo ve Ortak Anlatıcı Rehberi

Öğretim elemanının bilgisayarında yapılacak canlı demo için uçtan uca çalışma akışıdır.

## 1. Tek Komutla Başlatma ve ACP Aracı Seçimi
- Depo kök dizininde `python baslat.py` komutu çalıştırılır.
- İlk çalıştırmada izole `.venv` ortamı ve gerekli bağımlılıklar kurulur; Playwright tarayıcısı hazırlanır.
- Web arayüzünden makinede kurulmuş ve oturumu açılmış ACP aracı seçilir (ör. Mistral Vibe için `vibe-acp`, OpenCode için `opencode acp`).
- ACP bağlantısı kurulamazsa sistem başarılı çalışma varmış gibi devam etmemeli; hata durumunu göstermelidir.

## 2. Ajanların Sorumlulukları
- **Çekirdek (`src/cekirdek_acp.py` – Emin Umut KILIÇ):** Seçilen ACP alt sürecini başlatır; initialize ve session işlemlerini yürütür, izin isteklerini yönetir ve Ajan 1 → Ajan 2 → Ajan 3 mesaj zincirini koordine eder.
- **Ajan 1 (`src/ajan1_canli.py` – Yaşar COŞKUN):** Antalya Toptancı Hali günlük bülteninden canlı sebze-meyve fiyatlarını toplar, veri tarihini ve ürün/fiyat alanlarını doğrular; sonucu `data/ajan1-hal-cikti.json` dosyasına yazar. Canlı kaynak erişilemezse eski yerel yedeği güncel veri gibi kullanmamalı; hata ile sonlanmalıdır.
- **Ajan 2 (`src/ajan2_analiz.py` – Burak Talha DEMİR):** Ajan 1 çıktısını RetailE G2 satış verisiyle birleştirir; kârlılık, marj ve tazelik kontrollerini yaparak analiz çıktısını üretir.
- **Ajan 3 (`src/ajan3_denetim.py` – Sena ÇİFTÇİ):** Şema, eksik değer, CSV çapraz doğrulaması ve hesaplama tutarlılığını bağımsız denetler. Sorun varsa üst sınırı iki tur olan geri gönderme akışını başlatır; kontroller geçerse final yönetici raporunu onaylar.

## 3. Kanıt ve Sonuçların Kontrolü
- Her koşunun oturum kaydı `runs/<oturum-kimliği>/oturum_kaydi.json` altında saklanır.
- Oturum kaydında seçilen ACP aracı, initialize/session aşamaları, ajan sırası, izin kararları ve sonuç durumu bulunmalıdır.
- Ajan çıktıları `data/` altında, onaylanan rapor `reports/final-yonetici-raporu.md` altında kontrol edilir.
- Test sonucu yalnızca ilgili yerel testler ve GitHub Actions kontrolleri gerçekten başarılı olduğunda “geçti” olarak belirtilmelidir.

---
name: ajan2-teslim
description: Birleştirme ve finansal fizibilite analizi sonuçlarını docs/mesaj-bicimi.md ortak mesaj sözleşmesine uygun JSON zarfı halinde paketleyip data/ajan2-analiz-cikti.json dosyasına yazarak Ajan 3'e (Kalite Denetimi ve Final Raporlama) teslim eden paketleme becerisi.
---

# Ajan 2 — Standart Zarf Paketleme ve Ajan 3'e Teslim Becerisi (ajan2-teslim)

## 1. Rol ve Amaç
Bu beceri, ajan2-isleme aşamasında üretilen analitik bulguları projedeki tüm ajanların ortak haberleşme protokolü olan docs/mesaj-bicimi.md zarf yapısına dönüştürür, izlenebilirlik (audit trail) bilgilerini ekler ve bir sonraki aşama olan Ajan 3 (Denetim ve Son Çıktı) için diske kaydeder.

## 2. Üretilen Teslimat Dosyaları
1. Ana Analiz Çıktısı: data/ajan2-analiz-cikti.json
2. Kalite Kapısı Red Testi Kanıtı: data/ajan2-red-cikti.json

## 3. Zorunlu Zarf Sözleşmesi (docs/mesaj-bicimi.md Uyumu)
data/ajan2-analiz-cikti.json dosyası aşağıdaki kök alanları eksiksiz barındırmak zorundadır:
* mesaj_tipi (string): Sabit "analiz_sonucu" değeri.
* uretim_zamani (string): UTC zaman diliminde ISO-8601 biçimi (YYYY-MM-DDTHH:MM:SSZ).
* ureten_ajan (string): Sabit "ajan-2" kimliği.
* hedef_ajan (string): Sabit "ajan-3" hedef kimliği.
* arac_izi (object): Çalıştırılan ortam, tetiklenen skill listesi (["ajan2-alma", "ajan2-isleme", "ajan2-teslim"]), girdi dosya yolları ve birleştirme iş kuralı açıklaması.
* sirket_gida_portfoy_ozeti (object): İç şirket Gıda ve Antalya mağazası referans metrikleri ile elenen kategoriler; `kaynak` ve `uretim_zamani` alanlarını taşır.
* ozet_metrikler (object): Yeni ürün grubunun genel maliyet, raf fiyatı ve öncelik özeti; `kaynak` ve `uretim_zamani` alanlarını taşır.
* urun_bazli_analizler (array): Her ürün için hesaplanan detaylı maliyet, raf fiyatı, kâr marjı ve tedarik kararı nesneleri; her nesne `kaynak` ve `uretim_zamani` alanlarını taşır.

## 4. Güvenlik, Kodlama ve Hijyen Kuralları
1. Sır Güvenliği: Üretilen JSON dosyalarında veya loglarda hiçbir API anahtarı, .env içeriği, kullanıcı parolası veya kişisel erişim belirteci (token) bulunamaz.
2. Karakter Kodlaması: Türkçe karakterlerin (ğ, ü, ş, ı, İ, ö, ç) bozulmaması için dosyalar UTF-8 kodlamasıyla (ensure_ascii=False, indent=2) kaydedilir.
3. Ajan 3 Devir Hazırlığı: Dosya diske yazıldıktan sonra Ajan 3'ün şema, matematiksel tutarlılık ve izlenebilirlik denetimine hazır hale gelir.

## 5. Teslim Kanıtı
* Çalıştırma komutu: `python src/ajan2_analiz.py`
* Beklenen çıktılar: `data/ajan2-analiz-cikti.json` (onaylanan analiz) ve `data/ajan2-red-cikti.json` (bayat tarihli bozuk girdi için gerekçeli red).
* Red kanıtında `hata_kodu = VAL_STALE_DATA`, `hedef_ajan = "ajan-1"` ve `durum = "red"` alanları birlikte görünür.

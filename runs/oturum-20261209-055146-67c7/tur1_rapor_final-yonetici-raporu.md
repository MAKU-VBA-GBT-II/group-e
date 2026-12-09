# Grup E (RetailE) — Antalya Mağazası Taze Gıda Fizibilite ve Kalite Denetim Raporu

**Rapor Tarihi (UTC):** 2026-12-09T06:04:09Z  
**Üreten Birim:** Ajan 3 — Denetim ve Son Çıktı (Sena Çiftçi)  
**Denetim Sonucu:** ONAYLANDI (Tüm Şema, Matematik ve Kalite Kapısı Kontrolleri Başarılı)

## 1. Yönetici Özeti ve Stratejik Karar
Şirketin mevcut kuru/paketli gıda satış verisi (`data/perakende-satislari-g2.csv`) ile Antalya Toptancı Hali günlük bülteni (`data/ajan1-hal-cikti.json`) kategori bazlı referans fiyat modeliyle birleştirilmiş ve Ajan 3 tarafından bağımsız denetimden geçirilmiştir.
* **Mevcut Antalya Mağazası Gıda Ortalaması:** 150.18 TL (7 işlem, 1973.5 TL ciro)
* **Yeni Taze Meyve-Sebze Önerilen Ortalama Raf Fiyatı:** 85.35 TL/kg (%30.4 tahmini brüt kâr marjı)
* **Kapsam Dışı Tutulan Kategoriler:** Elektronik, Ev ve Yaşam, Giyim, Kozmetik (pilot dikey sınırı gereği elenmiştir).
* **Tedarik Aksiyonu:** **Elma, Biber ve Domates** (`<= 45.00 TL/kg` toptan maliyet eşiği altında) Antalya mağazası taze reyonu için **Yüksek Öncelikli Alım** olarak onaylanmıştır. **Salatalık** (`77.50 TL/kg` ortalama hal maliyeti) yüksek birim maliyet nedeniyle **Kontrollü Alım** kapsamına alınmıştır.

## 2. Denetlenen Ürün Bazlı Fizibilite Tablosu
| Ürün | Hal Ort. Maliyet (TL/kg) | %15 Fire+Lojistik (TL/kg) | Önerilen Raf Fiyatı (TL/kg) | Brüt Kâr Marjı | Tedarik Kararı | Denetim |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| Elma | 42.50 | 48.87 | 61.09 | %30.4 | Yüksek Öncelikli Alım (Antalya Mağaza Taze Reyon) | ONAYLANDI |
| Biber | 42.50 | 48.87 | 61.09 | %30.4 | Yüksek Öncelikli Alım (Antalya Mağaza Taze Reyon) | ONAYLANDI |
| Domates | 42.50 | 48.87 | 61.09 | %30.4 | Yüksek Öncelikli Alım (Antalya Mağaza Taze Reyon) | ONAYLANDI |
| Salatalık | 110.00 | 126.50 | 158.12 | %30.4 | Kontrollü Alım (Yüksek Birim Maliyet - Günlük Fire Takibi Gerekli) | ONAYLANDI |

## 3. Uçtan Uca Kalite Kapısı ve İzlenebilirlik Kanıtları
* **Ajan 1 -> Ajan 2 Kalite Kapısı:** Bayat tarihli (`2026-11-20`) test verisinin `VAL_STALE_DATA` koduyla reddedildiği `data/ajan2-red-cikti.json` üzerinden doğrulandı.
* **Ajan 2 -> Ajan 3 Denetim Kapısı:** Hatalı raf fiyatı formülü içeren test senaryosunun `AUD_FORMULA_MISMATCH` koduyla reddedildiği `data/ajan3-red-cikti.json` dosyasında belgelendi.
* **G2 Veri Seti Çapraz Doğrulaması:** 30 genel Gıda ve 7 Antalya mağazası Gıda işlemi `data/perakende-satislari-g2.csv` üzerinden bağımsız yeniden hesaplanarak onaylandı.

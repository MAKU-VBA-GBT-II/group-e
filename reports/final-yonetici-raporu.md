# Grup E (RetailE) — Antalya Mağazası Taze Gıda Fizibilite ve Kalite Denetim Raporu

**Rapor Tarihi (UTC):** 2026-12-31T08:37:23Z  
**Üreten Birim:** Ajan 3 — Denetim ve Son Çıktı (Sena Çifçi)  
**Denetim Sonucu:** ONAYLANDI (Tüm Şema, Matematik ve Kalite Kapısı Kontrolleri Başarılı)

> **Not:** Market fiyatları Cepte ŞOK'un internet sitesinden alındı, Antalya şubesine ait olduğu doğrulanamadı.  
> **Not:** 19 ürünün 7'sinde market fiyatı var.  

## 1. Yönetici Özeti ve Stratejik Karar
Şirketin mevcut kuru/paketli gıda satış verisi (`data/perakende-satislari-g2.csv`) ile Antalya Toptancı Hali günlük bülteni (`data/ajan1-hal-cikti.json`) ve canlı market fiyatları (`data/ajan1-perakende-cikti.json`) dinamik marj modeliyle birleştirilmiş ve Ajan 3 tarafından denetimden geçirilmiştir.
* **Marj Modeli (Issue #78):** Maliyet = hal fiyatı / (1 - ürün fire oranı) + nakliye gideri; Günün marjı = (market medyanı - maliyet) / market medyanı; Hedef marj = son 7 günlük marjların medyanı; Önerilen raf fiyatı = bugünkü maliyet / (1 - hedef marj).
* **Marj Ayarları:** Hedef penceresi: 7 gün | Minimum hedef veri günü: 3 gün | Karar toleransı: ±%2 | Fire oranı olmayan ürün: maliyet hesaplanmaz | Nakliye: 0 TL/kg | Fire tablosu: `data/fire-zayiat-oranlari.json`
* **Uygulanan Parametreler:** Filtre: Tümü (Antalya Hal Pilot) | Satış CSV: `data/perakende-satislari-g2.csv`
* **Mevcut Antalya Mağazası Gıda Ortalaması:** 150.18 TL (7 işlem, 1973.5 TL ciro)
* **Yeni Taze Meyve-Sebze Önerilen Ortalama Raf Fiyatı:** Hesaplanamadı
* **Kapsam Dışı Tutulan Kategoriler:** Elektronik, Ev ve Yaşam, Giyim, Kozmetik (pilot dikey sınırı gereği elenmiştir).
* **Tedarik Aksiyonu (Dinamik Marj):** Öncelikli Alım: **Yok** | Normal Alım: **Yok** | Bekle: **Yok** | Alım Önerilmez: **Mandalina** | Market fiyatı yok: **Biber (Dolma), Çilek, Biber (Sivri), Domates, Muz (Yerli), Ispanak, Kabak (Bal), Karnabahar, Lahana (Beyaz), Patates**. Yeterli gün yok: **Biber (Çarliston), Limon, Havuç, Salatalık, Kabak (Sakız), Soğan (Kuru)**. Fire oranı yok: **Biber (Kapya), Brokoli**.

## 2. Denetlenen Ürün Bazlı Fizibilite Tablosu
| Ürün | Hal Ort. (TL/kg) | Fire (%) | Maliyet (TL/kg) | Market Medyanı (TL/kg) | Bugünkü Marj | Hedef Marj | Veri Günü | Önerilen Raf Fiyatı (TL/kg) | Tedarik Kararı | Denetim |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| Biber (Dolma) | 85.00 | %20.0 | 106.25 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Biber (Çarliston) | 57.50 | %20.0 | 71.88 | 99.00 | %27.4 | yeterli gün yok (2/3) | 2 | yeterli gün yok (2/3) | yeterli gün yok (2/3) | ONAYLANDI |
| Biber (Kapya) | 100.00 | fire oranı yok | - | market fiyatı yok | - | - | 0 | - | fire oranı yok | ONAYLANDI |
| Çilek | 215.00 | %20.0 | 268.75 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Biber (Sivri) | 67.50 | %20.0 | 84.38 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Brokoli | 67.50 | fire oranı yok | - | market fiyatı yok | - | - | 0 | - | fire oranı yok | ONAYLANDI |
| Limon | 12.50 | %20.0 | 15.62 | 31.00 | %49.6 | yeterli gün yok (1/3) | 1 | yeterli gün yok (1/3) | yeterli gün yok (1/3) | ONAYLANDI |
| Mandalina | 29.00 | %20.0 | 36.25 | 31.90 | -13.6% | yeterli gün yok (2/3) | 2 | yeterli gün yok (2/3) | Alım Önerilmez | ONAYLANDI |
| Domates | 75.00 | %20.0 | 93.75 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Muz (Yerli) | 60.00 | %5.0 | 63.16 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Havuç | 27.50 | %15.0 | 32.35 | 59.00 | %45.2 | yeterli gün yok (2/3) | 2 | yeterli gün yok (2/3) | yeterli gün yok (2/3) | ONAYLANDI |
| Salatalık | 45.00 | %20.0 | 56.25 | 99.00 | %43.2 | yeterli gün yok (2/3) | 2 | yeterli gün yok (2/3) | yeterli gün yok (2/3) | ONAYLANDI |
| Ispanak | 40.00 | %25.0 | 53.33 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Kabak (Bal) | 25.00 | %10.0 | 27.78 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Kabak (Sakız) | 45.00 | %20.0 | 56.25 | 99.00 | %43.2 | yeterli gün yok (2/3) | 2 | yeterli gün yok (2/3) | yeterli gün yok (2/3) | ONAYLANDI |
| Karnabahar | 67.50 | %15.0 | 79.41 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Lahana (Beyaz) | 20.00 | %25.0 | 26.67 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Patates | 29.50 | %15.0 | 34.71 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Soğan (Kuru) | 29.50 | %15.0 | 34.71 | 39.50 | %12.1 | yeterli gün yok (2/3) | 2 | yeterli gün yok (2/3) | yeterli gün yok (2/3) | ONAYLANDI |

## 3. Uçtan Uca Kalite Kapısı ve İzlenebilirlik Kanıtları
* **Ajan 1 -> Ajan 2 Kalite Kapısı:** Bayat tarihli test verisinin `VAL_STALE_DATA` koduyla reddedildiği `data/ajan2-red-cikti.json` üzerinden doğrulandı.
* **Ajan 2 -> Ajan 3 Denetim Kapısı:** Hatalı maliyet/marj formülü içeren test senaryosunun `AUD_FORMULA_MISMATCH` koduyla reddedildiği `data/ajan3-red-cikti.json` dosyasında belgelendi.
* **G2 Veri Seti Çapraz Doğrulaması:** 30 genel Gıda ve 7 Antalya mağazası Gıda işlemi `data/perakende-satislari-g2.csv` üzerinden bağımsız yeniden hesaplanarak onaylandı.

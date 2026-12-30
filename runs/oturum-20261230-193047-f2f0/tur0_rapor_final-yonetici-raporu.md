# Grup E (RetailE) — Antalya Mağazası Taze Gıda Fizibilite ve Kalite Denetim Raporu

**Rapor Tarihi (UTC):** 2026-12-30T19:33:36Z  
**Üreten Birim:** Ajan 3 — Denetim ve Son Çıktı (Sena Çiftçi)  
**Denetim Sonucu:** ONAYLANDI (Tüm Şema, Matematik ve Kalite Kapısı Kontrolleri Başarılı)

## 1. Yönetici Özeti ve Stratejik Karar
Şirketin mevcut kuru/paketli gıda satış verisi (`data/perakende-satislari-g2.csv`) ile Antalya Toptancı Hali günlük bülteni (`data/ajan1-hal-cikti.json`) ve canlı market fiyatları (`data/ajan1-perakende-cikti.json`) dinamik marj modeliyle birleştirilmiş ve Ajan 3 tarafından denetimden geçirilmiştir.
* **Marj Modeli (Issue #78):** Maliyet = hal fiyatı / (1 - ürün fire oranı) + nakliye gideri; Günün marjı = (market medyanı - maliyet) / market medyanı; Hedef marj = son 7 günlük marjların medyanı; Önerilen raf fiyatı = bugünkü maliyet / (1 - hedef marj).
* **Marj Ayarları:** Hedef penceresi: 7 gün | Minimum hedef veri günü: 3 gün | Karar toleransı: ±%2 | Varsayılan fire (tablo dışı): %15 | Nakliye: 0 TL/kg | Fire tablosu: `data/fire-zayiat-oranlari.json`
* **Uygulanan Parametreler:** Filtre: Tümü (Antalya Hal Pilot) | Varsayılan Fire (tablo dışı): %15 | Min. Hedef Kâr Marjı: %15 | Satış CSV: `data/perakende-satislari-g2.csv`
* **Mevcut Antalya Mağazası Gıda Ortalaması:** 150.18 TL (7 işlem, 1973.5 TL ciro)
* **Yeni Taze Meyve-Sebze Önerilen Ortalama Raf Fiyatı:** 74.82 TL/kg
* **Kapsam Dışı Tutulan Kategoriler:** Elektronik, Ev ve Yaşam, Giyim, Kozmetik (pilot dikey sınırı gereği elenmiştir).
* **Tedarik Aksiyonu (Dinamik Marj):** Öncelikli Alım: **Yok** | Normal Alım: **Biber (Çarliston), Muz (Yerli), Havuç, Salatalık, Kabak (Sakız)** | Bekle: **Yok** | Alım Önerilmez: **Mandalina** | Market fiyatı yok: **Biber (Dolma), Biber (Kapya), Çilek, Biber (Sivri), Brokoli, Limon, Ispanak, Kabak (Bal), Karnabahar, Lahana (Beyaz)**. **Domates, Patates, Soğan (Kuru)** belirlenen %15 minimum hedef kâr marjının altında kalmıştır.

## 2. Denetlenen Ürün Bazlı Fizibilite Tablosu
| Ürün | Hal Ort. (TL/kg) | Fire (%) | Maliyet (TL/kg) | Market Medyanı (TL/kg) | Bugünkü Marj | Hedef Marj | Veri Günü | Önerilen Raf Fiyatı (TL/kg) | Tedarik Kararı | Denetim |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| Biber (Dolma) | 85.00 | %20.0 | 106.25 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Biber (Çarliston) | 57.50 | %20.0 | 71.88 | 99.00 | %27.4 | %27.4 | 1 (uyarı) | 99.01 | Normal Alım | ONAYLANDI |
| Biber (Kapya) | 100.00 | %15.0 | 117.65 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Çilek | 215.00 | %20.0 | 268.75 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Biber (Sivri) | 67.50 | %20.0 | 84.38 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Brokoli | 67.50 | %15.0 | 79.41 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Limon | 12.50 | %20.0 | 15.62 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Mandalina | 29.00 | %20.0 | 36.25 | 31.90 | -13.6% | -13.6% | 1 (uyarı) | 31.91 | Alım Önerilmez | ONAYLANDI |
| Domates | 75.00 | %20.0 | 93.75 | 99.00 | %5.3 | %5.3 | 1 (uyarı) | 99.00 | Hedef Marj Altında (%5.3 < %15 - Yeniden Değerlendirme Gerekli) | ONAYLANDI |
| Muz (Yerli) | 60.00 | %5.0 | 63.16 | 87.00 | %27.4 | %27.4 | 1 (uyarı) | 87.00 | Normal Alım | ONAYLANDI |
| Havuç | 27.50 | %15.0 | 32.35 | 59.00 | %45.2 | %45.2 | 1 (uyarı) | 59.03 | Normal Alım | ONAYLANDI |
| Salatalık | 45.00 | %20.0 | 56.25 | 99.00 | %43.2 | %43.2 | 1 (uyarı) | 99.03 | Normal Alım | ONAYLANDI |
| Ispanak | 40.00 | %25.0 | 53.33 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Kabak (Bal) | 25.00 | %10.0 | 27.78 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Kabak (Sakız) | 45.00 | %20.0 | 56.25 | 119.50 | %52.9 | %52.9 | 1 (uyarı) | 119.43 | Normal Alım | ONAYLANDI |
| Karnabahar | 67.50 | %15.0 | 79.41 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Lahana (Beyaz) | 20.00 | %25.0 | 26.67 | market fiyatı yok | - | - | 0 | - | Market fiyatı yok | ONAYLANDI |
| Patates | 29.50 | %15.0 | 34.71 | 39.50 | %12.1 | %12.1 | 1 (uyarı) | 39.49 | Hedef Marj Altında (%12.1 < %15 - Yeniden Değerlendirme Gerekli) | ONAYLANDI |
| Soğan (Kuru) | 29.50 | %15.0 | 34.71 | 39.50 | %12.1 | %12.1 | 1 (uyarı) | 39.49 | Hedef Marj Altında (%12.1 < %15 - Yeniden Değerlendirme Gerekli) | ONAYLANDI |

### Hedef Marj Veri Uyarıları
Aşağıdaki ürünlerde hedef marj en az 3 günlük veri yerine tek günlük veriye dayanmaktadır; **hedef tek günlük veriye dayanıyor**.
* **Biber (Çarliston):** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Mandalina:** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Domates:** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Muz (Yerli):** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Havuç:** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Salatalık:** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Kabak (Sakız):** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Patates:** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).
* **Soğan (Kuru):** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).

## 3. Uçtan Uca Kalite Kapısı ve İzlenebilirlik Kanıtları
* **Ajan 1 -> Ajan 2 Kalite Kapısı:** Bayat tarihli test verisinin `VAL_STALE_DATA` koduyla reddedildiği `data/ajan2-red-cikti.json` üzerinden doğrulandı.
* **Ajan 2 -> Ajan 3 Denetim Kapısı:** Hatalı maliyet/marj formülü içeren test senaryosunun `AUD_FORMULA_MISMATCH` koduyla reddedildiği `data/ajan3-red-cikti.json` dosyasında belgelendi.
* **G2 Veri Seti Çapraz Doğrulaması:** 30 genel Gıda ve 7 Antalya mağazası Gıda işlemi `data/perakende-satislari-g2.csv` üzerinden bağımsız yeniden hesaplanarak onaylandı.

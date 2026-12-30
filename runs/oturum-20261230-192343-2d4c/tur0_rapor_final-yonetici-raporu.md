# Grup E (RetailE) — Antalya Mağazası Taze Gıda Fizibilite ve Kalite Denetim Raporu

**Rapor Tarihi (UTC):** 2026-12-30T19:27:34Z  
**Üreten Birim:** Ajan 3 — Denetim ve Son Çıktı (Sena Çiftçi)  
**Denetim Sonucu:** ONAYLANDI (Tüm Şema, Matematik ve Kalite Kapısı Kontrolleri Başarılı)

## 1. Yönetici Özeti ve Stratejik Karar
Şirketin mevcut kuru/paketli gıda satış verisi (`data/perakende-satislari-g2.csv`) ile Antalya Toptancı Hali günlük bülteni (`data/ajan1-hal-cikti.json`) ve canlı market fiyatları (`data/ajan1-perakende-cikti.json`) dinamik marj modeliyle birleştirilmiş ve Ajan 3 tarafından denetimden geçirilmiştir.
* **Marj Modeli (Issue #78):** Maliyet = hal fiyatı / (1 - ürün fire oranı) + nakliye gideri; Günün marjı = (market medyanı - maliyet) / market medyanı; Hedef marj = son 7 günlük marjların medyanı; Önerilen raf fiyatı = bugünkü maliyet / (1 - hedef marj).
* **Marj Ayarları:** Hedef penceresi: 7 gün | Minimum hedef veri günü: 3 gün | Karar toleransı: ±%2 | Varsayılan fire (tablo dışı): %15 | Nakliye: 0 TL/kg | Fire tablosu: `data/fire-zayiat-oranlari.json`
* **Uygulanan Parametreler:** Filtre: Biber (Çarliston) | Varsayılan Fire (tablo dışı): %15 | Min. Hedef Kâr Marjı: %15 | Satış CSV: `data/perakende-satislari-g2.csv`
* **Mevcut Antalya Mağazası Gıda Ortalaması:** 150.18 TL (7 işlem, 1973.5 TL ciro)
* **Yeni Taze Meyve-Sebze Önerilen Ortalama Raf Fiyatı:** 99.01 TL/kg
* **Kapsam Dışı Tutulan Kategoriler:** Elektronik, Ev ve Yaşam, Giyim, Kozmetik (pilot dikey sınırı gereği elenmiştir).
* **Tedarik Aksiyonu (Dinamik Marj):** Öncelikli Alım: **Yok** | Normal Alım: **Biber (Çarliston)** | Bekle: **Yok** | Alım Önerilmez: **Yok** | Market fiyatı yok: **Yok**.

## 2. Denetlenen Ürün Bazlı Fizibilite Tablosu
| Ürün | Hal Ort. (TL/kg) | Fire (%) | Maliyet (TL/kg) | Market Medyanı (TL/kg) | Bugünkü Marj | Hedef Marj | Veri Günü | Önerilen Raf Fiyatı (TL/kg) | Tedarik Kararı | Denetim |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| Biber (Çarliston) | 57.50 | %20.0 | 71.88 | 99.00 | %27.4 | %27.4 | 1 (uyarı) | 99.01 | Normal Alım | ONAYLANDI |

### Hedef Marj Veri Uyarıları
Aşağıdaki ürünlerde hedef marj en az 3 günlük veri yerine tek günlük veriye dayanmaktadır; **hedef tek günlük veriye dayanıyor**.
* **Biber (Çarliston):** hedef tek günlük veriye dayanıyor (hedef veri günü: 1, minimum: 3).

## 3. Uçtan Uca Kalite Kapısı ve İzlenebilirlik Kanıtları
* **Ajan 1 -> Ajan 2 Kalite Kapısı:** Bayat tarihli test verisinin `VAL_STALE_DATA` koduyla reddedildiği `data/ajan2-red-cikti.json` üzerinden doğrulandı.
* **Ajan 2 -> Ajan 3 Denetim Kapısı:** Hatalı maliyet/marj formülü içeren test senaryosunun `AUD_FORMULA_MISMATCH` koduyla reddedildiği `data/ajan3-red-cikti.json` dosyasında belgelendi.
* **G2 Veri Seti Çapraz Doğrulaması:** 30 genel Gıda ve 7 Antalya mağazası Gıda işlemi `data/perakende-satislari-g2.csv` üzerinden bağımsız yeniden hesaplanarak onaylandı.

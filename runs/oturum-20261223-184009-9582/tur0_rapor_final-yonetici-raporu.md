# Grup E (RetailE) — Antalya Mağazası Taze Gıda Fizibilite ve Kalite Denetim Raporu

**Rapor Tarihi (UTC):** 2026-12-23T18:44:15Z  
**Üreten Birim:** Ajan 3 — Denetim ve Son Çıktı (Sena Çiftçi)  
**Denetim Sonucu:** ONAYLANDI (Tüm Şema, Matematik ve Kalite Kapısı Kontrolleri Başarılı)

## 1. Yönetici Özeti ve Stratejik Karar
Şirketin mevcut kuru/paketli gıda satış verisi (`data/perakende-satislari-g2.csv`) ile Antalya Toptancı Hali günlük bülteni (`data/ajan1-hal-cikti.json`) kategori bazlı referans fiyat modeliyle birleştirilmiş ve Ajan 3 tarafından bağımsız denetimden geçirilmiştir.
* **Uygulanan Parametreler:** Filtre: Biber (Çarliston) | Fire+Lojistik: %15 | Min. Hedef Kâr Marjı: %15 | Satış CSV: `data/perakende-satislari-g2.csv`
* **Mevcut Antalya Mağazası Gıda Ortalaması:** 150.18 TL (7 işlem, 1973.5 TL ciro)
* **Yeni Taze Meyve-Sebze Önerilen Ortalama Raf Fiyatı:** 64.69 TL/kg
* **Kapsam Dışı Tutulan Kategoriler:** Elektronik, Ev ve Yaşam, Giyim, Kozmetik (pilot dikey sınırı gereği elenmiştir).
* **Tedarik Aksiyonu:** **Biber (Çarliston)** (`<= 45.00 TL/kg` toptan maliyet eşiği altında) Antalya mağazası taze reyonu için **Yüksek Öncelikli Alım** olarak onaylanmıştır. **Yok** yüksek birim maliyet nedeniyle **Kontrollü Alım** kapsamına alınmıştır.

## 2. Denetlenen Ürün Bazlı Fizibilite Tablosu
| Ürün | Hal Ort. Maliyet (TL/kg) | %15 Fire+Lojistik (TL/kg) | Önerilen Raf Fiyatı (TL/kg) | Brüt Kâr Marjı | Tedarik Kararı | Denetim |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| Biber (Çarliston) | 45.00 | 51.75 | 64.69 | %30.4 | Yüksek Öncelikli Alım (Antalya Mağaza Taze Reyon) | ONAYLANDI |

## 3. Uçtan Uca Kalite Kapısı ve İzlenebilirlik Kanıtları
* **Ajan 1 -> Ajan 2 Kalite Kapısı:** Bayat tarihli test verisinin `VAL_STALE_DATA` koduyla reddedildiği `data/ajan2-red-cikti.json` üzerinden doğrulandı.
* **Ajan 2 -> Ajan 3 Denetim Kapısı:** Hatalı raf fiyatı formülü içeren test senaryosunun `AUD_FORMULA_MISMATCH` koduyla reddedildiği `data/ajan3-red-cikti.json` dosyasında belgelendi.
* **G2 Veri Seti Çapraz Doğrulaması:** 30 genel Gıda ve 7 Antalya mağazası Gıda işlemi `data/perakende-satislari-g2.csv` üzerinden bağımsız yeniden hesaplanarak onaylandı.

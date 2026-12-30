# Grup E (RetailE) — Antalya Mağazası Taze Gıda Fizibilite ve Kalite Denetim Raporu

**Rapor Tarihi (UTC):** 2026-12-24T10:52:46Z  
**Üreten Birim:** Ajan 3 — Denetim ve Son Çıktı (Sena Çiftçi)  
**Denetim Sonucu:** ONAYLANDI (Tüm Şema, Matematik ve Kalite Kapısı Kontrolleri Başarılı)

## 1. Yönetici Özeti ve Stratejik Karar
Şirketin mevcut kuru/paketli gıda satış verisi (`data/perakende-satislari-g2.csv`) ile Antalya Toptancı Hali günlük bülteni (`data/ajan1-hal-cikti.json`) kategori bazlı referans fiyat modeliyle birleştirilmiş ve Ajan 3 tarafından bağımsız denetimden geçirilmiştir.
* **Uygulanan Parametreler:** Filtre: Biber (Kapya) | Fire+Lojistik: %15 | Min. Hedef Kâr Marjı: %15 | Satış CSV: `data/perakende-satislari-g2.csv`
* **Mevcut Antalya Mağazası Gıda Ortalaması:** 150.18 TL (7 işlem, 1973.5 TL ciro)
* **Yeni Taze Meyve-Sebze Önerilen Ortalama Raf Fiyatı:** 122.19 TL/kg
* **Kapsam Dışı Tutulan Kategoriler:** Elektronik, Ev ve Yaşam, Giyim, Kozmetik (pilot dikey sınırı gereği elenmiştir).
* **Tedarik Aksiyonu:** **Yok** (`<= 45.00 TL/kg` toptan maliyet eşiği altında) Antalya mağazası taze reyonu için **Yüksek Öncelikli Alım** olarak onaylanmıştır. **Biber (Kapya)** yüksek birim maliyet nedeniyle **Kontrollü Alım** kapsamına alınmıştır.

## 2. Denetlenen Ürün Bazlı Fizibilite Tablosu
| Ürün | Hal Ort. Maliyet (TL/kg) | %15 Fire+Lojistik (TL/kg) | Önerilen Raf Fiyatı (TL/kg) | Brüt Kâr Marjı | Tedarik Kararı | Denetim |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| Biber (Kapya) | 85.00 | 97.75 | 122.19 | %20.0 | Kontrollü Alım (Yüksek Birim Maliyet - Günlük Fire Takibi Gerekli) | ONAYLANDI |

## 3. Uçtan Uca Kalite Kapısı ve İzlenebilirlik Kanıtları
* **Ajan 1 -> Ajan 2 Kalite Kapısı:** Bayat tarihli test verisinin `VAL_STALE_DATA` koduyla reddedildiği `data/ajan2-red-cikti.json` üzerinden doğrulandı.
* **Ajan 2 -> Ajan 3 Denetim Kapısı:** Hatalı raf fiyatı formülü içeren test senaryosunun `AUD_FORMULA_MISMATCH` koduyla reddedildiği `data/ajan3-red-cikti.json` dosyasında belgelendi.
* **G2 Veri Seti Çapraz Doğrulaması:** 30 genel Gıda ve 7 Antalya mağazası Gıda işlemi `data/perakende-satislari-g2.csv` üzerinden bağımsız yeniden hesaplanarak onaylandı.

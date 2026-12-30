---
name: ajan3-isleme
description: Ajan 2'nin dinamik marj hesaplamalarını (hal maliyeti, ürün bazlı fire ve nakliye gideri, market medyanı, günün marjı, hedef marj medyanı ve önerilen raf fiyatı) ve G2 şirket tablosuyla (Antalya mağazası gıda metrikleri) tutarlılığını bağımsız yeniden hesaplayarak denetleyen ve hatalı girdilerde gerekçeli red kararı üreten Ajan 3 denetim becerisi.
---

# Ajan 3 — Bağımsız Matematiksel ve Veri Kalitesi Denetim Becerisi (ajan3-isleme)

## 1. Rol ve Amaç
Bu beceri, Ajan 2'nin ürettiği analiz sonuçlarını G2 veri kalitesi standartlarına göre bağımsız biçimde yeniden hesaplar, çapraz doğrular ve kural ihlali tespit ettiğinde gerekçeli red zarfı (data/ajan3-red-cikti.json) üretir.

## 2. Denetim Kuralları ve Kalite Kapıları
1. G2 Tablo Çapraz Doğrulaması: data/perakende-satislari-g2.csv dosyasını doğrudan okuyarak genel Gıda işlem sayısı (30), Antalya mağazası Gıda işlem sayısı (7), Antalya ortalama birim fiyatı (150.18 TL) ve kapsam dışı 4 kategoriyi (Elektronik, Ev ve Yaşam, Giyim, Kozmetik) Ajan 2 çıktısıyla birebir karşılaştır.
2. Ürün Bazlı Dinamik Formül Denetimi: Her ürün için hal_ortalama_maliyet, ürün fire_orani, nakliye_gideri_tl_kg, fire_lojistik_dahil_maliyet = hal / (1 - fire) + nakliye, market_medyani, bugun_marj_yuzde = (market - maliyet) / market * 100, hedef_marj_yuzde (günlük marjların medyanı), onerilen_raf_fiyati = maliyet / (1 - hedef_marj) ve tedarik_karari değerlerini denetle; 0.02 TL / 0.2 puan tolerans dışında sapma varsa veya market fiyatı yokken marj uydurulmuşsa AUD_FORMULA_MISMATCH koduyla reddet.
3. Eksik Araç İzi veya Sözleşme İhlali Denetimi: arac_izi eksikse veya mesaj_tipi / hedef_ajan hatalıysa AUD_CONTRACT_VIOLATION koduyla reddet.
4. Sır ve Güvenlik Hijyeni: Çıktılarda API anahtarı, .env içeriği veya gizli kimlik bilgisi bulunmadığını teyit et.
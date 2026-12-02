---
name: ajan3-isleme
description: Ajan 2'nin finansal analiz hesaplamalarını (ortalama maliyet, %15 fire/lojistik, %25 raf kâr payı, brüt kâr marjı, 45.00 TL/kg tedarik kararı) ve G2 şirket tablosuyla (Antalya mağazası gıda metrikleri) tutarlılığını bağımsız yeniden hesaplayarak denetleyen ve hatalı girdilerde gerekçeli red kararı üreten Ajan 3 denetim becerisi.
---

# Ajan 3 — Bağımsız Matematiksel ve Veri Kalitesi Denetim Becerisi (ajan3-isleme)

## 1. Rol ve Amaç
Bu beceri, Ajan 2'nin ürettiği analiz sonuçlarını G2 veri kalitesi standartlarına göre bağımsız biçimde yeniden hesaplar, çapraz doğrular ve kural ihlali tespit ettiğinde gerekçeli red zarfı (data/ajan3-red-cikti.json) üretir.

## 2. Denetim Kuralları ve Kalite Kapıları
1. G2 Tablo Çapraz Doğrulaması: data/perakende-satislari-g2.csv dosyasını doğrudan okuyarak genel Gıda işlem sayısı (30), Antalya mağazası Gıda işlem sayısı (7), Antalya ortalama birim fiyatı (150.18 TL) ve kapsam dışı 4 kategoriyi (Elektronik, Ev ve Yaşam, Giyim, Kozmetik) Ajan 2 çıktısıyla birebir karşılaştır.
2. Ürün Bazlı Formül Denetimi: Her ürün (Elma, Biber, Domates, Salatalık) için hal_ortalama_maliyet, fire_lojistik_dahil_maliyet (x1.15), onerilen_raf_fiyati (x1.25), tahmini_brut_kar_marji_yuzde ve tedarik_karari (45.00 TL/kg eşiği) değerlerini yeniden hesapla; 0.02 TL tolerans dışında sapma varsa AUD_FORMULA_MISMATCH koduyla reddet.
3. Eksik Araç İzi veya Sözleşme İhlali Denetimi: arac_izi eksikse veya mesaj_tipi / hedef_ajan hatalıysa AUD_CONTRACT_VIOLATION koduyla reddet.
4. Sır ve Güvenlik Hijyeni: Çıktılarda API anahtarı, .env içeriği veya gizli kimlik bilgisi bulunmadığını teyit et.
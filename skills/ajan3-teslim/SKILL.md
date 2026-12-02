---
name: ajan3-teslim
description: Denetimden geçen bulguları docs/mesaj-bicimi.md sözleşmesine uygun onaylı final JSON zarfı (data/ajan3-final-cikti.json) ile yönetici raporuna (reports/final-yonetici-raporu.md) dönüştüren ve red test senaryosu çıktısını (data/ajan3-red-cikti.json) kaydeden Ajan 3 teslim becerisi.
---

# Ajan 3 — Final Çıktı ve Denetim Kanıtı Teslim Becerisi (ajan3-teslim)

## 1. Rol ve Amaç
Bu beceri, çoklu ajan boru hattının (ajan-1 -> ajan-2 -> ajan-3) son halkası olarak onaylanan nihai karar raporunu ve denetim red testi senaryosunun çıktısını standart sözleşme biçiminde diske kaydeder.

## 2. Üretilen Teslimat Dosyaları
1. Onaylanan Final Çıktı Zarfı: data/ajan3-final-cikti.json (mesaj_tipi: "final_rapor", ureten_ajan: "ajan-3", hedef_ajan: "yonetim", durum: "ONAYLANDI")
2. Onaylanan Yönetici Raporu: reports/final-yonetici-raporu.md
3. Gerekçeli Red Test Senaryosu Çıktısı: data/ajan3-red-cikti.json (mesaj_tipi: "hata_bildirimi", ureten_ajan: "ajan-3", hedef_ajan: "ajan-2", durum: "REDDEDILDI")
---
name: ajan3-alma
description: Ajan 2'den gelen analiz çıktısını (data/ajan2-analiz-cikti.json), kalite kapısı red kanıtını (data/ajan2-red-cikti.json) ve şirketin temizlenmiş G2 perakende satış verisini (data/perakende-satislari-g2.csv) şema, zorunlu alan, araç izi ve sözleşme uyumu açısından teslim alan Ajan 3 veri alma becerisi.
---

# Ajan 3 — Denetim Girdisi Alma ve Şema Kontrol Becerisi (ajan3-alma)

## 1. Rol ve Amaç
Bu beceri, çoklu ajan boru hattının son aşaması olan Ajan 3'ün (Denetim ve Son Çıktı) veri giriş kapısıdır. Ajan 2 tarafından üretilen analiz zarfını ve red kanıtını ortak mesaj sözleşmesi (docs/mesaj-bicimi.md) kapsamında teslim alır.

## 2. Teslim Alınan Girdi Kaynakları
1. Ajan 2 Ana Analiz Çıktısı: data/ajan2-analiz-cikti.json
2. Ajan 2 Kalite Kapısı Red Kanıtı: data/ajan2-red-cikti.json
3. Şirket İç Satış Tablosu (Çapraz Kontrol İçin): data/perakende-satislari-g2.csv
4. Ortak Mesaj Sözleşmesi: docs/mesaj-bicimi.md

## 3. Adım Adım Teslim Alma Kuralları
1. Zarf Üst Veri Kontrolü: data/ajan2-analiz-cikti.json dosyasında mesaj_tipi == "analiz_sonucu", ureten_ajan == "ajan-2" ve hedef_ajan == "ajan-3" alanlarının eksiksiz bulunduğunu doğrula.
2. Zorunlu Nesne Denetimi: Kök dizinde uretim_zamani, arac_izi, sirket_gida_portfoy_ozeti, ozet_metrikler ve urun_bazli_analizler alanlarının boş olmadığını teyit et.
3. Red Kanıtı Kontrolü: data/ajan2-red-cikti.json dosyasının mevcut olduğunu ve durum == "REDDEDILDI" içerdiğini doğrula.
4. Eksik veya bozuk bir zarf tespit edilirse işlemi durdur ve Ajan 2'ye yönelik hata_bildirimi (red zarfı) üret.
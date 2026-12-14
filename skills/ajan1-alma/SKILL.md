---
name: ajan1-alma
description: Antalya hal fiyatlarini yalnizca canli kaynaktan toplar ve dogrular.
---

# Ajan 1 - Veri Alma

## Amaç
Antalya Büyükşehir Belediyesi hal fiyatlarını temin etmek ve işleme aşamasına hazırlamak.

## Veri Kaynağı
https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat

## Girdi
- Güncel tarih
- Antalya hal fiyatları PDF dosyaları
- Kaynak erişim koşulları

## İşlem Adımları
1. Kaynak kullanım koşullarını kontrol et.
2. İzin doğrulanmışsa güncel fiyat listesini tarayıcı (`Playwright + Chromium`) ile temin et.
3. Canlı erişim başarısızsa işlemi hata koduyla durdur; yerel PDF veya eski JSON yedeğini canlı veri gibi kullanma.
4. Kaynaktan alınan PDF'nin tarihini doğrula.
5. Üç günden eski veya ileri tarihli verileri reddet.
6. Aşağıdaki Python betiğini çalıştır:
   ```bash
   python src/ajan1_canli.py

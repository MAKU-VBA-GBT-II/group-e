---
name: ajan1-isleme
description: Antalya hal fiyatlarini ayristirir ve JSON formatina donusturur.
---

# Ajan 1 - Veri Isleme

## Amac

Hal fiyatlarini ortak mesaj sozlesmesine uygun hale getirmek.

## Girdi

- Gecerli tarihli hal PDF dosyasi
- docs/mesaj-bicimi.md
- src/ajan1_hal.py

## Islem Adimlari

1. PDF dosyasini pdfplumber ile oku.
2. Gercek veri tarihini belirle.
3. Domates, Salatalik, Biber ve Elma fiyatlarini ayristir.
4. Minimum ve maksimum fiyatlari sayisal tipe donustur.
5. Kategoriyi Gida olarak belirle.
6. TL/kg olcu birimini koru.
7. Kaynak ve uretim zamanini kaydet.
8. JSON ciktisini olustur.

## Calistirma

python src/ajan1_canli.py

## Dogrulama

- Dort urunun tamami bulunmalidir.
- Minimum fiyat sifirdan buyuk olmalidir.
- Maksimum fiyat minimum fiyattan kucuk olmamalidir.
- Veri uc gunden eski veya ileri tarihli olmamalidir.
- Kaynak ve uretim zamani bulunmalidir.

## Hata Yonetimi

Canli kaynaktan indirilen PDF okunamazsa islem hata koduyla durdurulur.
Yerel PDF veya onceki JSON ciktisi canli veri yerine kullanilmaz.

## Cikti

data/ajan1-hal-cikti.json

# Ajan 1 — Toptan hal + perakende fiyatı

## Ortak 20 ürünlük sepet
1. Biber (Sivri)
2. Biber (Dolma)
3. Biber (Kapya)
4. Biber (Çarliston)
5. Brokoli
6. Çilek
7. Domates
8. Havuç
9. Ispanak
10. Kabak (Bal)
11. Kabak (Sakız)
12. Karnabahar
13. Lahana (Beyaz)
14. Limon
15. Mandalina
16. Muz (Yerli)
17. Patates
18. Patlıcan (Kemer)
19. Salatalık
20. Soğan (Kuru)

Hal ve market eşleştirmeleri çeşit düzeyinde tutulur. Örneğin sivri biber, kapya
biber ve dolma biber tek bir genel "Biber" ürününde birleştirilmez. Açık
eşleştirme sözlüğü `src/ajan1_hal.py` ve `src/ajan1_perakende.py` içindedir.

## Kaynaklar ve erişim
- A101 Kapıda kategori sayfası: https://www.a101.com.tr/kapida/meyve-sebze
- CarrefourSA Hızlı Gelsin kategori sayfası:
  https://www.carrefoursa.com/hizli-gelsin/meyve-sebze/c/31014
- Antalya Büyükşehir Belediyesi Hal günlük fiyat sayfası:
  https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat

Her kaynak ve PDF URL'si açılmadan önce alan adının `robots.txt` kuralı
kontrol edilir. HTTP 200 alınamazsa, robots yanıtı okunamazsa veya ajan URL
için izinli değilse kaynak atlanır. CAPTCHA, oturum duvarı, 403/429 veya başka
erişim engeli aşılmaz. Market Fiyatı platformunun yayımladığı kullanım
koşulları içeriğin izinsiz kopyalanması/işlenmesini kısıtladığından bu
uygulama için tarama kaynağı olarak kullanılmaz.

## Normalizasyon
- Kg: fiyat / 1 kg.
- 500 g: paket fiyatı / 0,5 kg.
- 300 g: paket fiyatı / 0,3 kg.
- Adet, bağ veya gramajı bilinmeyen paket: TL/kg hesaplanmaz, kayıt atlanır.
- CarrefourSA kampanya satırında görünen son fiyat kullanılır ve kampanya notu
  kayda eklenir. Market fiyatları şube/konum, stok ve kampanyaya göre değişebilir.

## Çalıştırma
```powershell
python -m src.ajan1_perakende
python -m src.ajan1_hal
python -m unittest tests.test_ajan1_perakende tests.test_ajan1_hal -v
```

Canlı kaynak robots/HTTP kontrolünü geçemezse perakende CSV şablonundan
(`data/perakende-ornek.csv`) veri okunur. CSV şablonu fiyat içermez; veri
sağlanmadığında sahte fiyat üretilmez. Hal PDF'si indirilemezse yalnızca son
3 gün içinde tarihli yerel PDF kullanılabilir; eski PDF ile canlı veri
üretilmez. Hal çıktısında bulunan/eksik ürün sayısı ayrıca raporlanır.

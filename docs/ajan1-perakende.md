# Ajan 1 — Perakende fiyat toplama ve normalizasyon

## Sepet
Domates, Salatalık, Biber, Patlıcan, Kabak, Havuç, Patates, Soğan, Sarımsak,
Limon, Portakal, Mandalina, Elma, Armut, Muz, Üzüm, Çilek, Karpuz, Kavun ve Ispanak.

## Kaynak erişim kapısı
Canlı kaynak açılmadan önce aynı alan adının `/robots.txt` dosyası Playwright
request context üzerinden alınır. HTTP 200 değilse, dosya okunamıyorsa veya
ajan için URL izni yoksa kaynak fail-closed olarak durdurulur. robots.txt izni
tek başına kullanım koşullarını geçersiz kılmaz; sayfanın erişim/ kullanım
kuralları ayrıca ihlal edilmez. CAPTCHA, oturum duvarı veya 403/429 aşılmaya
çalışılmaz. Bu durumda engel ve HTTP/robots durumu raporlanır.

## Ürün eşleştirme ve birim
`src/ajan1_perakende.py` içindeki sözlük kaynak adını standart sepete bağlar.
Çeşitler açıkça eşleşmiyorsa (ör. Çeri Domates ≠ Domates) otomatik eşleştirme
yapılmaz. Gramajlı ürünlerde TL/kg = paket fiyatı / (gram / 1000); kilogramda
TL/kg = fiyat / kg miktarıdır. Adet/paket için gerçek net ağırlık yoksa dönüşüm
yapılmaz; tahmini ağırlık kullanılmaz.

## CSV fallback
`data/perakende-ornek.csv` başlık satırı, manuel/izinli veri aktarımı için
şablondur; fiyat içermez. Kaynak engeli varsa canlı veri gibi gösterilmez.
Komut: `python -m src.ajan1_perakende`

## Test
`python -m unittest tests.test_ajan1_perakende -v`

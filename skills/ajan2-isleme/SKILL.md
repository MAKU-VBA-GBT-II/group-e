---
name: ajan2-isleme
description: Doğrulanmış Antalya Hal taze gıda maliyetleri ile şirketin temizlenmiş G2 perakende satış verisini (data/perakende-satislari-g2.csv) kategori bazlı referans fiyat (benchmark) ve Antalya mağazası bölgesel odağıyla birleştirerek maliyet, raf fiyatlandırması, brüt kâr marjı ve otomatik tedarik kararı üreten analiz becerisi.
---

# Ajan 2 — Veri Birleştirme ve Finansal Fizibilite Analizi Becerisi (ajan2-isleme)

## 1. Rol, Amaç ve Analitik Yaklaşım
Bu beceri, ajan2-alma kalite kapısından geçen dış piyasa verilerini şirketin iç satış tablosuyla birleştirerek karar destek metrikleri üretir.
* Stratejik Soru: Şirketin mevcut kuru/paketli gıda portföyünün yanına, Antalya Toptancı Hali'nden tedarik edilecek taze meyve-sebze ürünlerinin eklenmesi finansal açıdan ne kadar kârlıdır ve hangi ürünler öncelikli olarak rafa alınmalıdır?

## 2. Veri Birleştirme Mimarisi ve İş Kuralları

### 2.1. Dikey Alan Sınırlandırması (Kapsam Dışı Kategori Filtresi)
* Şirketin data/perakende-satislari-g2.csv tablosunda 5 ana ürün kategorisi bulunmaktadır: Elektronik, Giyim, Gıda, Ev ve Yaşam, Kozmetik.
* Dış piyasa veri toplama aşamasında (Ajan 1) robots.txt ve açık veri kurallarına uygun olarak yalnızca Antalya Toptancı Hali Gıda bülteni çekildiğinden, diğer 4 kategori (Elektronik, Giyim, Ev ve Yaşam, Kozmetik) pilot dikey kapsamı dışında tutulur, analizden elenir ve şeffaflık gereği çıktı JSON dosyasındaki kapsam_disi_kategoriler alanında listelenir.

### 2.2. Cold-Start (Yeni Kategori) Birleştirme Kuralı
* Şirketin mevcut sentetik verisinde henüz taze meyve-sebze SKU'su bulunmadığından, iki tablo ürün adına göre (INNER JOIN) birleştirilmez; bunun yerine ortak kategori == "Gıda" anahtarı ve lojistik merkez olan magaza == "Antalya" coğrafi bölgesi üzerinden Kategori Bazlı Referans Fiyat (Benchmark) Birleştirmesi uygulanır.
* Alt Portföy 1 (Mevcut İç Veri): Şirket satışlarındaki mevcut Gıda işlemleri "Mevcut Kuru/Paketli Gıda Portföyü" olarak gruplanır.
* Alt Portföy 2 (Yeni Dış Veri): Hal'den gelen 4 ürün (Elma, Biber, Domates, Salatalık) "Yeni Taze Meyve-Sebze (Antalya Hal) Portföyü" olarak değerlendirilir.

## 3. Adım Adım Hesaplama ve Karar Modeli

### Adım 1: Şirket İç Gıda Referans Metriklerinin Hesaplanması (Baseline)
data/perakende-satislari-g2.csv dosyasından kategori == "Gıda" olan tüm satırlar süzülerek iki düzeyde özet çıkarılır:
1. Şirket Geneli Gıda Özeti: Tüm mağazalardaki toplam Gıda işlem sayısı, toplam satılan adet, toplam ciro ve genel ortalama birim satış fiyatı hesaplanır.
2. Antalya Mağazası Özel Özeti: Toptancı hali Antalya'da yer aldığı için soğuk zincir ve nakliye maliyeti en düşük pilot şube olan magaza == "Antalya" kayıtları süzülür; Antalya işlem sayısı, toplam adedi, toplam cirosu ve Antalya Gıda Ortalama Birim Satış Fiyatı (antalya_magaza_gida_ort_fiyat) hesaplanır.

### Adım 2: Ürün Bazlı Dinamik Maliyet, Fire ve Raf Fiyatlandırması
Ajan 1'den gelen her bir ürün için dinamik marj modeli (Issue #78) uygulanır (tüm parasal değerler 2 ondalık basamağa, yüzdeler 1 ondalık basamağa yuvarlanır):
1. Ortalama Toptan Alış Maliyeti (hal_ortalama_maliyet) = (piyasa_min_fiyat + piyasa_max_fiyat) / 2
2. Ürün Bazlı Fire Oranı: `data/fire-zayiat-oranlari.json` dosyasından okunur. Ürün yoksa veya oran null ise sabit varsayılan oran uygulanmaz; `fire_orani = null`, `fire_orani_kaynagi = "fire oranı yok"` yazılır ve maliyet hesaplanmaz. Nakliye gideri `marj_modeli_ayarlari.nakliye_gideri_tl_kg` değerinden alınır.
3. Maliyet (fire_lojistik_dahil_maliyet / gercek_birim_maliyet) = hal_ortalama_maliyet / (1 - fire_orani) + nakliye_gideri_tl_kg; fire oranı yoksa maliyet ve bağımlı marj alanları boş kalır.
4. Market Medyanı (market_medyani / perakende_medyan) = `data/ajan1-perakende-cikti.json` içindeki ürünün güncel market fiyatlarının medyanı; market fiyatı yoksa marj ve raf fiyatı hesaplanmaz, `marj_hesap_durumu = "market fiyatı yok"` yazılır.
5. Günün Marjı (bugun_marj_yuzde / gercek_net_marj_yuzde) = (market_medyani - maliyet) / market_medyani * 100
6. Hedef Marj (hedef_marj_yuzde) = Ürünün `data/hal-gecmis` ve `data/perakende-gecmis` günlük verilerinden hesaplanan son `hedef_marj_gun_sayisi` günlük marjın medyanıdır. Günlük marj sayısı `minimum_hedef_gun_sayisi` altındaysa hedef marj, önerilen raf fiyatı ve alım kararı boş bırakılır; yerine `"yeterli gün yok (count/minimum)"` yazılır. Maliyet, market fiyatı ve bugünkü marj görünmeye devam eder.
7. Önerilen Perakende Raf Fiyatı (onerilen_raf_fiyati) = bugünkü maliyet / (1 - hedef_marj_yuzde / 100); hedef marj yoksa hesaplanmaz.
8. Antalya Mağazası Sepet Fiyat Farkı (antalya_gida_ort_fiyat_karsilastirma) = onerilen_raf_fiyati - antalya_magaza_gida_ort_fiyat

* Her ürün analiz kaydı, kullanılan dış kaynağı (`kaynak`) ve analizin üretildiği UTC zamanını (`uretim_zamani`) taşır; kaynak, Ajan 1 kaydındaki PDF/URL ile `data/perakende-satislari-g2.csv` yolu birleştirilerek yazılır. Bu alanlar ürün satırında, portföy özetinde ve genel özet metriklerinde bulunur.

### Adım 3: Otomatik Tedarik Kararı (Hedefe Göre Dinamik)
* Sabit bir minimum kâr marjı eşiği yoktur; karar yalnızca bugünkü marj ile ürünün kendi hedef marjı karşılaştırılarak verilir.
* Fire oranı yoksa: "fire oranı yok" (maliyet ve marj hesaplanmaz)
* Günlük marj sayısı minimumun altındaysa ve marj negatif değilse: "yeterli gün yok (count/minimum)"
* Günün marjı negatifse: "Alım Önerilmez"
* Günün marjı hedef marjın `karar_toleransi_yuzde` üzerindeyse: "Öncelikli Alım"
* Günün marjı hedef marjın tolerans bandındaysa: "Normal Alım"
* Günün marjı hedef marjın tolerans bandının altındaysa: "Bekle"
* Market fiyatı yoksa: "Market fiyatı yok" (marj uydurulmaz)

### Adım 4: Portföy Genel Özet Metrikleri (ozet_metrikler)
* Analiz edilen toplam yeni ürün sayısı, öncelikli alım kararı verilen ürün sayısı, market fiyatı olmayan ürün sayısı, yetersiz gün uyarısı olan ürün sayısı, fire oranı olmayan ürün sayısı, yeni taze ürünlerin ortalama toptan hal maliyeti ve ortalama önerilen perakende raf fiyatı hesaplanır.

## 4. Öz Denetim Kontrol Listesi (Self-Check)
* Kapsam dışı 4 kategori filtrelenip rapora eklendi mi?
* Antalya mağazası özelindeki gıda ortalaması ayrıca hesaplandı mı?
* Tüm parasal tutarlar 2 ondalık basamağa, yüzdeler 1 ondalık basamağa yuvarlandı mı?
* Çıktı sözlüğü ajan2-teslim becerisine eksiksiz aktarıldı mı?

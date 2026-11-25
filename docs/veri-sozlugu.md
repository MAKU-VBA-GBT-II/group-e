# RetailE Veri Sözlüğü ve Analiz Planı — Çok Ajanlı Şirket Programı

## 1. Amaç ve Kapsam
Bu belge, RetailE perakende veri kümesinin alanlarını, dış web kaynaklarıyla eşleşme kurallarını, veri kalitesi doğrulamalarını ve hesaplanacak temel metrikleri tanımlar.

- **Örnek Veri Dosyası:** `data/perakende-satislari-cok-ajanli.csv` (150 kayıt, 11 sütun)
- **Üretim Betiği:** `src/simulasyon_cok_ajanli.py`
- **Parametrik Yapı:** Betik dışarıdan ürün listesi (`--urunler`), mağaza il listesi (`--iller`) ve fiyat aralığı (`--min-fiyat`, `--max-fiyat`) alabilir; seçilen açık web kaynaklarındaki ürün, yer, tarih ve fiyat aralıklarıyla eşleşen sentetik kayıtlar üretir.

## 2. Veri Kümesi Özeti
- **Varsayılan Kayıt Sayısı:** 150
- **Alan Sayısı:** 11
- **Varsayılan Tarih Aralığı:** `2026-11-18` – `2026-11-25` (`seed=42`)
- **CLI Parametreleri:** `--kayit-sayisi`, `--baslangic-tarihi`, `--bitis-tarihi`, `--seed`, `--urunler`, `--iller`, `--min-fiyat`, `--max-fiyat`, `--cikti`

## 3. Alan Sözlüğü

| Alan | Veri Türü | Açıklama | Kural / Örnek | Birim |
| --- | --- | --- | --- | --- |
| `satis_id` | Metin | İşlemin benzersiz kimliği | Boş ve tekrarlı olmamalı (`SAT-0001`) | — |
| `tarih` | Tarih | İşlem ve piyasa gözlem tarihi | `YYYY-MM-DD`, geçerli ISO tarih biçimi | — |
| `urun` | Metin | Satılan / planlanan ürün adı | Açık web kaynaklarındaki ürün adlarıyla eşleşir (örn. Domates, Zeytinyağı, Kahve) | — |
| `kategori` | Metin | Ürün ana kategorisi | Gıda, Kozmetik, Ev ve Yaşam, Elektronik | — |
| `adet` | Tamsayı | Satılan / sipariş edilen miktar | 1–10 arası pozitif tamsayı | adet |
| `birim_fiyat` | Ondalıklı sayı | Birim satış / sipariş fiyatı | `piyasa_min_fiyat` ile `piyasa_max_fiyat` aralığında, sıfırdan büyük | TL/adet |
| `piyasa_min_fiyat` | Ondalıklı sayı | Web kaynağındaki taban piyasa fiyatı | Dış web kaynağından veya `--min-fiyat` parametresinden gelir | TL/adet |
| `piyasa_max_fiyat` | Ondalıklı sayı | Web kaynağındaki tavan piyasa fiyatı | Dış web kaynağından veya `--max-fiyat` parametresinden gelir | TL/adet |
| `toplam_tutar` | Ondalıklı sayı | Satır toplam tutarı | `adet × birim_fiyat` (kuruş yuvarlamasıyla) | TL |
| `magaza` | Metin | Mağaza ili | Varsayılan: Antalya, Burdur, Isparta, Konya Merkez (`--iller` ile özelleştirilebilir) | — |
| `kaynak_url` | Metin (URL) | Eşleşen açık web kaynağının adresi | Hal fiyatları veya açık market kataloğu bağlantısı | — |

## 4. Hesaplanacak Temel Metrikler (M1–M5)

| No | Metrik | Hesaplama | Birim | Kullanılan Alanlar |
| --- | --- | --- | --- | --- |
| M1 | Toplam satış geliri | `SUM(toplam_tutar)` | TL | `toplam_tutar` |
| M2 | Ortalama işlem tutarı | `SUM(toplam_tutar) / satış kaydı sayısı` | TL/işlem | `toplam_tutar`, kayıt sayısı |
| M3 | Toplam satılan ürün adedi | `SUM(adet)` | adet | `adet` |
| M4 | Kategori bazında satış geliri | `kategori` bazında `SUM(toplam_tutar)`; büyükten küçüğe sıralı | TL/kategori | `kategori`, `toplam_tutar` |
| M5 | Mağaza bazında satış geliri | `magaza` bazında `SUM(toplam_tutar)`; büyükten küçüğe sıralı | TL/mağaza | `magaza`, `toplam_tutar` |

## 5. Kalite ve Ajan Doğrulama Kuralları
1. **Şema Bütünlüğü:** CSV dosyası UTF-8 kodlamasında okunabilmeli ve başlıklar tanımlı 11 sütunla birebir eşleşmelidir.
2. **Kimlik ve Tarih Doğruluğu:** `satis_id` alanı boş veya tekrarlı olmamalı; `tarih` alanı geçerli ISO formatında (`YYYY-MM-DD`) olmalıdır.
3. **Piyasa Fiyat Aralığı Uyumu:** Her kayıtta `piyasa_min_fiyat <= birim_fiyat <= piyasa_max_fiyat` koşulu sağlanmalıdır.
4. **Tutar Tutarlılığı:** `toplam_tutar` değeri `adet × birim_fiyat` çarpımıyla 0,01 TL tolerans içinde uyuşmalıdır.
5. **Güncellik Denetimi (Ajan 3 Kuralı):** Fiyat verisinin gözlem tarihi (`tarih`), analiz tarihinden 3 günden eskiyse veri bayat kabul edilir ve işlem gerekçesiyle geri gönderilir.
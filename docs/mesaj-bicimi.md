# RetailE — Çok Ajanlı Ortak Mesaj Biçimi Sözleşmesi

Bu belge, RetailE çok ajanlı sisteminde (Çekirdek ↔ Ajan 1 ↔ Ajan 2 ↔ Ajan 3) taşınacak JSON mesajlarının zorunlu şemasını, veri tiplerini ve geri gönderme (red) zarfı kurallarını tanımlar.

---

## 1. Genel Kurallar
- **Format:** UTF-8 kodlamalı standart `JSON` (`.json`).
- **Zaman Damgası:** Tüm `uretim_zamani` ve `veri_tarihi` alanları ISO-8601 formatında (`YYYY-MM-DDTHH:MM:SSZ` veya `YYYY-MM-DD`) olmalıdır.
- **İzlenebilirlik:** Paylaşılan her sayısal veride (fiyat, stok, talep, sipariş tutarı) `kaynak` (URL veya şirket dosya yolu) ve `uretim_zamani` zorunludur.
- **API Anahtarı / Gizlilik:** Mesaj gövdelerinde hiçbir API anahtarı, oturum çerezi veya kişisel veri yer alamaz.

---

## 2. Ajan 1 → Ajan 2 Çıktı Biçimi (Piyasa Fiyat Verisi)
Ajan 1'in açık web kaynaklarından (`https://www.antalya.bel.tr/halden-gunluk-fiyatlar`, `https://www.cimri.com/market`, `https://www.tcmb.gov.tr/kurlar/today.xml`) topladığı güncel piyasa verisi şemasıdır.

| Alan | Veri Tipi | Zorunlu | Açıklama / Kural |
| --- | --- | --- | --- |
| `mesaj_tipi` | `string` | Evet | Sabit değer: `"piyasa_verisi"` |
| `uretim_zamani` | `string` | Evet | Çıktının üretildiği ISO-8601 zaman damgası |
| `ureten_ajan` | `string` | Evet | Sabit değer: `"ajan-1"` |
| `arac_izi` | `object` | Evet | Kullanılan tarayıcı/betik ve ziyaret edilen URL listesi |
| `kayitlar` | `array[object]` | Evet | En az 1 ürün kaydı içermelidir |
| `kayitlar[].urun` | `string` | Evet | Ürün veya referans kalem adı (`simulasyon_cok_ajanli.py` kataloğu ile uyumlu) |
| `kayitlar[].kategori` | `string` | Evet | `Gıda`, `Kozmetik`, `Ev ve Yaşam`, `Elektronik` |
| `kayitlar[].piyasa_min_fiyat` | `number` | Evet | Web kaynağındaki taban birim fiyat (`> 0`, TL) |
| `kayitlar[].piyasa_max_fiyat` | `number` | Evet | Web kaynağındaki tavan birim fiyat (`>= piyasa_min_fiyat`, TL) |
| `kayitlar[].birim` | `string` | Evet | Ölçü birimi (`"TL/adet"` veya `"TL/kg"`) |
| `kayitlar[].veri_tarihi` | `string` | Evet | Kaynak sitedeki fiyatın geçerlilik tarihi (`YYYY-MM-DD`) |
| `kayitlar[].kaynak` | `string` | Evet | Verinin çekildiği tam web adresi (`https://...`) |
| `kayitlar[].uretim_zamani` | `string` | Evet | İlgili satırın çekildiği ISO-8601 zaman damgası |

---

## 3. Ajan 2 → Ajan 3 Çıktı Biçimi (Haftalık Stok ve Fiyat Planı)
Ajan 2'nin, Ajan 1 piyasa verisi ile şirketin sentetik satış verisini (`data/perakende-satislari-cok-ajanli.csv`) birleştirerek oluşturduğu haftalık sipariş ve fiyat önerisi şemasıdır.

| Alan | Veri Tipi | Zorunlu | Açıklama / Kural |
| --- | --- | --- | --- |
| `mesaj_tipi` | `string` | Evet | Sabit değer: `"haftalik_siparis_plani"` |
| `uretim_zamani` | `string` | Evet | Planın üretildiği ISO-8601 zaman damgası |
| `ureten_ajan` | `string` | Evet | Sabit değer: `"ajan-2"` |
| `butce_limiti_tl` | `number` | Evet | Haftalık toplam alım bütçesi üst sınırı (TL) |
| `toplam_planlanan_maliyet_tl` | `number` | Evet | Tüm sipariş kalemlerinin toplam tutarı (TL) |
| `siparis_kalemleri` | `array[object]` | Evet | Mağaza ve ürün bazlı sipariş satırları |
| `siparis_kalemleri[].magaza` | `string` | Evet | `Antalya`, `Burdur`, `Isparta`, `Konya Merkez` |
| `siparis_kalemleri[].urun` | `string` | Evet | Ürün adı |
| `siparis_kalemleri[].siparis_adedi` | `integer` | Evet | Önerilen haftalık sipariş adedi (`>= 1`) |
| `siparis_kalemleri[].onerilen_birim_fiyat` | `number` | Evet | Önerilen satış/alım birim fiyatı (TL) |
| `siparis_kalemleri[].piyasa_min_fiyat` | `number` | Evet | Ajan 1'den taşınan taban piyasa fiyatı (TL) |
| `siparis_kalemleri[].piyasa_max_fiyat` | `number` | Evet | Ajan 1'den taşınan tavan piyasa fiyatı (TL) |
| `siparis_kalemleri[].satir_maliyeti_tl` | `number` | Evet | `siparis_adedi × onerilen_birim_fiyat` (TL) |
| `siparis_kalemleri[].veri_tarihi` | `string` | Evet | Dayanak piyasa fiyatının tarihi (`YYYY-MM-DD`, 3 günden eski olmamalı) |
| `siparis_kalemleri[].kaynak` | `string` | Evet | Dış piyasa URL'i ve şirket veri kaynağı referansı |
| `siparis_kalemleri[].uretim_zamani` | `string` | Evet | İlgili hesabın üretildiği ISO-8601 zaman damgası |

---

## 4. Standart Geri Gönderme (Red) Zarfı
Ajan 2 (Ajan 1 çıktısını) veya Ajan 3 (Ajan 2 çıktısını) eksik alan, uyumsuz birim, bütçe aşımı veya 3 günden eski bayat tarih tespit ettiğinde aşağıdaki standart JSON zarfını döner:

```json
{
  "durum": "red",
  "hedef_ajan": "ajan-1",
  "gerekce": "Domates ve Zeytinyağı kayıtlarında veri_tarihi 3 günden eski (2026-11-20) olduğu için güncel fiyat verisi yeniden toplanmalıdır.",
  "sorunlu_alanlar": [
    "kayitlar[0].veri_tarihi",
    "kayitlar[1].veri_tarihi"
  ],
  "uretim_zamani": "2026-11-29T13:15:00Z"
}
```

### Red Zarfı Alan Kuralları
- `durum`: `"onay"` veya `"red"` değerini alır.
- `hedef_ajan`: İşin geri gönderildiği ajan kimliği (`"ajan-1"` veya `"ajan-2"`).
- `gerekce`: Red kararının açık, ölçülebilir ve denetlenebilir gerekçesi.
- `sorunlu_alanlar`: Hataya yol açan JSON alan yollarının listesi (`array[string]`).
- `uretim_zamani`: Kararın verildiği ISO-8601 zaman damgası.
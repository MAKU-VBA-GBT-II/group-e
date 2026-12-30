# Ajan 1 kapanış raporu — 30.12.2026

## Kapsam ve sonuç

Ajan 1'in teslim durumu, doğrulanabilen canlı veriler ve erişim sınırlılıklarıyla kapatılmıştır. Eksik fiyatlar tamamlanmış gibi gösterilmemiş; örnek/eski veri kullanılmamış ve fiyat uydurulmamıştır.

### 1. Antalya Hal verisi

- Hedef sepet: 19 ürün.
- Son günlük GitHub Actions çalışması: [Run #6](https://github.com/MAKU-VBA-GBT-II/group-e/actions/runs/52705148440).
- Sonuç: **0/19 — doğrulanamadı**.
- `src/ajan1_canli.py` akışı çalıştırılmış; resmî kaynağın `robots.txt` kontrolü HTTP 404 döndürdüğü için fail-closed kuralı gereği indirme durdurulmuştur.
- Hata: `robots.txt dogrulanamadi (HTTP 404); fail-closed geregi islem durduruldu.`
- Eski/yerel PDF'ye geri dönüş yapılmamış ve Hal fiyatı uydurulmamıştır.
- Bu nedenle Hal tarafı 19/19 başarılı olarak raporlanamaz.

### 2. Perakende verisi

- Üretim çıktısı: [data/ajan1-perakende-cikti.json](../data/ajan1-perakende-cikti.json)
- Son veri tarihi: **30.12.2026**.
- Mevcut canlı kayıt: **9/19**, kaynak Cepte ŞOK.
- Kalan 10 ürün için durum: **izinli API ve şube adresi doğrulama kısıtı nedeniyle canlı fiyat doğrulanamadı**.
- Cepte ŞOK sayfası Antalya şubesini/teslimat adresini doğrulamadığından bu 9 kayıt Antalya şube fiyatı olarak kesinleştirilmemelidir.
- Önceki araştırma adayları ve kaynak notları [Issue #78](https://github.com/MAKU-VBA-GBT-II/group-e/issues/78) üzerindeki yorumlarda korunmuştur. Aday fiyatlar üretim canlı verisine eklenmemiştir.
- Yeni perakende kaynak araştırması bu kapanış kapsamında durdurulmuştur.

### 3. İlgili değişiklikler ve testler

- [PR #84 — fire-zayiat referans tablosu](https://github.com/MAKU-VBA-GBT-II/group-e/pull/84) birleştirildi.
- [PR #85 — günlük Hal API/PDF akışı](https://github.com/MAKU-VBA-GBT-II/group-e/pull/85) birleştirildi.
- [PR #84 birleştirme sonrası çapraz işletim sistemi testleri](https://github.com/MAKU-VBA-GBT-II/group-e/actions/runs/52705078917): Ubuntu, macOS ve Windows başarılı.
- [PR #85 birleştirme sonrası çapraz işletim sistemi testleri](https://github.com/MAKU-VBA-GBT-II/group-e/actions/runs/52705148487): Ubuntu, macOS ve Windows başarılı.
- Günlük iş akışı Hal adımında erişim kontrolü nedeniyle başarısız; perakende adımı 9/19 kayıtla tamamlandı.

## Ajan 1 kapanış kararı

Ajan 1'in kod/iş akışı teslimi ve doğrulanabilen veri seti bu raporla kapatılmıştır. **Bu, 19/19 Hal veya 19/19 perakende verisinin tamamlandığı anlamına gelmez.** Açık kalan veri kısıtları yukarıda kayıt altına alınmıştır. Yeni kaynak araştırması yapılmayacak; mevcut 9/19 perakende kayıtları ve Issue #78'deki 10 ürün aday notları korunacaktır.
---

name: ajan1-teslim

description: Islenmis piyasa fiyatlarini dogrular ve Ajan 2 icin teslim eder.

---



# Ajan 1 - Veri Teslimi



## Amaç



İşlenmiş hal fiyatlarını ortak mesaj sözleşmesine uygun şekilde Ajan 2'ye teslim etmek.



## Girdi



\- data/ajan1-hal-cikti.json

\- docs/mesaj-bicimi.md



## İşlem Adımları



1\. JSON dosyasının mevcut olduğunu kontrol et.

2\. Zorunlu alanları kontrol et.

3\. Ürün adlarını ve fiyat aralıklarını doğrula.

4\. Veri tarihini kontrol et.

5\. Kaynak adreslerini ve üretim zamanlarını doğrula.

6\. Ölçü biriminin TL/kg olduğunu kontrol et.

7\. Kullanılan araç ve veri toplama yöntemini belirt.

8\. Geçerli JSON çıktısını Ajan 2'ye teslim et.



## Kabul Kriterleri



\- mesaj\_tipi değeri piyasa\_verisi olmalıdır.

\- ureten\_ajan değeri ajan-1 olmalıdır.

\- Dört geçerli ürün kaydı bulunmalıdır.

\- Zorunlu alanlar eksiksiz olmalıdır.

\- Veri üç günden eski olmamalıdır.

\- Yerel yedek veri canlı veri olarak gösterilmemelidir.



## Hata Yönetimi



Doğrulama başarısızsa veriyi teslim etme. Hatalı alanları ve hata gerekçesini bildir. Veri yeniden toplandıktan sonra doğrulamayı tekrarla.



## Çıktı



`data/ajan1-hal-cikti.json`



## Devir Teslim



Ajan 2'ye dosya yolu, veri tarihi, kayıt sayısı, ölçü birimi ve veri toplama yöntemi bildirilir.

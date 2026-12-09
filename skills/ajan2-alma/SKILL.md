---
name: ajan2-alma
description: Ajan 1'den gelen dış piyasa verisini (data/ajan1-hal-cikti.json) ve şirketin temizlenmiş G2 sentetik satış verisini (data/perakende-satislari-g2.csv) şema, veri tipi, ölçü birimi, mantıksal tutarlılık ve tazelik açısından denetleyip geçersiz girdilerde docs/mesaj-bicimi.md sözleşmesine uygun red zarfı üreten veri alma ve kalite doğrulama becerisi.
---

# Ajan 2 — Veri Alma ve Kalite Doğrulama Becerisi (ajan2-alma)

## 1. Rol, Amaç ve Sorumluluk Sınırı
Bu beceri, çoklu ajan boru hattında Ajan 1 (Dış Piyasa Veri Toplayıcı) ile Ajan 2 (Birleştirme ve Analiz Motoru) arasındaki kalite kapısıdır (Quality Gate).
* Temel Görev: Dış piyasadan gelen Antalya Toptancı Hali bülteni (data/ajan1-hal-cikti.json) ile şirketin iç perakende satış verisinin (data/perakende-satislari-g2.csv) yapısal bütünlüğünü, birim standardını ve güncelliğini doğrulamak.
* Sorumluluk Sınırı: Bu beceri hesaplama veya birleştirme yapmaz. Girdi verileri tüm doğrulama kapılarından geçerse kontrolü ajan2-isleme becerisine devreder; tek bir kural bile ihlal edilirse analizi durdurur ve docs/mesaj-bicimi.md sözleşmesine uygun hata_bildirimi (red zarfı) üretir.

## 2. Girdi Kaynakları ve Ön Koşullar (Preconditions)
İşlem başlamadan önce çalışma dizininde aşağıdaki dosyaların varlığı ve okunabilirliği kontrol edilir:
1. Dış Piyasa Kaynağı: data/ajan1-hal-cikti.json (UTF-8 kodlamalı JSON)
2. İç Şirket Kaynağı: data/perakende-satislari-g2.csv (UTF-8 / UTF-8-SIG kodlamalı CSV veya TSV)
3. Ortak Mesaj Sözleşmesi: docs/mesaj-bicimi.md

## 3. Adım Adım Doğrulama Protokolü (Execution Workflow)

### Adım 1: Zarf ve Üst Veri Doğrulaması (Dış Piyasa JSON)
* Dosya sözdizimi geçerli bir JSON nesnesi olmalıdır; ayrıştırma hatası oluşursa işlem VAL_SCHEMA_ERROR koduyla sonlandırılır.
* Kök dizinde mesaj_tipi anahtarı bulunmalı ve değeri birebir "piyasa_verisi" olmalıdır.
* Kök dizinde kayitlar anahtarı bulunmalı, veri tipi array (liste) olmalı ve içinde en az 1 ürün kaydı (len(kayitlar) >= 1) yer almalıdır.

### Adım 2: Kayıt Bazlı Zorunlu Alan ve Veri Tipi Sözleşmesi
kayitlar listesindeki her bir nesne için aşağıdaki 6 zorunlu alan eksiksiz ve boş olmayan (null, "" veya yalnızca boşluk değil) biçimde doğrulanır:
* urun (string): Boş olmayan geçerli ürün adı (Örn: "Elma", "Biber", "Domates", "Salatalık") -> İhlal kodu: VAL_MISSING_FIELD
* kategori (string): Pilot dikey kapsamı gereği "Gıda" değerini taşımalıdır -> İhlal kodu: VAL_MISSING_FIELD
* piyasa_min_fiyat (float / int): Sayısal tipe dönüştürülebilir ve > 0 olmalıdır -> İhlal kodu: VAL_SCHEMA_ERROR
* piyasa_max_fiyat (float / int): Sayısal tipe dönüştürülebilir, > 0 ve piyasa_max_fiyat >= piyasa_min_fiyat olmalıdır -> İhlal kodu: VAL_SCHEMA_ERROR
* birim (string): Standart ağırlık birimi olan "TL/kg" değerine birebir eşit olmalıdır -> İhlal kodu: VAL_UNIT_MISMATCH
* veri_tarihi (string): ISO-8601 (YYYY-MM-DD) formatında geçerli takvim tarihi olmalıdır -> İhlal kodu: VAL_MISSING_FIELD

### Adım 3: Veri Tazeliği Denetimi (Freshness & Staleness Gate)
* Taze meyve-sebze fiyatlarında yüksek günlük oynaklık bulunduğundan, dış piyasa verisinin güncel olması zorunludur.
* Referans çalışma tarihi, çalıştırma gününün UTC tarihidir (sabit bir tarih yazılmaz); her kaydın veri_tarihi değeri bu tarihe göre kontrol edilir: gun_farki = (referans_tarih - veri_tarihi).days
* Eğer gun_farki > 3 ise kayıt "Bayat Veri (Stale Data)" kabul edilir ve VAL_STALE_DATA hata koduyla reddedilir.
* Eğer gun_farki < 0 ise gelecek tarihli hatalı kayıt kabul edilir ve VAL_SCHEMA_ERROR koduyla reddedilir.

### Adım 4: İç Şirket Satış Tablosu Doğrulaması (data/perakende-satislari-g2.csv)
* Dosyanın var olduğu ve boş olmadığı kontrol edilir.
* Başlık satırında şu 8 sütunun tamamı bulunmalıdır: satis_id, tarih, urun, kategori, adet, birim_fiyat, toplam_tutar, magaza.
* kategori == "Gıda" ve magaza == "Antalya" koşulunu sağlayan en az 1 geçerli satış kaydı bulunduğu doğrulanır.

## 4. Hata Yönetimi ve Red Zarfı Üretim Kuralı
Yukarıdaki adımlardan herhangi biri başarısız olursa analiz aşamasına (ajan2-isleme) kesinlikle geçilmez. Ajan 2, hatayı tespit ettiği anda data/ajan2-red-cikti.json dosyasını mesaj_tipi: "hata_bildirimi", ureten_ajan: "ajan-2", hedef_ajan: "ajan-1", durum: "red", hata_kodu, red_gerekcesi ve hatali_ornek alanlarıyla üretir. Sözleşme uyumu için aynı zarfa gerekce ve sorunlu_alanlar alanları da eklenir.

## 5. Öz Denetim Kontrol Listesi (Self-Check)
* Eksik alan içeren bir girdi verildiğinde VAL_MISSING_FIELD ile duruyor mu?
* "TL/adet" gibi yanlış birim verildiğinde VAL_UNIT_MISMATCH ile duruyor mu?
* 3 günden eski tarihli veri verildiğinde VAL_STALE_DATA ile red zarfı üretiyor mu?
* Geçerli veride sessizce onay verip ajan2-isleme aşamasına geçiş yapıyor mu?

## 6. Çalıştırma ve Kanıt
* Tek komut: `python src/ajan2_analiz.py`
* Başarılı akışta üretilen dosyalar: `data/ajan2-analiz-cikti.json` (ajan2-isleme + ajan2-teslim) ve `data/ajan2-red-cikti.json` (bayat tarihli bozuk girdi için red kanıtı).
* Doğrulama hatasında `data/ajan2-analiz-cikti.json` üretilmez; yalnızca gerçek hata kodunu taşıyan `data/ajan2-red-cikti.json` yazılır.

# Duyuru 10: Çok Ajanlı Şirket Programı — RetailE Öneri ve Roller

## 1. Senaryo Tanımı
**Şirket:** RetailE (Grup E — Perakende)  
**Ana İş:** Haftalık stok ve fiyat planı oluşturma.  

RetailE, Antalya, Burdur, Isparta ve Konya Merkez şubelerindeki haftalık ürün stok ve satış fiyatlarını piyasadaki güncel hal ve zincir market verileriyle karşılaştırarak bütçe uyumlu haftalık sipariş ve fiyat stratejisi belirler.

## 2. Üç Ajanın Birer Cümlelik Tanımı
- **Ajan 1 (Piyasa Veri Toplayıcı):** Belirlenen açık hal ve zincir market web sayfalarını (JavaScript tabanlı dinamik sayfalar için tarayıcı otomasyonu kullanarak) tarar ve güncel ürün fiyatlarını kaynak bağlantısı ile üretim zamanını ekleyerek yapılandırılmış biçimde toplar.
- **Ajan 2 (Stok ve Fiyat Birleştirici):** Ajan 1'den gelen güncel dış piyasa fiyatlarını şirketin sentetik perakende satış ve stok verileriyle birleştirerek kâr marjı ve talep tahmini doğrultusunda haftalık sipariş listesi ile fiyat önerisi hesaplar.
- **Ajan 3 (Denetim ve Onay Sorumlusu):** Ajan 2'nin ürettiği haftalık sipariş listesini belirlenen bütçe eşiğine ve veri güncellik kuralına göre denetler; 3 günden eski fiyat verisi veya tutarsızlık varsa işi gerekçesiyle geri gönderir, uygunsa nihai raporu onaylar.

## 3. Web Kaynakları Listesi ve Uyumluluk Kontrolü

| Kaynak Adı | Web Adresi (URL) | Sağlayacağı Veri | Tarayıcı Gereksinimi | `robots.txt` ve Kullanım Şartları Kontrolü |
| :--- | :--- | :--- | :--- | :--- |
| **Antalya Büyükşehir Belediyesi Hal Fiyatları** | `https://www.antalya.bel.tr/hal-fiyatlari` | Günlük yaş sebze, meyve ve temel gıda taban/tavan birim fiyatları (`urun`, `birim_fiyat`, `tarih`) | **Evet (Tarayıcı Gerekli)** — Sayfa içeriği ve tarih filtreleri JavaScript ile dinamik yüklenmektedir (Playwright / Headless Chrome kullanılacak). | `robots.txt` herkese açık dizinlere izin vermektedir; giriş/CAPTCHA yoktur, kişisel veri toplanmaz ve istekler arasına bekleme süresi (`sleep`) eklenir. |
| **CIMRI Açık Ürün Kataloğu** | `https://www.cimri.com/market` | Gıda, kozmetik ve ev-yaşam ürünlerindeki güncel piyasa fiyat aralıkları (`urun`, `kategori`, `min_fiyat`, `max_fiyat`) | **Evet (Tarayıcı Gerekli)** — Dinamik fiyat listeleme ve sayfalama yapısı tarayıcı otomasyonu gerektirir. | Yalnızca herkese açık katalog sayfaları taranır; kullanıcı yorumu veya kişisel profil verisi çekilmez, `robots.txt` kurallarına ve istek hızı sınırlarına uyulur. |
| **TCMB Döviz ve Enflasyon Açık Veri Sayfası** | `https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+page+site+area/bugun` | Güncel kur ve piyasa referans göstergeleri (maliyet değişim eşiği kontrolü için) | **Hayır (Standart HTTP/HTML)** — Statik tablo yapısı doğrudan ayrıştırılabilir. | Kamuya açık resmi kurum verisidir; `robots.txt` engeli yoktur, ticari olmayan akademik analiz kapsamında kaynak gösterilerek kullanılır. |

## 4. Rol Dağılımı ve Abonelikler

Program ajanları ACP (Agent Client Protocol) üzerinden çalıştırılacak olup, program içinde gömülü API anahtarı bulunmayacak ve kullanıcının yerel aboneliği/aracı üzerinden çalışacaktır.

| Üye Adı Soyadı | GitHub Kullanıcı Adı | Yeni Görev Rolü | Sorumluluk Özeti | Kullanılan Yapay Zeka / Abonelik |
| :--- | :--- | :--- | :--- | :--- |
| **Emin Umut Kılıç** | `@Umutklcc` | **Çekirdek ve Arayüz** | ACP bağlantısı, ajanların başlatılması, mesaj yönlendirme, izin ve ilerleme ekranı, oturum kayıtlarının (log) tutulması | **Gemini** *(ACP uyumlu yerel istemci/CLI desteğiyle)* |
| **Yaşar Coşkun** | `@yasar07488` | **Ajan 1** | Tarayıcı aracı ile açık hal ve market sayfalarından canlı ürün/fiyat verisi toplama (`alma`, `isleme`, `teslim` skill'leri) | **ChatGPT** *(Codex / ChatGPT aboneliği)* |
| **Burak Talha Demir** | `@buraktalhademir` | **Ajan 2** | Toplanan piyasa verisini şirket satış/stok verisiyle birleştirip haftalık sipariş ve fiyat listesi üretme | **ChatGPT ve Gemini** |
| **Sena Çiftçi** | `@senacifci5-prog` | **Ajan 3** | Bütçe eşiği ve 3 günlük fiyat güncelliği denetimi, hatalı/bayat işi gerekçesiyle geri gönderme, son çıktı onayı | **Gemini** |
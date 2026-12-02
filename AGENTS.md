# RetailE – Yapay Zekâ Ajan Skill Envanteri (AGENTS.md)

Bu dosya, projede yer alan tüm rollerin yapay zekâ ajanları ile icra edeceği skill'lerin merkezi envanteridir.

---

## 1. Skill Listesi ve Envanter

| Rol | Görev Kodu | Sorumlu | Skill Yolu | İşlevi | Durum |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BE** | G1-veri | Yaşar Coşkun | `skills/be-veri/SKILL.md` | Sabit tohumlu sentetik perakende satış verisi ve veri sözlüğü üretir. | Hazır |
| **DQ** | G1-analiz | Sena Çiftçi | `skills/dq-analiz/SKILL.md` | BE verisini okur; 5 temel metrik, 3 gözlem ve 1 eylem önerisi çıkarır. | Hazır |
| **FE** | G1-gorsel | Burak T. Demir | `skills/fe-gorsel/SKILL.md` | BE verisi ve DQ metrikleriyle zaman serisi ve kategori kırılım grafikleri çizer. | Hazır |
| **DQ** | G1-test | Sena Çiftçi | `skills/dq-test/SKILL.md` | Veri şeması ve kalite denetimi için 5 test senaryosu çalıştırır/doğrular. | Hazır |
| **PM** | Raporlama | Umut Kılıç | `skills/pm-rapor/SKILL.md` | Sprint gidişatını, devir zincirini ve haftalık ilerleme raporunu derler. | Aktif |

---

## 2. G2 Rol Dağılımı (Issue #35, 8 Kasım 2026)

Görev 2'den itibaren roller şu şekilde güncellenmiştir (bkz. issue #35):

| Rol | Sorumlu | GitHub |
| :--- | :--- | :--- |
| **PM** | Emin Umut Kılıç | Umutklcc |
| **BE** | Burak Talha Demir | buraktalhademir |
| **DQ** | Yaşar Coşkun | yasar07488 |
| **FE** | Sena Çiftçi | senacifci5-prog |

Yukarıdaki Skill Envanteri tablosundaki "Sorumlu" sütunu Görev 1 (G1) üreticilerini gösterir; G2 sorumluları bu bölümdedir.

---

## 3. Skill Kullanım Rehberi
Ajan araçları ilgili görevi yürütürken yukarıdaki dizinlerde yer alan `SKILL.md` talimatlarını doğrudan okuyup uygular.
## Ajan 1 - Web Veri Toplama

### Skill Dosyalari

- skills/ajan1-alma/SKILL.md
- skills/ajan1-isleme/SKILL.md
- skills/ajan1-teslim/SKILL.md

### Veri Kaynagi

Antalya Buyuksehir Belediyesi Hal Fiyatlari.

### Calistirma

python src/ajan1_canli.py

### Cikti

data/ajan1-hal-cikti.json

### Kurallar

- Uc gunden eski veriler kullanilmaz.
- Kaynak ve uretim zamani kaydedilir.
- TL/kg olcu birimi korunur.
- Hata durumunda gecerli yerel yedek kullanilir.
- Kaynak kullanim kosullarina uyulur.

### Mevcut Durum

- Playwright ile canli veri toplama testi basarili.
- Test tarihi: 02.12.2026
- Alinan veri tarihi: 02.12.2026
- Dort urun kaydi basariyla dogrulandi.
- Otomatik tarih sorgulama sistemi calisiyor.
- Yerel yedek veri sistemi hazir.
- JSON dogrulama ve negatif fiyat testi basarili.
- Kaynak verilerinin yeniden paylasim kosullari
  henuz kesinlesmedi.
- Mistral Vibe 3.2.0 ile ACP baglanti testi basarili.
- ACP oturum olusturma ve mesaj testleri basarili.
- ACP gorev istegi end_turn sonucuyla tamamlandi.
- ACP uzerinden arac calistirma kaniti kontrol edilecek.

# RetailE – Yapay Zekâ Ajan Skill Envanteri (AGENTS.md)

Bu dosya, İnşa Haftası 1 kapsamında projede yer alan tüm rollerin Zed ACP uyumlu yapay zekâ ajanları ile icra edeceği skill'lerin merkezi envanteridir.

## 1. Rol ve Skill Envanteri

| Rol | Sorumlu | GitHub | ACP Aracı | Skill Yolları | Durum |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Çekirdek / PM** | Emin Umut Kılıç | `Umutklcc` | Gemini CLI (`gemini --experimental-acp`) | `docs/mesaj-bicimi.md`, `config.json` | **Tamamlandı** |
| **Ajan 1 (Web Veri Toplama)** | Yaşar Coşkun | `yasar07488` | Mistral Vibe (`vibe --acp`) | `skills/ajan1-alma/SKILL.md`<br>`skills/ajan1-isleme/SKILL.md`<br>`skills/ajan1-teslim/SKILL.md` | **Tamamlandı** |
| **Ajan 2 (Hesaplama & Analiz)** | Burak Talha Demir | `buraktalhademir` | OpenCode (ACP uyumlu) + Python 3.12 | `skills/ajan2-alma/SKILL.md`<br>`skills/ajan2-isleme/SKILL.md`<br>`skills/ajan2-teslim/SKILL.md` | **Tamamlandı** |
| **Ajan 3 (Denetim & Son Çıktı)** | Sena Çiftçi | `senacifci5-prog` | Python 3 + Zed ACP Uyumlu Ortam | `skills/ajan3-alma/SKILL.md`<br>`skills/ajan3-isleme/SKILL.md`<br>`skills/ajan3-teslim/SKILL.md` | **Tamamlandı** |

## 2. Aktif Ajan Spesifikasyonları

### Ajan 1 – Web Veri Toplama (Tamamlandı)
- **Skill Dosyaları:**
  - `skills/ajan1-alma/SKILL.md`
  - `skills/ajan1-isleme/SKILL.md`
  - `skills/ajan1-teslim/SKILL.md`
- **Veri Kaynağı:** Antalya Büyükşehir Belediyesi Hal Fiyatları (`https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat`)
- **Çalıştırma:** `python src/ajan1_canli.py`
- **Doğrulama:** `python src/ajan1_dogrulama.py`
- **Çıktı:** `data/ajan1-hal-cikti.json`
- **Kurallar ve Doğrulanan Kriterler:**
  - Canlı veri toplama (Playwright + Chromium + pdfplumber) ve `14.12.2026` tarihli 4 ürün kaydı (`Elma`, `Biber`, `Domates`, `Salatalık`) doğrulandı.
  - Üç günden eski veya ileri tarihli veriler otomatik reddedilir.
  - Tüm kayıtlarda `TL/kg` ölçü birimi, kaynak adresi ve ISO-8601 UTC üretim zamanı korunur.
  - Canlı kaynak erişilemezse işlem hata koduyla sonlanır; yerel PDF veya eski JSON çıktısı canlı veri yerine kullanılmaz.
  - Mistral Vibe 3.2.3 (`vibe-acp`) üzerinden ACP oturum ve görev akışı doğrulandı; repoda hiçbir API anahtarı veya `.env` dosyası yer almaz.

### Ajan 2 – Hesaplama ve Karar Motoru (Tamamlandı)
- **Skill Dosyaları:**
  - `skills/ajan2-alma/SKILL.md` (şema, birim ve tazelik kalite kapısı)
  - `skills/ajan2-isleme/SKILL.md` (Gıda/Antalya bazlı fizibilite ve kâr marjı)
  - `skills/ajan2-teslim/SKILL.md` (Ajan 3'e JSON zarf teslimi)
- **Girdi:** `data/ajan1-hal-cikti.json` (Ajan 1 canlı verisi) + `data/perakende-satislari-g2.csv` (şirket sentetik verisi)
- **Çalıştırma:** `python src/ajan2_analiz.py`
- **Çıktı:** `data/ajan2-analiz-cikti.json` (Ajan 3'e teslim) ve `data/ajan2-red-cikti.json` (gerekçeli red kanıtı)
- **Kurallar ve Doğrulanan Kriterler:**
  - Eksik alan → `VAL_MISSING_FIELD`, yanlış birim → `VAL_UNIT_MISMATCH`, 3 günden eski veri → `VAL_STALE_DATA`, gelecek tarih → `VAL_SCHEMA_ERROR` ile reddedilir.
  - Kapsam dışı kategoriler (`Elektronik`, `Giyim`, `Ev ve Yaşam`, `Kozmetik`) elenir ve `kapsam_disi_kategoriler` alanında listelenir.
  - Yeni veri üretilmez; yalnızca mevcut Ajan 1 çıktısı ile G2 sentetik verisi kullanılır.
  - Tüm parasal değerler 2, yüzdeler 1 ondalık basamağa yuvarlanır; repoda API anahtarı veya `.env` yoktur.

### Ajan 3 – Denetim ve Son Çıktı (Tamamlandı)
- **Skill Dosyaları:**
  - `skills/ajan3-alma/SKILL.md` (Ajan 2 analiz ve red zarfı sözleşme kontrolü)
  - `skills/ajan3-isleme/SKILL.md` (G2 CSV çapraz doğrulama ve formül kalite kapısı)
  - `skills/ajan3-teslim/SKILL.md` (yönetime final rapor ve ret zarfı üretimi)
- **Girdi:** `data/ajan2-analiz-cikti.json` + `data/ajan2-red-cikti.json` + `data/perakende-satislari-g2.csv`
- **Çalıştırma:** `python src/ajan3_denetim.py`
- **Çıktı:** `data/ajan3-final-cikti.json` (onaylı final karar zarfı), `reports/final-yonetici-raporu.md` (yönetici özet raporu) ve `data/ajan3-red-cikti.json` (formül hatası red test senaryosu)
- **Kurallar ve Doğrulanan Kriterler:**
  - G2 şirket verisindeki 30 genel `Gıda` ve 7 `Antalya` mağazası `Gıda` işlemi (`150.18 TL` ort. birim fiyat) bağımsız olarak çapraz doğrulandı.
  - Hatalı raf fiyatı formülü içeren test senaryosu `AUD_FORMULA_MISMATCH` koduyla reddedildi (`data/ajan3-red-cikti.json`).
  - Ajan 1 → Ajan 2 bayat veri red kanıtı (`VAL_STALE_DATA`) ve gizli anahtar/API hijyeni doğrulandı.

### Çekirdek / PM – Uçtan Uca Sözleşme ve ACP Doğrulaması (Tamamlandı)
- **Doğrulama Komutu:** `python -m unittest discover -s tests -v`
- **Test Dosyaları:** `tests/test_mesaj_bicimi.py`, `tests/test_cekirdek_acp.py`, `tests/test_capraz_os.py`
- **ACP Kaydı:** `runs/oturum-20261214-145802-fe77/oturum_kaydi.json` (Mistral Vibe 3.2.3, üç ajanlı oturum)

## 3. Arşiv: Önceki Aşamalar (G1 / G2)

| Aşama | Rol | Sorumlu | Skill Yolu | İşlev | Durum |
| :--- | :--- | :--- | :--- | :--- | :---: |
| G1 | BE | Yaşar Coşkun | `skills/be-veri/SKILL.md` | Sabit tohumlu sentetik perakende satış verisi üretir. | Arşiv |
| G1 | DQ | Sena Çiftçi | `skills/dq-analiz/SKILL.md` | 5 temel metrik, 3 gözlem ve 1 eylem önerisi çıkarır. | Arşiv |
| G1 | DQ | Sena Çiftçi | `skills/dq-test/SKILL.md` | Veri şeması ve kalite denetimi testlerini çalıştırır. | Arşiv |
| G1 | FE | Burak Talha Demir | `skills/fe-gorsel/SKILL.md` | Zaman serisi ve kategori kırılım grafikleri çizer. | Arşiv |
| G1 | PM | Emin Umut Kılıç | `skills/pm-rapor/SKILL.md` | Haftalık ilerleme ve devir zinciri raporunu derler. | Arşiv |

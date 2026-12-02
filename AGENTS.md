# RetailE – Yapay Zekâ Ajan Skill Envanteri (AGENTS.md)

Bu dosya, **İnşa Haftası 1** kapsamında projede yer alan tüm rollerin Zed ACP uyumlu yapay zekâ ajanları ile icra edeceği skill'lerin merkezi envanteridir.

## 1. İnşa Haftası 1 – Rol ve Skill Envanteri

| Rol | Sorumlu | GitHub | ACP Aracı | Skill Yolları | Durum |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Çekirdek / PM** | Emin Umut Kılıç | `Umutklcc` | Gemini CLI (`gemini --experimental-acp`) | `docs/mesaj-bicimi.md`, `config.json` | Tamamlandı |
| **Ajan 1 (Web Veri Toplama)** | Yaşar Coşkun | `yasar07488` | Mistral Vibe (`vibe --acp`) | `skills/ajan1-alma/SKILL.md`<br>`skills/ajan1-isleme/SKILL.md`<br>`skills/ajan1-teslim/SKILL.md` | Tamamlandı |
| **Ajan 2 (Hesaplama & Analiz)** | Burak Talha Demir | `buraktalhademir` | — | `skills/ajan2-*/SKILL.md` | Devam Ediyor |
| **Ajan 3 (Görselleştirme & Rapor)** | Sena Çiftçi | `senacifci5-prog` | — | `skills/ajan3-*/SKILL.md` | Devam Ediyor |

---

## 2. Aktif Ajan Spesifikasyonları

### Ajan 1 – Web Veri Toplama (Tamamlandı)
* **Skill Dosyaları:**
  * `skills/ajan1-alma/SKILL.md`
  * `skills/ajan1-isleme/SKILL.md`
  * `skills/ajan1-teslim/SKILL.md`
* **Veri Kaynağı:** Antalya Büyükşehir Belediyesi Hal Fiyatları (`https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat`)
* **Çalıştırma:** `python src/ajan1_canli.py`
* **Doğrulama:** `python src/ajan1_dogrulama.py`
* **Çıktı:** `data/ajan1-hal-cikti.json`
* **Kurallar ve Doğrulanan Kriterler:**
  * Canlı veri toplama (`Playwright + Chromium + pdfplumber`) ve 02.12.2026 tarihli 4 ürün kaydı (`Elma`, `Biber`, `Domates`, `Salatalık`) doğrulandı.
  * Üç günden eski veya ileri tarihli veriler otomatik reddedilir.
  * Tüm kayıtlarda `TL/kg` ölçü birimi, kaynak adresi ve ISO-8601 UTC üretim zamanı korunur.
  * Hata durumunda geçerli yerel PDF yedek mekanizması devreye girer.
  * Mistral Vibe 3.2.0 (`vibe --acp`) üzerinden ACP oturum ve görev akışı doğrulandı; repoda hiçbir API anahtarı veya `.env` dosyası yer almaz.

### Ajan 2 – Hesaplama ve Karar Motoru (Devam Ediyor)
* Ajan 1 çıktısını (`data/ajan1-hal-cikti.json`) ortak mesaj sözleşmesine (`docs/mesaj-bicimi.md`) göre tüketir ve birim uyumsuzluklarında standart red zarfı üretir.

### Ajan 3 – Görselleştirme ve Sunum (Devam Ediyor)
* Ajan 1 ve Ajan 2 çıktılarından özet rapor ve görseller üretir.

---

## 3. Arşiv: Önceki Aşamalar (G1 / G2)

| Aşama | Rol | Sorumlu | Skill Yolu | İşlev | Durum |
| :--- | :--- | :--- | :--- | :--- | :--- |
| G1 | BE | Yaşar Coşkun | `skills/be-veri/SKILL.md` | Sabit tohumlu sentetik perakende satış verisi üretir. | Arşiv |
| G1 | DQ | Sena Çiftçi | `skills/dq-analiz/SKILL.md` | 5 temel metrik, 3 gözlem ve 1 eylem önerisi çıkarır. | Arşiv |
| G1 | DQ | Sena Çiftçi | `skills/dq-test/SKILL.md` | Veri şeması ve kalite denetimi testlerini çalıştırır. | Arşiv |
| G1 | FE | Burak Talha Demir | `skills/fe-gorsel/SKILL.md` | Zaman serisi ve kategori kırılım grafikleri çizer. | Arşiv |
| G1 | PM | Emin Umut Kılıç | `skills/pm-rapor/SKILL.md` | Haftalık ilerleme ve devir zinciri raporunu derler. | Arşiv |

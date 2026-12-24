# Coklu ACP Araci Testi ve Temiz Kurulum Gunlugu

## 1. Iki Farkli Zed ACP Araci Karsilastirmasi

| Kosu Tarihi | Zed ACP Araci | Komut | Oturum Kaydi | Sure ve Davranis Farki | Sonuc |
|---|---|---|---|---|---|
| 09.12.2026 | OpenCode | opencode acp | runs/oturum-20261209-114408-5e1e/oturum_kaydi.json | 3 ajan sirayla JSON-RPC 2.0 uzerinden calistirildi; izin onaylari ve ciktilar tamamlandi (~45-60 sn). | Gecti |
| 14.12.2026 | Mistral Vibe | vibe-acp | runs/oturum-20261214-145802-fe77/oturum_kaydi.json | Canli 14.12.2026 Antalya hal PDF verisi (data/hal-14-12-2026.pdf) ile 3 ajan uctan uca yurutuldu (~55-70 sn). | Gecti |

- **Uyumluluk:** Her iki arac da initialize, session/new ve session/prompt JSON-RPC 2.0 protokolunu sorunsuz tamamlamistir.
- **Ortam Aktarimi:** Alt surec PATH basina .venv eklenmesi ve PYTHONUTF8=1 tanimlanmasi sayesinde bagimliliklar ve Turkce karakter ciktilari hatasiz calismistir.

## 2. Baska Ekip Uyesinde Temiz Klasor Kurulum Provasi

- **Testi Yapan Uye:** Yasar Coskun (@yasar07488 - Ajan 1 sorumlusu, cekirdek disi ekip uyesi)
- **Isletim Sistemi ve Python:** Windows 11, Python 3.12, Node.js kurulu
- **Kullanilan ACP Araci:** Mistral Vibe (vibe-acp)
- **Adimlar:** Depo temiz klasore klonlandi, yalnizca README.md adimlari ile python baslat.py calistirildi (.venv, requirements.txt ve Playwright Chromium kuruldu) ve web arayuzunden canli kosu tamamlandi (runs/oturum-20261214-145802-fe77).
- **Sonuc:** Kurulum ve canli kosu manuel mudahale olmadan basariyla tamamlandi.

## 3. Otomatik Birim ve Capraz-OS CI Testleri

- **Yerel Birim Testleri:** python -m unittest discover -s tests -v (9/9 gecti).
- **GitHub Actions 3-OS Matrisi:** ubuntu-latest, macos-latest ve windows-latest uzerinde 3/3 yesil tik.
## 4. Final Doğrulama ve Temiz Klon Testi (24.12.2026)
- **Testi Yapan:** Emin Umut Kılıç (`@Umutklcc`), Sena Çiftçi (`@senacifci5-prog`)
- **Ortam:** Windows 11, Python 3.13, temiz klon (`group-e-final`)
- **Çalıştırılan Komutlar:** `python baslat.py` ve `python -m unittest discover -s tests`
- **Birim Test Sonucu:** **68/68 geçti** (`14.076s`, `OK`)
- **Canlı ACP Oturum Kaydı:** `runs/oturum-20261224-064037-5e9c/oturum_kaydi.json` (Durum: `onay`, Geri Gönderme Turu: `0`)
- **Öne Çıkan Doğrulamalar:**
  - `Karnabahar` filtreli çalıştırmada ana 16 ürünlük gerçek kâr marjı tablosu (`Hal Fiyatı · Perakende Medyanı · Net Kâr · Gerçek Marj (%)`) korundu ve ezilmedi.
  - Ajan 3 bağımsız denetiminde ham hal/perakende uç sapma ve gramaj/çeşit uyarı kontrolü ile `VAL_STALE_DATA` test modu ayrımı (PR #74) doğrulandı.
  - GitHub Actions 3-OS CI matrisi yeşil (`3/3 check passed`).

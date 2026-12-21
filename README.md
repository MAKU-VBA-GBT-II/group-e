# RetailE - Grup E

VBA II (Veri Bilimi ve Analitik) dersi kapsamindaki **cok ajanli perakende veri sirketi simulasyonu** calisma deposudur.

## Sirket Senaryosu ve Ekip

RetailE; Antalya Buyuksehir Belediyesi gunluk hal fiyatlarini canli olarak toplayan, RetailE G2 perakende satis verisiyle (Gida / Antalya) birlestirip karlilik ve tazelik analizi yapan ve bagimsiz kalite denetimiyle hatali veya bayat ciktilari revizyona gonderen 3 ajanli bir veri sirketini simule eder.

| Ekip Uyesi | GitHub | Proje ve Ajan Sorumlulugu |
|---|---|---|
| Emin Umut KILIC | @Umutklcc | Proje Lideri (PM) & Cekirdek ACP Orkestrasyonu (src/cekirdek_acp.py, baslat.py) |
| Yasar COSKUN | @yasar07488 | Ajan 1 - Canli Hal Verisi Toplama ve Dogrulama (src/ajan1_canli.py) |
| Burak Talha DEMIR | @buraktalhademir | Ajan 2 - Karlilik Analizi ve Web Arayuzu (src/ajan2_analiz.py, src/arayuz_web.py) |
| Sena CIFTCI | @senacifci5-prog | Ajan 3 - Bagimsiz Kalite Denetimi ve Yonetici Raporu (src/ajan3_denetim.py) |

## On Kosullar

- **Python 3.10+**
- **Node.js** (npx tabanli ACP araclari icin)
- Yerel oturumu acik en az 1 Zed ACP araci (vibe-acp, claude-agent-acp, codex-acp veya opencode)

## Indirip Dogrudan Calistirma (Windows - macOS - Linux)

Depoyu klonladiktan veya final Release ZIP dosyasini indirdikten sonra tek komutla izole .venv sanal ortamini kurar, bagimliliklari ve Playwright Chromium tarayicisini yukler ve web arayuzunu acar:

    git clone https://github.com/MAKU-VBA-GBT-II/group-e.git
    cd group-e
    python baslat.py

*(macOS/Linux sistemlerde python3 baslat.py kullanilabilir. Yalnizca kurulum ve ortam dogrulamasi icin python baslat.py --sadece-kur calistirilir.)*

## Web Arayuzu

`python baslat.py` komutu ile acilan yerel web arayuzu; urun/kategori filtresi, fire + lojistik orani (%), minimum hedef kar marji (%), istege bagli satis CSV yukleme (.csv, maks. 2 MB), izin onay ekrani ve guvenli Durdur / Iptal butonunu tek ekranda sunar.

![RetailE Web Arayuzu](visuals/web-gui.png)

## Cok Ajanli Zed ACP Mimarisi ve Demo Araclari

1. **Ajan 1 (src/ajan1_canli.py):** Antalya Hal gunluk fiyatlarini (TL/kg) canli ceker, tarih tazeligini dogrular (data/ajan1-hal-cikti.json).
2. **Ajan 2 (src/ajan2_analiz.py):** Hal fiyatlarini RetailE G2 magaza satislariyla birlestirir; bayat veya eksik veriyi VAL_* kodlariyla reddeder (data/ajan2-analiz-cikti.json).
3. **Ajan 3 (src/ajan3_denetim.py):** Bagimsiz CSV capraz dogrulamasi ve formul denetimi yapar; tutarsizlikta revizyon dongusu baslatir, onayda reports/final-yonetici-raporu.md uretir.

Anahtarsiz ve 3 resmi demo aracini hazir iceren sablon dosya **config.example.json** (ve aktif config.json) icinde tanimlidir:

| Anahtar | Demo Araci | Resmi Zed ACP Komutu |
|---|---|---|
| vibe | Mistral Vibe | vibe-acp |
| claude | Claude Code | npx -y @agentclientprotocol/claude-agent-acp |
| codex | Codex (ChatGPT) | npx -y @agentclientprotocol/codex-acp |

## Gercek Uctan Uca Kosu Ozeti (runs/)

    [1/3] Ajan 1 (ajan1_canli)  -> 14.12.2026 Antalya Hal canli verisi (Elma, Biber, Domates, Salatalik - TL/kg) alindi (OK)
    [2/3] Ajan 2 (ajan2_analiz) -> Gida / Antalya fizibilite ve kar marji ozeti olusturuldu (OK)
    [3/3] Ajan 3 (ajan3_denetim)-> G2 CSV capraz dogrulama ve formul denetimi gecti -> ONAYLANDI
    Rapor: reports/final-yonetici-raporu.md
    Kayit: runs/oturum-20261214-145802-fe77/oturum_kaydi.json (Mistral Vibe: vibe-acp)

- Iki farkli ACP araci (opencode acp ve vibe-acp) karsilastirmasi ile temiz kurulum provasi ayrintilari **tests/test-log.md** ve **docs/demo-akisi.md** dosyalarindadir.

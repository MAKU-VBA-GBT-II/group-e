# RetailE – Grup E

VBA II (Veri Bilimi ve Analitik) dersi kapsamındaki **çok ajanlı perakende veri şirketi simülasyonu** çalışma deposudur.

## Şirket Senaryosu ve Ekip

RetailE; canlı perakende fiyat/kampanya akışı üreten, marj ve segment analizi çıkaran ve kalite denetimiyle hatalı çıktıları revizyona gönderen 3 ajanlı bir veri şirketini simüle eder.

| Ekip Üyesi | GitHub | Proje ve Ajan Sorumluluğu |
|---|---|---|
| Emin Umut KILIÇ | `@Umutklcc` | Proje Lideri (PM) & Çekirdek ACP Orkestrasyonu (`src/cekirdek_acp.py`, `baslat.py`) |
| Yaşar COŞKUN | `@yasar07488` | Ajan 1 – Canlı Veri Üretimi ve Pazar Eşleştirme (`src/ajan1_canli.py`) |
| Burak Talha DEMİR | `@buraktalhademir` | Ajan 2 – Kampanya/Marj Analizi ve Web Arayüzü (`src/ajan2_analiz.py`, `src/arayuz_web.py`) |
| Sena ÇİFTÇİ | `@senacifci5-prog` | Ajan 3 – Otomatik Kalite Denetimi ve Revizyon Döngüsü (`src/ajan3_denetim.py`) |

## Ön Koşullar

* **Python 3.10+**
* **Node.js** (`npx` tabanlı ACP araçları için)
* Yerel oturumu açık en az 1 Zed ACP aracı (`vibe-acp`, `claude-agent-acp`, `codex-acp` veya `opencode`)

## İndirip Doğrudan Çalıştırma (Windows · macOS · Linux)

Depoyu klonladıktan veya `final` Release ZIP'ini indirdikten sonra tek komutla izole `.venv` sanal ortamını kurar, bağımlılıkları ve Playwright Chromium tarayıcısını yükler ve web arayüzünü açar:

    git clone https://github.com/MAKU-VBA-GBT-II/group-e.git
    cd group-e
    python baslat.py

*(macOS/Linux sistemlerde `python3 baslat.py` kullanılabilir. Yalnızca kurulum doğrulaması için `python baslat.py --sadece-kur` çalıştırılır.)*

## Çok Ajanlı Zed ACP Mimarisi ve Araçlar

1. **Ajan 1 (`src/ajan1_canli.py`):** Canlı perakende verisi üretimi ve rakip fiyat/bant eşleştirme.
2. **Ajan 2 (`src/ajan2_analiz.py`):** Kampanya etkisi, kârlılık ve segment bazlı analitik raporlama.
3. **Ajan 3 (`src/ajan3_denetim.py`):** Otomatik kalite denetimi (DQ); tutarsızlık tespitinde geri bildirimle revizyon döngüsü başlatır.

Anahtarsız ve 3 resmî demo aracını hazır içeren şablon dosya **`config.example.json`** içinde tanımlıdır:

| Anahtar | Demo Aracı | Resmî Zed ACP Komutu |
|---|---|---|
| `vibe` | Mistral Vibe | `vibe-acp` |
| `claude` | Claude Code | `npx -y @agentclientprotocol/claude-agent-acp` |
| `codex` | Codex (ChatGPT) | `npx -y @agentclientprotocol/codex-acp` |

## Örnek Uçtan Uca Koşu Özeti (`runs/`)

    [1/3] Ajan 1 (ajan1_canli)  -> 120 perakende satiri ve rakip fiyat bandi uretildi (OK)
    [2/3] Ajan 2 (ajan2_analiz) -> Kampanya ve marj ozeti + grafik ciktilari olusturuldu (OK)
    [3/3] Ajan 3 (ajan3_denetim)-> Veri tutarlilik ve format denetimi gecti -> ONAYLANDI
    Kayit: runs/oturum-20261209-114408-5e1e/oturum_kaydi.json

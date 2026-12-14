# RetailE - Yapay Zeka Ajan Skill Envanteri (AGENTS.md)

## 1. Rol ve Skill Envanteri (9 Skill + Cekirdek)

| Rol | Sorumlu | GitHub | ACP Araci / Ortam | Skill ve Cekirdek Yollari | Durum |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Cekirdek / PM** | Emin Umut Kilic | Umutklcc | Zed ACP Orkestratoru (src/cekirdek_acp.py, baslat.py) | docs/mesaj-bicimi.md, docs/demo-akisi.md, config.json, config.example.json | Tamamlandi |
| **Ajan 1 (Web Veri Toplama)** | Yasar Coskun | yasar07488 | Mistral Vibe (vibe-acp) / OpenCode (opencode acp) | skills/ajan1-alma/SKILL.md, skills/ajan1-isleme/SKILL.md, skills/ajan1-teslim/SKILL.md | Tamamlandi |
| **Ajan 2 (Hesaplama & Analiz)** | Burak Talha Demir | buraktalhademir | OpenCode (opencode acp) / Web Arayuzu (src/arayuz_web.py) | skills/ajan2-alma/SKILL.md, skills/ajan2-isleme/SKILL.md, skills/ajan2-teslim/SKILL.md | Tamamlandi |
| **Ajan 3 (Denetim & Son Cikti)** | Sena Ciftci | senacifci5-prog | Zed ACP Uyumlu Ortam (src/ajan3_denetim.py) | skills/ajan3-alma/SKILL.md, skills/ajan3-isleme/SKILL.md, skills/ajan3-teslim/SKILL.md | Tamamlandi |

## 2. Aktif Ajan Spesifikasyonlari

- **Ajan 1:** Antalya Hal canli verisi (data/ajan1-hal-cikti.json, data/hal-14-12-2026.pdf) - skills/ajan1-alma, isleme, teslim
- **Ajan 2:** G2 perakende karlilik ve tazelik kapisi (data/ajan2-analiz-cikti.json, data/ajan2-red-cikti.json) - skills/ajan2-alma, isleme, teslim
- **Ajan 3:** CSV capraz dogrulama ve formul denetimi (data/ajan3-final-cikti.json, reports/final-yonetici-raporu.md) - skills/ajan3-alma, isleme, teslim
- **Cekirdek:** baslat.py, src/cekirdek_acp.py, src/arayuz_web.py, tests/test_capraz_os.py, tests/test_mesaj_bicimi.py

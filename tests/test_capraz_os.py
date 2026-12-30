"""Grup E (RetailE) — 3-OS Capraz Platform, Config ve ACP Zincir Dogrulama Testleri."""

import json
import importlib
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cekirdek_acp
from cekirdek_acp import CokAjanliOrkestrator, ayarlari_yukle, izole_ortam_olustur


class TestCaprazOSVeACP(unittest.TestCase):
    def test_01_config_resmi_demo_araclari_ve_utf8_bomsuz(self):
        for dosya_adi in ("config.json", "config.example.json"):
            ham = Path(dosya_adi).read_bytes()
            self.assertFalse(ham.startswith(b"\xef\xbb\xbf"), f"{dosya_adi} UTF-8 BOM icermemelidir.")
            cfg = json.loads(ham.decode("utf-8"))
            araclar = cfg["acp_araclari"]

            self.assertEqual(araclar["vibe"]["komut"], "vibe-acp")
            self.assertEqual(araclar["vibe"]["argumanlar"], [])
            self.assertIn("@agentclientprotocol/claude-agent-acp", " ".join(araclar["claude"]["argumanlar"]))
            self.assertIn("@agentclientprotocol/codex-acp", " ".join(araclar["codex"]["argumanlar"]))

    def test_02_izole_ortam_ve_pythonutf8_aktarimi(self):
        env = izole_ortam_olustur(".")
        self.assertEqual(env.get("PYTHONUTF8"), "1")

    def test_03_sabit_makine_yolu_hijyeni(self):
        yasakli_desenler = ("C:\\" + "Users\\", "C:/" + "Users/", "/Users" + "/", "/home" + "/")
        taranacak_uzantilar = (".py", ".md", ".json", ".yml", ".yaml")
        for kok, klasorler, dosyalar in os.walk("."):
            # Oturum gunlukleri gercek terminal komutlarini ve makineye ozgu calisma yollarini kaydedebilir.
            # Sabit yol hijyeni yalnizca kaynak/yapilandirma dosyalarinda denetlenir.
            # Ajan ciktilari ve oturum izleri gercek ACP komutlarini/ortam yollarini
            # izlenebilirlik icin saklar; kaynak kodu veya yapilandirma degildir.
            klasorler[:] = [k for k in klasorler if k not in (".git", ".venv", "__pycache__", "runs", "data")]
            for ad in dosyalar:
                if ad.endswith(taranacak_uzantilar):
                    yol = Path(kok) / ad
                    icerik = yol.read_text(encoding="utf-8", errors="ignore")
                    for desen in yasakli_desenler:
                        self.assertNotIn(desen, icerik, f"Sabit makine yolu tespit edildi ({desen}): {yol}")

    def test_04_sahte_acp_ile_uctan_uca_zincir_ve_geri_gonderme(self):
        # Testler arasinda kalmis modül seviyesi istemci yamalarini temizle.
        importlib.reload(cekirdek_acp)
        orkestrator_sinifi = cekirdek_acp.CokAjanliOrkestrator
        ayarlari_yukle = cekirdek_acp.ayarlari_yukle
        with tempfile.TemporaryDirectory() as gecici_dir:
            gecici = Path(gecici_dir)
            for klasor in ("src", "data", "reports", "skills", "tests"):
                if Path(klasor).exists():
                    shutil.copytree(klasor, gecici / klasor)

            ayarlar = ayarlari_yukle("config.example.json")
            ayarlar["varsayilan_acp_araci"] = "ci_sahte"
            ayarlar["acp_araclari"]["ci_sahte"] = {
                "ad": "CI Sahte ACP",
                "komut": sys.executable,
                "argumanlar": [str(gecici / "tests" / "sahte_acp_ajani.py")],
                "calisma_dizini": str(gecici),
            }
            ayarlar["cikti_yollari"]["runs_dizini"] = str(gecici / "runs")
            ayarlar["cikti_yollari"]["birlesik_rapor"] = str(gecici / "data" / "cekirdek-birlesik-cikti.json")

            eski_dizin = os.getcwd()
            try:
                os.chdir(gecici)
                ork = orkestrator_sinifi(ayarlar=ayarlar, secilen_arac="ci_sahte", izin_callback=lambda _: True)
                sonuc = ork.kosuyu_yurut("CI 3-OS test gorevi", red_senaryosu_testi=True)
                self.assertIn(sonuc["son_durum"], ("onay", "ust_sinirda_durdu"))
                self.assertGreaterEqual(sonuc["toplam_geri_gonderme_turu"], 1)
                self.assertEqual(sonuc["acp_session_id"], "ses_ci_3os_dogrulama")
            finally:
                os.chdir(eski_dizin)


if __name__ == "__main__":
    unittest.main()
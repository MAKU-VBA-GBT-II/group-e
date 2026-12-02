"""Grup E (RetailE) — Uçtan Uca Mesaj Sözleşmesi ve Boru Hattı Doğrulama Testleri.

Çalıştırma:
  python -m unittest discover -s tests -v
"""

import json
import os
import re
import unittest

AJAN2_3_ZORUNLU_ALANLAR = ("mesaj_tipi", "uretim_zamani", "ureten_ajan", "hedef_ajan")


def json_yukle(yol):
    assert os.path.exists(yol), f"Dosya bulunamadi: {yol}"
    with open(yol, mode="r", encoding="utf-8") as f:
        return json.load(f)


class TestMesajBicimiVeBoruHatti(unittest.TestCase):
    def test_01_tum_cikti_dosyalari_zorunlu_zarf_alanlarina_sahip(self):
        a1 = json_yukle("data/ajan1-hal-cikti.json")
        for alan in ("mesaj_tipi", "uretim_zamani", "ureten_ajan"):
            self.assertIn(alan, a1, f"data/ajan1-hal-cikti.json icinde '{alan}' alani eksik.")
            self.assertTrue(str(a1[alan]).strip(), f"data/ajan1-hal-cikti.json icinde '{alan}' alani bos.")

        dosyalar = [
            "data/ajan2-analiz-cikti.json",
            "data/ajan2-red-cikti.json",
            "data/ajan3-final-cikti.json",
            "data/ajan3-red-cikti.json",
        ]
        for yol in dosyalar:
            veri = json_yukle(yol)
            for alan in AJAN2_3_ZORUNLU_ALANLAR:
                self.assertIn(alan, veri, f"{yol} icinde '{alan}' alani eksik.")
                self.assertTrue(str(veri[alan]).strip(), f"{yol} icinde '{alan}' alani bos.")

    def test_02_ajan_yonlendirme_zinciri_dogru(self):
        a1 = json_yukle("data/ajan1-hal-cikti.json")
        a2 = json_yukle("data/ajan2-analiz-cikti.json")
        a3 = json_yukle("data/ajan3-final-cikti.json")

        self.assertEqual(a1["ureten_ajan"], "ajan-1")
        if "hedef_ajan" in a1:
            self.assertEqual(a1["hedef_ajan"], "ajan-2")

        self.assertEqual(a2["mesaj_tipi"], "analiz_sonucu")
        self.assertEqual(a2["ureten_ajan"], "ajan-2")
        self.assertEqual(a2["hedef_ajan"], "ajan-3")

        self.assertEqual(a3["mesaj_tipi"], "final_rapor")
        self.assertEqual(a3["ureten_ajan"], "ajan-3")
        self.assertEqual(a3["hedef_ajan"], "yonetim")
        self.assertEqual(a3["durum"], "ONAYLANDI")

    def test_03_kalite_kapisi_red_senaryolari_gecerli(self):
        a2_red = json_yukle("data/ajan2-red-cikti.json")
        self.assertEqual(a2_red["mesaj_tipi"], "hata_bildirimi")
        self.assertEqual(a2_red["ureten_ajan"], "ajan-2")
        self.assertEqual(a2_red["hedef_ajan"], "ajan-1")
        self.assertEqual(a2_red["durum"], "REDDEDILDI")
        self.assertEqual(a2_red["hata_kodu"], "VAL_STALE_DATA")

        a3_red = json_yukle("data/ajan3-red-cikti.json")
        self.assertEqual(a3_red["mesaj_tipi"], "hata_bildirimi")
        self.assertEqual(a3_red["ureten_ajan"], "ajan-3")
        self.assertEqual(a3_red["hedef_ajan"], "ajan-2")
        self.assertEqual(a3_red["durum"], "REDDEDILDI")
        self.assertEqual(a3_red["hata_kodu"], "AUD_FORMULA_MISMATCH")

    def test_04_skill_dosyalari_ve_rapor_mevcut(self):
        gerekli_dosyalar = [
            "docs/mesaj-bicimi.md",
            "AGENTS.md",
            "reports/final-yonetici-raporu.md",
            "skills/ajan1-alma/SKILL.md",
            "skills/ajan1-isleme/SKILL.md",
            "skills/ajan1-teslim/SKILL.md",
            "skills/ajan2-alma/SKILL.md",
            "skills/ajan2-isleme/SKILL.md",
            "skills/ajan2-teslim/SKILL.md",
            "skills/ajan3-alma/SKILL.md",
            "skills/ajan3-isleme/SKILL.md",
            "skills/ajan3-teslim/SKILL.md",
        ]
        for yol in gerekli_dosyalar:
            self.assertTrue(os.path.exists(yol), f"Eksik teslimat dosyasi: {yol}")

    def test_05_guvenlik_ve_gizli_anahtar_hijyeni(self):
        self.assertFalse(os.path.exists(".env"), "Repoda .env dosyasi bulunmamalidir.")
        yasakli_desenler = [
            re.compile(r"sk-[A-Za-z0-9]{20,}"),
            re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
            re.compile(r"ghp_[A-Za-z0-9]{30,}"),
        ]
        for kok, _, dosyalar in os.walk("."):
            if ".git" in kok:
                continue
            for ad in dosyalar:
                if ad.endswith((".py", ".md", ".json", ".csv")):
                    tam_yol = os.path.join(kok, ad)
                    with open(tam_yol, mode="r", encoding="utf-8", errors="ignore") as f:
                        icerik = f.read()
                    for desen in yasakli_desenler:
                        self.assertIsNone(desen.search(icerik), f"Gizli anahtar kalibi tespit edildi: {tam_yol}")


if __name__ == "__main__":
    unittest.main()
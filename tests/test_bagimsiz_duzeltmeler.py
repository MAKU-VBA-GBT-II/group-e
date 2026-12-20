"""Issue #62 (gercek marj hesabi) ve Issue #65 (web guvenlik) bagimsiz birim testleri.

Calistirma:
  python -m unittest tests.test_bagimsiz_duzeltmeler -v
"""

import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ajan2_analiz import (
    gercek_kar_marji_hesapla,
    gercek_marj_alanlari_olustur,
    kar_marji_siniflandir,
)
from arayuz_web import CSRF_TOKEN, HTML_SAYFA, DurumYoneticisi


class TestGercekKarMarji(unittest.TestCase):
    def test_formul_alanlari_dogru_hesaplanir(self):
        sonuc = gercek_kar_marji_hesapla(40.0, 60.0, 0.15)
        self.assertEqual(sonuc["gercek_birim_maliyet"], 46.0)
        self.assertEqual(sonuc["gercek_kar_tl"], 14.0)
        self.assertEqual(sonuc["gercek_net_marj_yuzde"], 23.3)

    def test_negatif_marj_hesaplanir(self):
        sonuc = gercek_kar_marji_hesapla(50.0, 40.0, 0.15)
        self.assertEqual(sonuc["gercek_birim_maliyet"], 57.5)
        self.assertEqual(sonuc["gercek_kar_tl"], -17.5)
        self.assertEqual(sonuc["gercek_net_marj_yuzde"], -43.8)

    def test_siniflandirma_esikleri(self):
        self.assertEqual(kar_marji_siniflandir(25.0), "Yüksek Kâr Fırsatı")
        self.assertEqual(kar_marji_siniflandir(10.0), "Orta Marj")
        self.assertEqual(kar_marji_siniflandir(9.9), "Düşük / Negatif Marj (Riskli)")
        self.assertEqual(kar_marji_siniflandir(-5.0), "Düşük / Negatif Marj (Riskli)")

    def test_perakende_yoksa_eski_sozlesme_korunur(self):
        self.assertIsNone(gercek_marj_alanlari_olustur({"urun": "Elma"}, 40.0))

    def test_perakende_varsa_alanlar_eklenir(self):
        alanlar = gercek_marj_alanlari_olustur(
            {
                "urun": "Elma",
                "perakende_medyan": 60.0,
                "perakende_min_fiyat": 55.0,
                "perakende_max_fiyat": 65.0,
            },
            40.0,
        )
        self.assertEqual(alanlar["perakende_medyan"], 60.0)
        self.assertEqual(alanlar["gercek_net_marj_yuzde"], 23.3)
        self.assertEqual(alanlar["kar_marji_sinifi"], "Orta Marj")
        self.assertEqual(alanlar["perakende_min_fiyat"], 55.0)
        self.assertEqual(alanlar["perakende_max_fiyat"], 65.0)


class TestWebGuvenlik(unittest.TestCase):
    def test_izin_zaman_asiminda_reddedilir(self):
        yonetici = DurumYoneticisi(izin_zaman_asimi_sn=0.05)
        sonuc = {}
        t = threading.Thread(
            target=lambda: sonuc.setdefault("karar", yonetici.izin_iste({"id": "1"}))
        )
        t.start()
        t.join(timeout=2)
        self.assertFalse(sonuc["karar"])

    def test_onceki_onay_sonraki_zaman_asimini_etkilemez(self):
        yonetici = DurumYoneticisi(izin_zaman_asimi_sn=0.2)
        onay_sonuc = {}
        t = threading.Thread(
            target=lambda: onay_sonuc.setdefault("karar", yonetici.izin_iste({"id": "1"}))
        )
        t.start()
        time.sleep(0.02)
        yonetici.izin_cevapla(True)
        t.join(timeout=2)
        self.assertTrue(onay_sonuc["karar"])

        yonetici.izin_zaman_asimi_sn = 0.05
        self.assertFalse(yonetici.izin_iste({"id": "2"}))

    def test_html_xss_ve_csrf_duzeltmeleri(self):
        self.assertNotIn("tr.innerHTML", HTML_SAYFA)
        self.assertIn("td.textContent", HTML_SAYFA)
        self.assertIn("__CSRF_TOKEN__", HTML_SAYFA)
        self.assertIn("X-CSRF-Token", HTML_SAYFA)
        self.assertTrue(CSRF_TOKEN)


if __name__ == "__main__":
    unittest.main()

"""Ajan 3'un ham dosyalardan bagimsiz hesap denetimi."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import ajan3_denetim as ajan3


class Ajan3BagimsizDenetimTest(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.dizin = Path(gecici.name)
        self._yaz("ajan1-hal-cikti.json", [{
            "urun": "Domates", "veri_tarihi": "2026-12-30",
            "piyasa_min_fiyat": 15.0, "piyasa_max_fiyat": 25.0,
        }])
        self._market_yaz(50.0)
        self.minimum_gun = 1
        # maliyet = 20 / (1 - 0.20) = 25; marj = (50 - 25) / 50 = %50
        self.ajan2 = [{
            "urun": "Domates", "fire_lojistik_dahil_maliyet": 25.0, "market_medyani": 50.0,
            "bugun_marj_yuzde": 50.0, "hedef_marj_yuzde": 50.0,
            "onerilen_raf_fiyati": 50.0, "tedarik_karari": "Normal Alım",
        }]

    def _yaz(self, ad, kayitlar):
        (self.dizin / ad).write_text(json.dumps({"kayitlar": kayitlar}), encoding="utf-8")

    def _market_yaz(self, fiyat):
        self._yaz("ajan1-perakende-cikti.json", [{
            "urun": "Domates", "veri_tarihi": "2026-12-30", "perakende_fiyat_tl_kg": fiyat,
        }])

    def _denetle(self):
        hesaplar = ajan3.bagimsiz_hesapla(self.dizin, 0.20, {"minimum_hedef_gun_sayisi": self.minimum_gun})
        return ajan3.bagimsiz_karsilastir(self.ajan2, hesaplar)

    def test_dogru_tablo_onaylanir(self):
        self.assertTrue(self._denetle()[0])

    def test_market_fiyati_bozulunca_red(self):
        self._market_yaz(80.0)
        onayli, kod, *_ = self._denetle()
        self.assertFalse(onayli)
        self.assertEqual(kod, "AUD_INDEPENDENT_MISMATCH")

    def test_yanlis_karar_red(self):
        self.ajan2[0]["tedarik_karari"] = "Öncelikli Alım"
        self.assertFalse(self._denetle()[0])

    def test_eksik_urun_red(self):
        self.ajan2 = []
        self.assertFalse(self._denetle()[0])

    def _gunleri_ekle(self, *tarihler):
        for klasor, alanlar in (
            ("hal-gecmis", {"piyasa_min_fiyat": 15.0, "piyasa_max_fiyat": 25.0}),
            ("perakende-gecmis", {"perakende_fiyat_tl_kg": 50.0}),
        ):
            (self.dizin / klasor).mkdir(exist_ok=True)
            for tarih in tarihler:
                self._yaz(f"{klasor}/{tarih}.json", [{"urun": "Domates", "veri_tarihi": tarih, **alanlar}])

    def test_iki_gunle_oneri_red(self):
        self.minimum_gun = 3
        self._gunleri_ekle("2026-12-29")
        onayli, kod, *_ = self._denetle()
        self.assertFalse(onayli)
        self.assertEqual(kod, "AUD_INSUFFICIENT_DAYS")

    def test_iki_gunle_onerisiz_tablo_onaylanir(self):
        self.minimum_gun = 3
        self._gunleri_ekle("2026-12-29")
        self.ajan2[0].update(
            hedef_marj_yuzde=None, onerilen_raf_fiyati=None, tedarik_karari="yeterli gün yok (2/3)"
        )
        self.assertTrue(self._denetle()[0])

    def test_uc_gunle_oneri_onaylanir(self):
        self.minimum_gun = 3
        self._gunleri_ekle("2026-12-28", "2026-12-29")
        self.assertTrue(self._denetle()[0])


if __name__ == "__main__":
    unittest.main()

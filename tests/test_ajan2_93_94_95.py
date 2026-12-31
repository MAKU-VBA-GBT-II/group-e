"""Issue #93, #94 ve #95 — Ajan 2 karar, yeterli gün ve fire oranı kuralları."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
SRC = KOK / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import ajan2_analiz
import arayuz_web

GECERLI_CSV = (
    "satis_id,tarih,urun,kategori,adet,birim_fiyat,toplam_tutar,magaza\n"
    "1,2026-12-10,Cay,Gıda,2,100.0,200.0,Antalya\n"
    "2,2026-12-11,Makarna,Gıda,3,50.0,150.0,Ankara\n"
)


def _json_yaz(yol: Path, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def _hal_kaydi(urun, fiyat, tarih):
    return {
        "urun": urun,
        "kategori": "Gıda",
        "piyasa_min_fiyat": fiyat,
        "piyasa_max_fiyat": fiyat,
        "birim": "TL/kg",
        "veri_tarihi": tarih,
        "kaynak": "test-hal",
    }


def _retail_kaydi(urun, fiyat, tarih):
    return {
        "urun": urun,
        "perakende_fiyat_tl_kg": fiyat,
        "veri_tarihi": tarih,
        "kaynak": "test-market",
    }


class TestAjan2YeniKurallar(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.data = self.root / "data"
        self.bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.gun1 = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        self.gun2 = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
        self.hal = self.data / "ajan1-hal-cikti.json"
        self.retail = self.data / "ajan1-perakende-cikti.json"
        self.cikti = self.data / "ajan2-analiz-cikti.json"
        self.red2 = self.data / "ajan2-red-cikti.json"
        self.csv = self.data / "perakende-satislari-g2.csv"
        self.param = self.root / "runs" / "_aktif_parametreler.json"

        _json_yaz(self.root / "config.json", {
            "marj_modeli_ayarlari": {
                "hedef_marj_gun_sayisi": 7,
                "minimum_hedef_gun_sayisi": 3,
                "karar_toleransi_yuzde": 2.0,
                "varsayilan_fire_orani": 0.15,
                "nakliye_gideri_tl_kg": 0.0,
            }
        })
        self.csv.parent.mkdir(parents=True, exist_ok=True)
        self.csv.write_text(GECERLI_CSV, encoding="utf-8")
        _json_yaz(self.data / "fire-zayiat-oranlari.json", {
            "kayitlar": [
                {"urun": "Domates", "fire_zayiat_orani_yuzde": 20},
                {"urun": "Elma", "fire_zayiat_orani_yuzde": 10},
                {"urun": "Mandalina", "fire_zayiat_orani_yuzde": 20},
                {"urun": "Biber (Kapya)", "fire_zayiat_orani_yuzde": None},
            ]
        })

    def tearDown(self):
        self._tmp.cleanup()

    def _gecmis_gunu_yaz(self, tarih, urun, hal_fiyat, retail_fiyat):
        _json_yaz(self.data / "hal-gecmis" / f"{tarih}.json", {
            "mesaj_tipi": "piyasa_verisi",
            "kayitlar": [_hal_kaydi(urun, hal_fiyat, tarih)],
        })
        _json_yaz(self.data / "perakende-gecmis" / f"{tarih}.json", {
            "mesaj_tipi": "perakende_piyasa_verisi",
            "veri_tarihi": tarih,
            "kayitlar": [_retail_kaydi(urun, retail_fiyat, tarih)],
        })

    def _guncel_veri_yaz(self, hal_kayitlari, retail_kayitlari, retail_tarih=None):
        _json_yaz(self.hal, {
            "mesaj_tipi": "piyasa_verisi",
            "kayitlar": hal_kayitlari,
        })
        _json_yaz(self.retail, {
            "mesaj_tipi": "perakende_piyasa_verisi",
            "veri_tarihi": retail_tarih or self.bugun,
            "kayitlar": retail_kayitlari,
        })

    def _calistir(self):
        with mock.patch.object(ajan2_analiz, "ROOT_DIR", self.root), mock.patch.object(
            ajan2_analiz, "HAL_VERI_YOLU", self.hal
        ), mock.patch.object(ajan2_analiz, "SIRKET_CSV_YOLU", self.csv), mock.patch.object(
            ajan2_analiz, "ANALIZ_CIKTI_YOLU", self.cikti
        ), mock.patch.object(ajan2_analiz, "RED_CIKTI_YOLU", self.red2), mock.patch.object(
            ajan2_analiz, "AKTIF_PARAM_YOLU", self.param
        ):
            with contextlib.redirect_stdout(io.StringIO()):
                ajan2_analiz.calistir()
        return json.loads(self.cikti.read_text(encoding="utf-8"))

    def _urun(self, cikti, ad):
        return {u["urun"]: u for u in cikti["urun_bazli_analizler"]}[ad]

    def test_93_sabit_minimum_kar_marji_kaldirildi(self):
        kaynak = (KOK / "src" / "ajan2_analiz.py").read_text(encoding="utf-8")
        self.assertNotIn("min_kar_marji_yuzde", kaynak)
        self.assertNotIn("Hedef Marj Altında", kaynak)

        for tarih in (self.gun1, self.gun2):
            self._gecmis_gunu_yaz(tarih, "Domates", 75.0, 99.0)
        self._guncel_veri_yaz(
            [_hal_kaydi("Domates", 75.0, self.bugun)],
            [_retail_kaydi("Domates", 99.0, self.bugun)],
        )
        _json_yaz(self.param, {
            "urun_filtresi": "Domates",
            "fire_lojistik_orani": 0.15,
            "min_kar_marji_yuzde": 90.0,
        })

        cikti = self._calistir()
        domates = self._urun(cikti, "Domates")
        self.assertEqual(domates["bugun_marj_yuzde"], 5.3)
        self.assertEqual(domates["hedef_marj_yuzde"], 5.3)
        self.assertEqual(domates["tedarik_karari"], "Normal Alım")
        self.assertNotIn("hedef_marj_saglandi", domates)
        self.assertNotIn("hedef_kar_marji_yuzde", domates)
        self.assertNotIn("min_kar_marji_yuzde", cikti["uygulanan_parametreler"])

    def test_94_iki_gun_oneri_yok_uc_gun_oneri_var(self):
        self._gecmis_gunu_yaz(self.gun1, "Domates", 75.0, 99.0)
        self._guncel_veri_yaz(
            [_hal_kaydi("Domates", 75.0, self.bugun)],
            [_retail_kaydi("Domates", 99.0, self.bugun)],
        )

        iki_gun = self._urun(self._calistir(), "Domates")
        self.assertEqual(iki_gun["hedef_veri_gun_sayisi"], 2)
        self.assertEqual(len(iki_gun["gunluk_marjlar"]), 2)
        self.assertEqual(iki_gun["fire_lojistik_dahil_maliyet"], 93.75)
        self.assertEqual(iki_gun["market_medyani"], 99.0)
        self.assertEqual(iki_gun["bugun_marj_yuzde"], 5.3)
        self.assertIsNone(iki_gun["hedef_marj_yuzde"])
        self.assertIsNone(iki_gun["onerilen_raf_fiyati"])
        self.assertEqual(iki_gun["hedef_uyari"], "yeterli gün yok (2/3)")
        self.assertEqual(iki_gun["tedarik_karari"], "yeterli gün yok (2/3)")

        self._gecmis_gunu_yaz(self.gun2, "Domates", 75.0, 99.0)
        uc_gun = self._urun(self._calistir(), "Domates")
        self.assertEqual(uc_gun["hedef_veri_gun_sayisi"], 3)
        self.assertEqual(uc_gun["hedef_marj_yuzde"], 5.3)
        self.assertIsNotNone(uc_gun["onerilen_raf_fiyati"])
        self.assertIsNone(uc_gun["hedef_uyari"])
        self.assertEqual(uc_gun["tedarik_karari"], "Normal Alım")

    def test_94_yetersiz_gunde_negatif_marj_alim_onerilmez(self):
        # Mandalina: maliyet 36.25, market 31.90 -> bugun marj -13.6
        self._gecmis_gunu_yaz(self.gun1, "Mandalina", 29.0, 31.9)
        self._guncel_veri_yaz(
            [_hal_kaydi("Mandalina", 29.0, self.bugun)],
            [_retail_kaydi("Mandalina", 31.9, self.bugun)],
        )

        mandalina = self._urun(self._calistir(), "Mandalina")
        self.assertEqual(mandalina["hedef_veri_gun_sayisi"], 2)
        self.assertEqual(mandalina["bugun_marj_yuzde"], -13.6)
        self.assertIsNone(mandalina["hedef_marj_yuzde"])
        self.assertIsNone(mandalina["onerilen_raf_fiyati"])
        self.assertEqual(mandalina["hedef_uyari"], "yeterli gün yok (2/3)")
        self.assertEqual(mandalina["tedarik_karari"], "Alım Önerilmez")

    def test_95_fire_orani_yoksa_sabit_oran_uygulanmaz_ve_maliyet_hesaplanmaz(self):
        self._guncel_veri_yaz(
            [
                _hal_kaydi("Domates", 50.0, self.bugun),
                _hal_kaydi("Biber (Kapya)", 100.0, self.bugun),
                _hal_kaydi("Brokoli", 50.0, self.bugun),
            ],
            [
                _retail_kaydi("Domates", 100.0, self.bugun),
                _retail_kaydi("Biber (Kapya)", 200.0, self.bugun),
                _retail_kaydi("Brokoli", 100.0, self.bugun),
            ],
        )
        _json_yaz(self.param, {"fire_lojistik_orani": 0.15})

        cikti = self._calistir()
        self.assertEqual(cikti["ozet_metrikler"]["fire_orani_olmayan_urun_sayisi"], 2)

        domates = self._urun(cikti, "Domates")
        self.assertEqual(domates["fire_orani"], 0.2)
        self.assertIsNotNone(domates["fire_lojistik_dahil_maliyet"])

        for ad in ("Biber (Kapya)", "Brokoli"):
            urun = self._urun(cikti, ad)
            self.assertIsNone(urun["fire_orani"])
            self.assertIsNone(urun["fire_orani_yuzde"])
            self.assertEqual(urun["fire_orani_kaynagi"], "fire oranı yok")
            self.assertIsNone(urun["fire_lojistik_dahil_maliyet"])
            self.assertIsNone(urun["gercek_birim_maliyet"])
            self.assertIsNone(urun["maliyet"])
            self.assertIsNone(urun["gercek_kar_tl"])
            self.assertIsNone(urun["bugun_marj_yuzde"])
            self.assertIsNone(urun["hedef_marj_yuzde"])
            self.assertIsNone(urun["onerilen_raf_fiyati"])
            self.assertEqual(urun["gunluk_marjlar"], [])
            self.assertEqual(urun["tedarik_karari"], "fire oranı yok")
            self.assertEqual(urun["marj_hesap_durumu"], "fire oranı yok")
            self.assertIsNotNone(urun["market_medyani"])

        with self.assertRaises(ValueError):
            ajan2_analiz.maliyet_hesapla(100.0, None, 0.0)

    def test_95_arayuz_varsayilan_fire_kullanmaz(self):
        kaynak = (KOK / "src" / "arayuz_web.py").read_text(encoding="utf-8")
        self.assertNotIn("fireOranInput", kaynak)
        self.assertNotIn("varsayilan_fire_orani", kaynak)

        _json_yaz(self.root / "config.json", {
            "marj_modeli_ayarlari": {
                "hedef_marj_gun_sayisi": 7,
                "minimum_hedef_gun_sayisi": 3,
                "karar_toleransi_yuzde": 2.0,
                "varsayilan_fire_orani": 0.15,
                "nakliye_gideri_tl_kg": 0.0,
            }
        })
        _json_yaz(self.data / "ajan2-analiz-cikti.json", {
            "uretim_zamani": "2026-12-31T00:00:00Z",
            "urun_bazli_analizler": [
                {
                    "urun": "Biber (Kapya)",
                    "hal_ortalama_maliyet": 100.0,
                    "market_medyani": 200.0,
                    "fire_orani": None,
                    "fire_lojistik_dahil_maliyet": None,
                    "bugun_marj_yuzde": None,
                    "hedef_marj_yuzde": None,
                    "hedef_veri_gun_sayisi": 0,
                    "hedef_uyari": None,
                    "tedarik_karari": "fire oranı yok",
                    "onerilen_raf_fiyati": None,
                },
                {
                    "urun": "Brokoli",
                    "hal_ortalama_maliyet": 50.0,
                    "market_medyani": 100.0,
                    "fire_orani": None,
                    "fire_lojistik_dahil_maliyet": None,
                    "bugun_marj_yuzde": None,
                    "hedef_marj_yuzde": None,
                    "hedef_veri_gun_sayisi": 0,
                    "hedef_uyari": None,
                    "tedarik_karari": "fire oranı yok",
                    "onerilen_raf_fiyati": None,
                },
            ],
        })
        with mock.patch.object(arayuz_web, "KOK_DIZIN", self.root):
            web = arayuz_web._marj_tablosu_verisi()
        rows = {r["urun"]: r for r in web["satirlar"]}
        for ad in ("Biber (Kapya)", "Brokoli"):
            self.assertIsNone(rows[ad]["fire_orani"])
            self.assertIsNone(rows[ad]["maliyet"])
            self.assertIsNone(rows[ad]["bugun_marj_yuzde"])
            self.assertEqual(rows[ad]["sinif"], "fire oranı yok")
            self.assertIn("fire oranı yok; maliyet hesaplanmaz", rows[ad]["denetim"])


if __name__ == "__main__":
    unittest.main()

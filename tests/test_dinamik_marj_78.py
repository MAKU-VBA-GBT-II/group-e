"""Issue #78 — dinamik hal/market marj modeli, rapor ve web tablosu ortakligi."""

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
import ajan3_denetim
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


class TestDinamikMarj78(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.data = self.root / "data"
        self.bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.gun1 = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        self.gun2 = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
        self.cikti = self.data / "ajan2-analiz-cikti.json"
        self.red2 = self.data / "ajan2-red-cikti.json"
        self.final = self.data / "ajan3-final-cikti.json"
        self.red3 = self.data / "ajan3-red-cikti.json"
        self.rapor = self.root / "reports" / "final-yonetici-raporu.md"
        self.param = self.root / "runs" / "_aktif_parametreler.json"
        self.csv = self.data / "perakende-satislari-g2.csv"
        self.hal = self.data / "ajan1-hal-cikti.json"
        self.retail = self.data / "ajan1-perakende-cikti.json"
        self._veri_yaz()

    def tearDown(self):
        self._tmp.cleanup()

    def _veri_yaz(self):
        _json_yaz(self.root / "config.json", {
            "marj_modeli_ayarlari": {
                "hedef_marj_gun_sayisi": 7,
                "minimum_hedef_gun_sayisi": 3,
                "karar_toleransi_yuzde": 2.0,
                "varsayilan_fire_orani": 0.05,
                "nakliye_gideri_tl_kg": 5.0,
            }
        })
        self.csv.parent.mkdir(parents=True, exist_ok=True)
        self.csv.write_text(GECERLI_CSV, encoding="utf-8")
        _json_yaz(self.data / "fire-zayiat-oranlari.json", {
            "kayitlar": [
                {"urun": "Domates", "fire_zayiat_orani_yuzde": 20},
                {"urun": "Elma", "fire_zayiat_orani_yuzde": 10},
                {"urun": "Biber (Kapya)", "fire_zayiat_orani_yuzde": None},
            ]
        })
        _json_yaz(self.hal, {
            "mesaj_tipi": "piyasa_verisi",
            "kayitlar": [
                _hal_kaydi("Domates", 50.0, self.bugun),
                _hal_kaydi("Elma", 50.0, self.bugun),
                _hal_kaydi("Biber (Kapya)", 100.0, self.bugun),
                _hal_kaydi("Brokoli", 50.0, self.bugun),
            ],
        })
        _json_yaz(self.retail, {
            "mesaj_tipi": "perakende_piyasa_verisi",
            "veri_tarihi": self.bugun,
            "kayitlar": [
                _retail_kaydi("Domates", 100.0, self.bugun),
                _retail_kaydi("Elma", 100.0, self.bugun),
            ],
        })
        for tarih, domates_hal in ((self.gun1, 40.0), (self.gun2, 44.0)):
            _json_yaz(self.data / "hal-gecmis" / f"{tarih}.json", {
                "mesaj_tipi": "piyasa_verisi",
                "kayitlar": [_hal_kaydi("Domates", domates_hal, tarih)],
            })
            _json_yaz(self.data / "perakende-gecmis" / f"{tarih}.json", {
                "mesaj_tipi": "perakende_piyasa_verisi",
                "veri_tarihi": tarih,
                "kayitlar": [_retail_kaydi("Domates", 100.0, tarih)],
            })

    def _calistir_ajan2(self):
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

    def _calistir_ajan3(self):
        with mock.patch.object(ajan3_denetim, "ROOT_DIR", self.root), mock.patch.object(
            ajan3_denetim, "ANALIZ_GIRIS_YOLU", self.cikti
        ), mock.patch.object(ajan3_denetim, "AJAN2_RED_YOLU", self.red2), mock.patch.object(
            ajan3_denetim, "SIRKET_CSV_YOLU", self.csv
        ), mock.patch.object(ajan3_denetim, "FINAL_JSON_YOLU", self.final), mock.patch.object(
            ajan3_denetim, "REPORTS_DIR", self.root / "reports"
        ), mock.patch.object(ajan3_denetim, "FINAL_MD_YOLU", self.rapor), mock.patch.object(
            ajan3_denetim, "AJAN3_RED_YOLU", self.red3
        ), mock.patch.object(ajan3_denetim, "AKTIF_PARAM_YOLU", self.param):
            with contextlib.redirect_stdout(io.StringIO()):
                ajan3_denetim.calistir()
        return json.loads(self.final.read_text(encoding="utf-8"))

    def test_eski_model_ve_sabit_esikler_kaldirildi(self):
        self.assertFalse((KOK / "src" / "urun_marj_modeli.py").exists())
        kaynak = (KOK / "src" / "ajan2_analiz.py").read_text(encoding="utf-8")
        self.assertNotIn("urun_marj_modeli", kaynak)
        self.assertNotIn("45.0", kaynak)
        self.assertNotIn("VARSAYILAN_YUKSEK_MARJ_ESIGI", kaynak)
        self.assertNotIn("VARSAYILAN_ORTA_MARJ_ESIGI", kaynak)
        self.assertNotIn("min_kar_marji_yuzde", kaynak)
        self.assertNotIn("Hedef Marj Altında", kaynak)
        self.assertNotIn("VARSAYILAN_FIRE_LOJISTIK_ORANI", kaynak)

    def test_gecmis_medyani_fire_nakliye_ve_karar(self):
        a2 = self._calistir_ajan2()
        urunler = {u["urun"]: u for u in a2["urun_bazli_analizler"]}
        domates = urunler["Domates"]
        # 50 / (1 - 0.20) + 5 = 67.50; gunluk marjlar: 40.0, 45.0, 32.5 -> medyan 40.0
        self.assertEqual(domates["fire_orani"], 0.2)
        self.assertEqual(domates["fire_orani_kaynagi"], "data/fire-zayiat-oranlari.json")
        self.assertEqual(domates["nakliye_gideri_tl_kg"], 5.0)
        self.assertEqual(domates["fire_lojistik_dahil_maliyet"], 67.5)
        self.assertEqual(domates["market_medyani"], 100.0)
        self.assertEqual(domates["bugun_marj_yuzde"], 32.5)
        self.assertEqual(domates["hedef_marj_yuzde"], 40.0)
        self.assertEqual(domates["hedef_veri_gun_sayisi"], 3)
        self.assertIsNone(domates["hedef_uyari"])
        self.assertEqual(domates["tedarik_karari"], "Bekle")
        self.assertEqual(domates["onerilen_raf_fiyati"], 112.5)

        # Tek gunluk gecmis: minimum gun dolmadigi icin hedef/raf/karar onerilmez.
        elma = urunler["Elma"]
        self.assertEqual(elma["hedef_veri_gun_sayisi"], 1)
        self.assertEqual(elma["hedef_uyari"], "yeterli gün yok (1/3)")
        self.assertEqual(elma["tedarik_karari"], "yeterli gün yok (1/3)")
        self.assertIsNone(elma["hedef_marj_yuzde"])
        self.assertIsNone(elma["onerilen_raf_fiyati"])
        self.assertEqual(elma["fire_orani"], 0.1)

        # Tablodaki null fire -> sabit varsayilan uygulanmaz, maliyet hesaplanmaz.
        kapya = urunler["Biber (Kapya)"]
        self.assertIsNone(kapya["fire_orani"])
        self.assertEqual(kapya["fire_orani_kaynagi"], "fire oranı yok")
        self.assertIsNone(kapya["fire_lojistik_dahil_maliyet"])
        self.assertIsNone(kapya["maliyet"])
        self.assertIsNone(kapya["market_medyani"])
        self.assertIsNone(kapya["bugun_marj_yuzde"])
        self.assertIsNone(kapya["hedef_marj_yuzde"])
        self.assertIsNone(kapya["onerilen_raf_fiyati"])
        self.assertEqual(kapya["tedarik_karari"], "fire oranı yok")
        self.assertEqual(kapya["marj_hesap_durumu"], "fire oranı yok")

        # Tabloda olmayan urun icin de sabit oran uygulanmaz.
        brokoli = urunler["Brokoli"]
        self.assertIsNone(brokoli["fire_orani"])
        self.assertIsNone(brokoli["fire_lojistik_dahil_maliyet"])
        self.assertEqual(brokoli["fire_orani_kaynagi"], "fire oranı yok")
        self.assertEqual(brokoli["tedarik_karari"], "fire oranı yok")

    def test_hal_ve_market_degisimi_hedef_oneri_ve_karari_degistirir(self):
        a2_ilk = self._calistir_ajan2()
        domates_ilk = {u["urun"]: u for u in a2_ilk["urun_bazli_analizler"]}["Domates"]

        # Hal fiyati duserse maliyet duser, bugunku marj yukselir, karar degisir.
        hal_veri = json.loads(self.hal.read_text(encoding="utf-8"))
        for k in hal_veri["kayitlar"]:
            if k["urun"] == "Domates":
                k["piyasa_min_fiyat"] = 20.0
                k["piyasa_max_fiyat"] = 20.0
        _json_yaz(self.hal, hal_veri)
        a2_hal = self._calistir_ajan2()
        domates_hal = {u["urun"]: u for u in a2_hal["urun_bazli_analizler"]}["Domates"]
        self.assertEqual(domates_hal["fire_lojistik_dahil_maliyet"], 30.0)
        self.assertEqual(domates_hal["bugun_marj_yuzde"], 70.0)
        self.assertEqual(domates_hal["hedef_marj_yuzde"], 45.0)
        self.assertEqual(domates_hal["tedarik_karari"], "Öncelikli Alım")
        self.assertNotEqual(domates_hal["onerilen_raf_fiyati"], domates_ilk["onerilen_raf_fiyati"])

        # Market fiyati duserse bugunku marj ve karar negatife doner.
        _json_yaz(self.hal, {
            "mesaj_tipi": "piyasa_verisi",
            "kayitlar": [k for k in hal_veri["kayitlar"] if k["urun"] != "Domates"] + [
                _hal_kaydi("Domates", 50.0, self.bugun)
            ],
        })
        retail_veri = json.loads(self.retail.read_text(encoding="utf-8"))
        for k in retail_veri["kayitlar"]:
            if k["urun"] == "Domates":
                k["perakende_fiyat_tl_kg"] = 60.0
        _json_yaz(self.retail, retail_veri)
        a2_market = self._calistir_ajan2()
        domates_market = {u["urun"]: u for u in a2_market["urun_bazli_analizler"]}["Domates"]
        self.assertEqual(domates_market["market_medyani"], 60.0)
        self.assertEqual(domates_market["bugun_marj_yuzde"], -12.5)
        self.assertEqual(domates_market["tedarik_karari"], "Alım Önerilmez")
        self.assertEqual(domates_market["hedef_marj_yuzde"], 40.0)

    def test_rapor_ve_web_tablosu_ayni_marji_ve_uyarilari_gosterir(self):
        # onceki testte degisen dosyalari yeniden temiz veriyle kur
        self.root.joinpath("data").joinpath("ajan1-hal-cikti.json").unlink(missing_ok=True)
        self._tmp.cleanup()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.data = self.root / "data"
        self.cikti = self.data / "ajan2-analiz-cikti.json"
        self.red2 = self.data / "ajan2-red-cikti.json"
        self.final = self.data / "ajan3-final-cikti.json"
        self.red3 = self.data / "ajan3-red-cikti.json"
        self.rapor = self.root / "reports" / "final-yonetici-raporu.md"
        self.param = self.root / "runs" / "_aktif_parametreler.json"
        self.csv = self.data / "perakende-satislari-g2.csv"
        self.hal = self.data / "ajan1-hal-cikti.json"
        self.retail = self.data / "ajan1-perakende-cikti.json"
        self._veri_yaz()
        # Ajan 3 rapor entegrasyonu icin tum urunlerde fire ve 3 gunluk gecmis sagla.
        _json_yaz(self.data / "fire-zayiat-oranlari.json", {
            "kayitlar": [
                {"urun": "Domates", "fire_zayiat_orani_yuzde": 20},
                {"urun": "Elma", "fire_zayiat_orani_yuzde": 10},
                {"urun": "Biber (Kapya)", "fire_zayiat_orani_yuzde": 15},
                {"urun": "Brokoli", "fire_zayiat_orani_yuzde": 15},
            ]
        })
        for tarih, domates_hal in ((self.gun1, 40.0), (self.gun2, 44.0)):
            _json_yaz(self.data / "hal-gecmis" / f"{tarih}.json", {
                "mesaj_tipi": "piyasa_verisi",
                "kayitlar": [
                    _hal_kaydi("Domates", domates_hal, tarih),
                    _hal_kaydi("Elma", 50.0, tarih),
                ],
            })
            _json_yaz(self.data / "perakende-gecmis" / f"{tarih}.json", {
                "mesaj_tipi": "perakende_piyasa_verisi",
                "veri_tarihi": tarih,
                "kayitlar": [
                    _retail_kaydi("Domates", 100.0, tarih),
                    _retail_kaydi("Elma", 100.0, tarih),
                ],
            })

        a2 = self._calistir_ajan2()
        final = self._calistir_ajan3()
        self.assertEqual(final["durum"], "ONAYLANDI")
        rapor_metni = self.rapor.read_text(encoding="utf-8")
        for ifade in (
            "Maliyet (TL/kg)",
            "Market Medyanı (TL/kg)",
            "Bugünkü Marj",
            "Hedef Marj",
            "Veri Günü",
            "market fiyatı yok",
        ):
            self.assertIn(ifade, rapor_metni)

        with mock.patch.object(arayuz_web, "KOK_DIZIN", self.root):
            web = arayuz_web._marj_tablosu_verisi()
        web_urun = {s["urun"]: s for s in web["satirlar"]}
        a2_urun = {u["urun"]: u for u in a2["urun_bazli_analizler"]}
        for ad in ("Domates", "Elma", "Biber (Kapya)", "Brokoli"):
            self.assertEqual(web_urun[ad]["bugun_marj_yuzde"], a2_urun[ad]["bugun_marj_yuzde"])
            self.assertEqual(web_urun[ad]["hedef_marj_yuzde"], a2_urun[ad]["hedef_marj_yuzde"])
            self.assertEqual(web_urun[ad]["sinif"], a2_urun[ad]["tedarik_karari"])
            self.assertEqual(web_urun[ad]["perakende_fiyati"], a2_urun[ad]["market_medyani"])
        self.assertEqual(web_urun["Domates"]["sinif"], "Bekle")
        self.assertEqual(web_urun["Biber (Kapya)"]["sinif"], "Market fiyatı yok")
        self.assertIn("market fiyatı yok", web_urun["Biber (Kapya)"]["denetim"])

    def test_sabit_alt_marj_karari_degistirmez(self):
        _json_yaz(self.param, {"min_kar_marji_yuzde": 90.0, "urun_filtresi": "Domates"})
        a2 = self._calistir_ajan2()
        domates = {u["urun"]: u for u in a2["urun_bazli_analizler"]}["Domates"]
        self.assertFalse(domates["tedarik_karari"].startswith("Hedef Marj"))
        self.assertEqual(self._calistir_ajan3()["durum"], "ONAYLANDI")


if __name__ == "__main__":
    unittest.main()

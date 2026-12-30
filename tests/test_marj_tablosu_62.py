import http.client
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import arayuz_web


class TestMarjTablosu62(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "data").mkdir()
        self.addCleanup(self.tmp.cleanup)

    def _json_yaz(self, ad, veri):
        (self.root / "data" / ad).write_text(
            json.dumps(veri, ensure_ascii=False), encoding="utf-8"
        )

    def test_gercek_marj_hesaplanir_ve_azalan_siralanir(self):
        self._json_yaz("ajan2-analiz-cikti.json", {
            "urun_bazli_analizler": [
                {
                    "urun": "Elma",
                    "hal_ortalama_maliyet": 10,
                    "fire_lojistik_dahil_maliyet": 12,
                    "perakende_medyan": 20,
                },
                {
                    "urun": "Domates",
                    "hal_ortalama_maliyet": 15,
                    "fire_lojistik_dahil_maliyet": 18,
                    "perakende_medyan": 20,
                },
                {
                    "urun": "Biber",
                    "hal_ortalama_maliyet": 10,
                    "fire_lojistik_dahil_maliyet": 12,
                },
            ],
        })
        self._json_yaz("ajan3-final-cikti.json", {
            "onaylanan_urun_tablosu": [
                {"urun": "Elma", "denetim_durumu": "ONAYLANDI"},
                {"urun": "Domates", "denetim_durumu": "ONAYLANDI"},
                {"urun": "Biber", "denetim_durumu": "ONAYLANDI"},
            ],
        })
        with mock.patch.object(arayuz_web, "KOK_DIZIN", self.root):
            sonuc = arayuz_web._marj_tablosu_verisi()

        self.assertTrue(sonuc["ok"])
        self.assertEqual(
            [s["urun"] for s in sonuc["satirlar"]],
            ["Elma", "Domates", "Biber"],
        )
        elma, domates, biber = sonuc["satirlar"]
        self.assertEqual(elma["net_kar_tl_kg"], 8.0)
        self.assertEqual(elma["gercek_marj_yuzde"], 40.0)
        self.assertEqual(elma["bugun_marj_yuzde"], 40.0)
        self.assertEqual(elma["sinif"], "Hedef Marj Bekleniyor")
        self.assertEqual(domates["gercek_marj_yuzde"], 10.0)
        self.assertIsNone(biber["perakende_fiyati"])
        self.assertIsNone(biber["gercek_marj_yuzde"])
        self.assertIn("market fiyatı yok", biber["denetim"])
        self.assertEqual(biber["sinif"], "Market fiyatı yok")

    def test_onerilen_raf_fiyati_gercek_perakende_gibi_kullanilmaz(self):
        self._json_yaz("ajan2-analiz-cikti.json", {
            "urun_bazli_analizler": [{
                "urun": "Domates",
                "hal_ortalama_maliyet": 10,
                "fire_lojistik_dahil_maliyet": 12,
                "onerilen_raf_fiyati": 25,
                "tahmini_brut_kar_marji_yuzde": 30.4,
            }],
        })
        self._json_yaz("ajan3-final-cikti.json", {"onaylanan_urun_tablosu": []})
        with mock.patch.object(arayuz_web, "KOK_DIZIN", self.root):
            satir = arayuz_web._marj_tablosu_verisi()["satirlar"][0]
        self.assertEqual(satir["onerilen_raf_fiyati"], 25.0)
        self.assertIsNone(satir["perakende_fiyati"])
        self.assertIsNone(satir["net_kar_tl_kg"])
        self.assertIsNone(satir["gercek_marj_yuzde"])

    def test_marj_api_endpointi_json_doner(self):
        self._json_yaz("ajan2-analiz-cikti.json", {
            "urun_bazli_analizler": [{"urun": "Elma", "hal_ortalama_maliyet": 10}]
        })
        self._json_yaz("ajan3-final-cikti.json", {"onaylanan_urun_tablosu": []})
        with mock.patch.object(arayuz_web, "KOK_DIZIN", self.root):
            server = ThreadingHTTPServer(("127.0.0.1", 0), arayuz_web.ArayuzHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=3)
                conn.request("GET", "/api/marj-tablosu")
                response = conn.getresponse()
                body = json.loads(response.read().decode("utf-8"))
                conn.close()
                self.assertEqual(response.status, 200)
                self.assertTrue(body["ok"])
                self.assertEqual(body["satirlar"][0]["urun"], "Elma")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()

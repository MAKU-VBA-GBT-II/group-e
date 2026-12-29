import unittest

from src.ajan1_hal import URUNLER, fiyat_donustur

class HalSepetTest(unittest.TestCase):
    def test_sepet_19_urun_pdfdeki_gercek_satirlardan_olusur(self):
        self.assertEqual(len(URUNLER), 19)
        self.assertNotIn("Patlıcan (Kemer)", URUNLER)

    def test_fiyat_virgul_format(self):
        self.assertEqual(fiyat_donustur("1.234,56"), 1234.56)

    def test_fiyat_integer_format(self):
        self.assertEqual(fiyat_donustur("45,00"), 45.0)

    def test_robots_404_rfc9309_unavailable(self):
        from src.ajan1_hal import _robots_izin

        class Response:
            status = 404

        class Request:
            def get(self, url, timeout):
                return Response()

        class Context:
            request = Request()

        izin, durum = _robots_izin(Context(), "https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat")
        self.assertTrue(izin)
        self.assertEqual(durum, "ROBOTS_YOK_404_RFC9309_UNAVAILABLE")

    def test_biber_cesitleri_ayri(self):
        self.assertIn("Biber (Sivri)", URUNLER)
        self.assertIn("Biber (Kapya)", URUNLER)
        self.assertIn("Biber (Dolma)", URUNLER)
        self.assertNotEqual(URUNLER["Biber (Sivri)"], URUNLER["Biber (Kapya)"])

if __name__ == "__main__":
    unittest.main()

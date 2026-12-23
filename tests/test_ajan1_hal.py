import unittest

from src.ajan1_hal import URUNLER, fiyat_donustur

class HalSepetTest(unittest.TestCase):
    def test_sepet_20_urun(self):
        self.assertEqual(len(URUNLER), 20)

    def test_fiyat_virgul_format(self):
        self.assertEqual(fiyat_donustur("1.234,56"), 1234.56)

    def test_fiyat_integer_format(self):
        self.assertEqual(fiyat_donustur("45,00"), 45.0)

    def test_biber_cesitleri_ayri(self):
        self.assertIn("Biber (Sivri)", URUNLER)
        self.assertIn("Biber (Kapya)", URUNLER)
        self.assertIn("Biber (Dolma)", URUNLER)
        self.assertNotEqual(URUNLER["Biber (Sivri)"], URUNLER["Biber (Kapya)"])

if __name__ == "__main__":
    unittest.main()

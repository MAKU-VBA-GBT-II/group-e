import tempfile
import unittest
from pathlib import Path

from src.ajan1_perakende import (
    urun_eslestir, tl_kg_hesapla, csv_oku, _satir_kayitlari, _carrefour_kayitlari, robots_kontrolu
)

class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self._body = body
    def text(self):
        return self._body

class FakeRequest:
    def __init__(self, response):
        self.response = response
    def get(self, url, timeout):
        return self.response

class FakeContext:
    def __init__(self, response):
        self.request = FakeRequest(response)

class PerakendeNormalizeTest(unittest.TestCase):
    def test_urun_eslestirme_cesitleri_ayirir(self):
        self.assertEqual(urun_eslestir("Sivri Biber"), "Biber (Sivri)")
        self.assertEqual(urun_eslestir("Dolma Biber"), "Biber (Dolma)")
        self.assertEqual(urun_eslestir("Hıyar"), "Salatalık")
        self.assertEqual(urun_eslestir("Golden Elma"), None)
        self.assertIsNone(urun_eslestir("Çeri Domates"))

    def test_robots_izin_verirse_kaynak_acilir(self):
        ctx = FakeContext(FakeResponse(200, "User-agent: *\nAllow: /\n")).request
        self.assertEqual(
            robots_kontrolu(ctx, "https://www.a101.com.tr/kapida/meyve-sebze"),
            "ROBOTS_UYGUN"
        )

    def test_robots_404_ise_fail_closed(self):
        ctx = FakeContext(FakeResponse(404, "")).request
        self.assertEqual(
            robots_kontrolu(ctx, "https://www.a101.com.tr/kapida/meyve-sebze"),
            "ROBOTS_DOGRULANAMADI_HTTP_404"
        )

    def test_robots_engelini_atlamaz(self):
        ctx = FakeContext(FakeResponse(200, "User-agent: *\nDisallow: /kapida/\n")).request
        self.assertEqual(
            robots_kontrolu(ctx, "https://www.a101.com.tr/kapida/meyve-sebze"),
            "ROBOTS_ENGELLI"
        )

    def test_robots_belirsizse_fail_closed(self):
        ctx = FakeContext(FakeResponse(503, "")).request
        self.assertEqual(
            robots_kontrolu(ctx, "https://www.a101.com.tr/kapida/meyve-sebze"),
            "ROBOTS_DOGRULANAMADI_HTTP_503"
        )

    def test_grami_kgye_cevirir(self):
        self.assertEqual(tl_kg_hesapla(25, 500, "g"), 50.0)

    def test_kg_birimi(self):
        self.assertEqual(tl_kg_hesapla(80, 2, "kg"), 40.0)

    def test_adet_birimini_agirlik_olmadan_reddeder(self):
        with self.assertRaises(ValueError):
            tl_kg_hesapla(30, 1, "adet")

    def test_paket_birimini_agirlik_olmadan_reddeder(self):
        with self.assertRaises(ValueError):
            tl_kg_hesapla(45, 1, "paket")

    def test_sifir_fiyat_reddedilir(self):
        with self.assertRaises(ValueError):
            tl_kg_hesapla(0, 500, "g")

    def test_a101_kg_urun_satiri(self):
        kayitlar = _satir_kayitlari(
            "Domates Kg₺99,50", "A101", "https://www.a101.com.tr/kapida/meyve-sebze", "2026-12-23"
        )
        self.assertEqual(len(kayitlar), 1)
        self.assertEqual(kayitlar[0]["urun"], "Domates")
        self.assertEqual(kayitlar[0]["perakende_fiyat_tl_kg"], 99.5)

    def test_a101_gramajli_paket_satiri(self):
        kayitlar = _satir_kayitlari(
            "Sivri Biber Paket 300 G₺54,90", "A101", "https://www.a101.com.tr/kapida/meyve-sebze", "2026-12-23"
        )
        self.assertEqual(len(kayitlar), 1)
        self.assertEqual(kayitlar[0]["urun"], "Biber (Sivri)")
        self.assertAlmostEqual(kayitlar[0]["perakende_fiyat_tl_kg"], 183.0)

    def test_carrefour_sayfa2_taze_urunleri(self):
        metin = (
            "Beyaz Lahana Kg\n35.90 TL\n"
            "Karnabahar Kg\n119.90 TL\n"
            "Kabak Sakız kg\n139.95 TL\n"
            "Patlıcan Kemer Pazar kg\n199.95 TL\n"
            "Brokoli Kg\n159.95 TL\n"
            "Bal Kabağı Kg\n34.90 TL"
        )
        kayitlar = _carrefour_kayitlari(
            metin, "CarrefourSA", "https://www.carrefoursa.com/hizli-gelsin/meyve-sebze/c/31014?sayfa=2", "2026-12-23"
        )
        self.assertEqual(len(kayitlar), 6)
        self.assertEqual(kayitlar[0]["urun"], "Lahana (Beyaz)")
        self.assertEqual(kayitlar[0]["perakende_fiyat_tl_kg"], 35.9)
        self.assertEqual(kayitlar[-1]["urun"], "Kabak (Bal)")

    def test_csv_fallback_gramaj_normalizasyonu(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "fiyat.csv"
            yol.write_text(
                "kaynak_urun,fiyat_tl,miktar,birim,veri_tarihi,kaynak_url,kaynak_durum\n"
                "Domates,25,500,g,2026-12-23,https://ornek.test,ornek\n",
                encoding="utf-8"
            )
            kayitlar = csv_oku(yol)
            self.assertEqual(len(kayitlar), 1)
            self.assertEqual(kayitlar[0]["perakende_fiyat_tl_kg"], 50.0)

    def test_csv_bilinmeyen_urun_atlanir(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "fiyat.csv"
            yol.write_text(
                "kaynak_urun,fiyat_tl,miktar,birim\nCeri Domates,20,1,kg\n",
                encoding="utf-8"
            )
            self.assertEqual(csv_oku(yol), [])

if __name__ == "__main__":
    unittest.main()

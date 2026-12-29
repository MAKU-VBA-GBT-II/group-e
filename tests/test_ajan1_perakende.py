import tempfile
import unittest
from pathlib import Path

from src.ajan1_perakende import (
    urun_eslestir, tl_kg_hesapla, _fiyat_sayi, _satir_kayitlari,
    _carrefour_kayitlari, _sok_kayitlari, robots_kontrolu, cikti_uret
)

class FakeResponse:
    def __init__(self, status, body=""):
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

class PerakendeTest(unittest.TestCase):
    def test_urun_eslestirme_cesitleri_ayirir(self):
        self.assertEqual(urun_eslestir("Sivri Biber Paket 300 G"), "Biber (Sivri)")
        self.assertEqual(urun_eslestir("Dolma Biber kg"), "Biber (Dolma)")
        self.assertIsNone(urun_eslestir("Çeri Domates"))
        self.assertIsNone(urun_eslestir("Kokteyl Domates kg"))
        self.assertIsNone(urun_eslestir("İthal Muz Kg"))
        self.assertEqual(urun_eslestir("Yerli Muz Kg"), "Muz (Yerli)")
        self.assertIsNone(urun_eslestir("Arpacık Soğan File 500 G"))
        self.assertEqual(urun_eslestir("Kuru Soğan Kg"), "Soğan (Kuru)")

    def test_robots_404_rfc9309_unavailable(self):
        ctx = FakeContext(FakeResponse(404)).request
        self.assertEqual(
            robots_kontrolu(ctx, "https://www.a101.com.tr/kapida/meyve-sebze"),
            "ROBOTS_YOK_404_RFC9309_UNAVAILABLE"
        )

    def test_robots_503_fail_closed(self):
        ctx = FakeContext(FakeResponse(503)).request
        self.assertEqual(
            robots_kontrolu(ctx, "https://www.a101.com.tr/kapida/meyve-sebze"),
            "ROBOTS_DOGRULANAMADI_HTTP_503"
        )

    def test_robots_disallow(self):
        ctx = FakeContext(FakeResponse(200, "User-agent: *\nDisallow: /kapida/\n")).request
        self.assertEqual(
            robots_kontrolu(ctx, "https://www.a101.com.tr/kapida/meyve-sebze"),
            "ROBOTS_ENGELLI"
        )

    def test_gram_kg(self):
        self.assertEqual(tl_kg_hesapla(25, 500, "g"), 50.0)
        self.assertEqual(tl_kg_hesapla(80, 2, "kg"), 40.0)
        with self.assertRaises(ValueError):
            tl_kg_hesapla(30, 1, "adet")

    def test_fiyat_formatlari(self):
        self.assertEqual(_fiyat_sayi("1.234,56"), 1234.56)
        self.assertEqual(_fiyat_sayi("1,234.56"), 1234.56)
        self.assertEqual(_fiyat_sayi("39,50"), 39.5)
        self.assertEqual(_fiyat_sayi("79.95"), 79.95)

    def test_a101_gercek_kart_ornekleri(self):
        metin = (
            "Çarliston Biber Paket 300 G₺39,50 "
            "Sivri Biber Paket 300 G₺54,90 "
            "Domates Kg₺99,50 "
            "Salkım Domates Paket 500 G₺95,90 "
            "İthal Muz Kg₺109,50 "
            "Yerli Muz Kg₺89,50 "
            "Arpacık Soğan File 500 G₺99,50"
        )
        kayitlar = _satir_kayitlari(
            metin, "A101", "https://www.a101.com.tr/kapida/meyve-sebze", "2026-12-29"
        )
        urunler = {k["urun"] for k in kayitlar}
        self.assertIn("Biber (Çarliston)", urunler)
        self.assertIn("Biber (Sivri)", urunler)
        self.assertIn("Domates", urunler)
        self.assertIn("Muz (Yerli)", urunler)
        self.assertNotIn("Arpacık Soğan", urunler)
        self.assertAlmostEqual(
            next(k["perakende_fiyat_tl_kg"] for k in kayitlar if k["urun"] == "Biber (Sivri)"),
            183.0
        )

    def test_carrefour_kategori_ornekleri(self):
        metin = (
            "Havuç kg\n79.95 TL\n"
            "Domates Salkım kg\n139.95 TL\n"
            "Kapya Biber kg\n169.95 TL\n"
            "Sivri Biber kg\n119.95 TL\n"
            "Dolma Biber kg\n169.95 TL\n"
            "Domates Kokteyl kg\n199.95 TL"
        )
        kayitlar = _carrefour_kayitlari(
            metin, "CarrefourSA",
            "https://www.carrefoursa.com/hizli-gelsin/meyve-sebze/c/31014", "2026-12-29"
        )
        self.assertEqual({k["urun"] for k in kayitlar}, {
            "Havuç", "Biber (Kapya)", "Biber (Sivri)", "Biber (Dolma)"
        })

    def test_carrefour_tek_satirli_kart_ve_indirimli_fiyat(self):
        metin = (
            "Havuç kg CarrefourSA Kart ile 94.50 TL 39.95 TL\n"
            "Kapya Biber kg 169.95 TL"
        )
        kayitlar = _carrefour_kayitlari(
            metin, "CarrefourSA",
            "https://www.carrefoursa.com/hizli-gelsin/meyve-sebze/c/31014", "2026-12-29"
        )
        fiyatlar = {k["urun"]: k["perakende_fiyat_tl_kg"] for k in kayitlar}
        self.assertEqual(fiyatlar["Havuç"], 39.95)
        self.assertEqual(fiyatlar["Biber (Kapya)"], 169.95)

    def test_sok_kategori_satirlari_ve_indirimli_fiyat(self):
        metin = (
            "Patates Kg 39,50₺\n"
            "Yerli Muz Kg 109,00₺87,00₺\n"
            "Domates Kg 99,00₺\n"
            "Kabak Sakız Kg 119,50₺\n"
            "Maydanoz Demet 32,90₺"
        )
        kayitlar = _sok_kayitlari(
            metin, "Cepte ŞOK", "https://www.sokmarket.com.tr/meyve-ve-sebze-c-20", "2026-12-29"
        )
        fiyatlar = {k["urun"]: k["perakende_fiyat_tl_kg"] for k in kayitlar}
        self.assertEqual(fiyatlar["Patates"], 39.5)
        self.assertEqual(fiyatlar["Muz (Yerli)"], 87.0)
        self.assertEqual(fiyatlar["Domates"], 99.0)
        self.assertEqual(fiyatlar["Kabak (Sakız)"], 119.5)
        self.assertNotIn("Maydanoz", fiyatlar)

    def test_sok_cok_satirli_urun_karti(self):
        metin = (
            "Patates Kg\\n39,50 ₺\\n"
            "Domates Kg\\n99,00 ₺\\n"
            "Yerli Muz Kg\\n109,00 ₺\\n87,00 ₺"
        )
        kayitlar = _sok_kayitlari(
            metin, "Cepte ŞOK", "https://www.sokmarket.com.tr/meyve-ve-sebze-c-20", "2026-12-29"
        )
        fiyatlar = {k["urun"]: k["perakende_fiyat_tl_kg"] for k in kayitlar}
        self.assertEqual(fiyatlar["Patates"], 39.5)
        self.assertEqual(fiyatlar["Domates"], 99.0)
        self.assertEqual(fiyatlar["Muz (Yerli)"], 87.0)

    def test_yalnizca_kullanim_kosulu_incelenmis_kaynak_etkin(self):
        from src.ajan1_perakende import KAYNAKLAR
        self.assertEqual(
            KAYNAKLAR,
            {"Cepte ŞOK": "https://www.sokmarket.com.tr/meyve-ve-sebze-c-20"}
        )

    def test_canli_yok_ise_ornek_veri_canli_gosterilmez(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "latest.json"
            data = cikti_uret([], {"A101": {"durum": "ATLANDI"}}, path)
            self.assertEqual(data["veri_modu"], "canli_veri_yok")
            self.assertEqual(data["kayit_sayisi"], 0)
            self.assertTrue((Path(tmp) / "perakende-gecmis" / f"{data['veri_tarihi']}.json").exists())

if __name__ == "__main__":
    unittest.main()

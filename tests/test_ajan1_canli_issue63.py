import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import ajan1_canli


class Ajan1CanliTarihTestleri(unittest.TestCase):
    def test_tarih_adaylari_bugunden_geriye_dogru_uc_gun_yas_araligidir(self):
        bugun = date(2026, 12, 23)
        self.assertEqual(
            ajan1_canli._aday_tarihler(bugun),
            [
                bugun,
                bugun - timedelta(days=1),
                bugun - timedelta(days=2),
                bugun - timedelta(days=3),
            ],
        )

    def test_tarih_adaylari_en_guncel_tarihten_baslar(self):
        tarihler = ajan1_canli._aday_tarihler(date(2026, 12, 23))
        self.assertEqual(tarihler[0], date(2026, 12, 23))
        self.assertEqual(tarihler, sorted(tarihler, reverse=True))

    def test_robots_engeli_erisim_hatasi_uretir(self):
        class Yanit:
            status = 200

            def text(self):
                return "User-agent: *\nDisallow: /hal-gunluk-fiyat"

        class Istek:
            def get(self, url, timeout):
                return Yanit()

        with self.assertRaises(PermissionError):
            ajan1_canli._robots_izin_kontrol(
                Istek(),
                ajan1_canli.URL,
                {},
            )


    def test_robots_pdf_yolunu_da_engelleyebilir(self):
        class Yanit:
            status = 200

            def text(self):
                return "User-agent: *\nDisallow: /pdf/"

        class Istek:
            def get(self, url, timeout):
                return Yanit()

        with self.assertRaises(PermissionError):
            ajan1_canli._robots_izin_kontrol(
                Istek(),
                "https://gezipanel.antalya.bel.tr/pdf/hal.pdf",
                {},
            )


    def test_robots_404_ise_erisim_izinli_kabul_edilir(self):
        class Yanit:
            status = 404

        class Istek:
            def get(self, url, timeout):
                return Yanit()

        self.assertEqual(
            ajan1_canli._robots_izin_kontrol(Istek(), ajan1_canli.URL, {}),
            "ROBOTS_404_YOK_ERISIM_IZINLI",
        )

    def test_robots_dogrulanamazsa_fail_closed_durdurur(self):
        class Yanit:
            status = 503

        class Istek:
            def get(self, url, timeout):
                return Yanit()

        with self.assertRaises(RuntimeError):
            ajan1_canli._robots_izin_kontrol(
                Istek(),
                ajan1_canli.URL,
                {},
            )



if __name__ == "__main__":
    unittest.main()

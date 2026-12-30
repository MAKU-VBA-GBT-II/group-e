import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import ajan1_dogrulama
from ajan1_hal import URUNLER


class Ajan1DogrulamaSepetTesti(unittest.TestCase):
    def _veri_olustur(self, urunler):
        simdi = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return {
            "mesaj_tipi": "piyasa_verisi",
            "uretim_zamani": simdi,
            "ureten_ajan": "ajan-1",
            "arac_izi": {"veri_modu": "canli_web"},
            "sepet_hedefi": len(URUNLER),
            "kayitlar": [
                {
                    "urun": urun,
                    "kategori": "Gıda",
                    "piyasa_min_fiyat": 10.0,
                    "piyasa_max_fiyat": 20.0,
                    "birim": "TL/kg",
                    "veri_tarihi": date.today().isoformat(),
                    "kaynak": "https://example.org/hal.pdf",
                    "uretim_zamani": simdi,
                }
                for urun in urunler
            ],
        }

    def _dogrula_veri(self, veri):
        with tempfile.TemporaryDirectory() as gecici:
            yol = Path(gecici) / "ajan1-hal-cikti.json"
            yol.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
            with patch.object(ajan1_dogrulama, "DOSYA", yol):
                ajan1_dogrulama.dogrula()

    def test_19_urunluk_sepet_kabul_edilir(self):
        self._dogrula_veri(self._veri_olustur(sorted(URUNLER)))

    def test_eski_4_urunluk_sepet_reddedilir(self):
        veri = self._veri_olustur(sorted(URUNLER)[:4])
        with self.assertRaisesRegex(ValueError, "Kayit sayisi hatali"):
            self._dogrula_veri(veri)

    def test_tekrarlanan_urun_reddedilir(self):
        urunler = sorted(URUNLER)
        veri = self._veri_olustur(urunler)
        veri["kayitlar"][-1]["urun"] = veri["kayitlar"][0]["urun"]
        with self.assertRaisesRegex(ValueError, "Tekrarlanan urun"):
            self._dogrula_veri(veri)


if __name__ == "__main__":
    unittest.main()

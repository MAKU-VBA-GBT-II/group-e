import json
import os
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
if str(KOK / "src") not in sys.path:
    sys.path.insert(0, str(KOK / "src"))

from cekirdek_acp import (
    TEMIZLENECEK_API_ANAHTARLARI,
    CokAjanliOrkestrator,
    GercekZedACPIstemcisi,
    izole_ortam_olustur,
)


class TestCekirdek64(unittest.TestCase):
    def test_izole_ortam_api_anahtarlarini_temizler(self):
        sahte_env = {anahtar: "test-deger" for anahtar in TEMIZLENECEK_API_ANAHTARLARI}
        sahte_env["PATH"] = os.environ.get("PATH", "")
        with mock.patch.dict(os.environ, sahte_env, clear=False):
            temiz = izole_ortam_olustur(KOK)
        for anahtar in TEMIZLENECEK_API_ANAHTARLARI:
            self.assertNotIn(anahtar, temiz)
        self.assertEqual(temiz.get("PYTHONUTF8"), "1")

    def test_dinamik_kimlik_hatasi_mesaji(self):
        ayar = {
            "ad": "Claude Code (Zed ACP)",
            "komut": "npx",
            "argumanlar": ["-y", "@agentclientprotocol/claude-agent-acp"],
        }
        istemci = GercekZedACPIstemcisi("claude", ayar, str(KOK))
        mesaj = istemci._baslatma_hatasi_mesaji(RuntimeError("AuthRequired"))
        self.assertIn("Claude Code (Zed ACP)", mesaj)
        self.assertIn("npx -y @agentclientprotocol/claude-agent-acp", mesaj)
        self.assertNotIn("'vibe'", mesaj)

    def test_bayat_kayit_kontrolu_dinamik_3_gun(self):
        bugun = date.today()
        taze_veri = {
            "kayitlar": [
                {"urun": "Domates", "veri_tarihi": bugun.isoformat()},
                {"urun": "Biber", "veri_tarihi": (bugun - timedelta(days=3)).isoformat()},
            ]
        }
        self.assertEqual(CokAjanliOrkestrator._bayat_kayit_kontrolu(taze_veri, maks_gun=3), [])

        bayat_veri = {
            "kayitlar": [
                {"urun": "Domates", "veri_tarihi": (bugun - timedelta(days=4)).isoformat()},
                {"urun": "Salatalik", "veri_tarihi": ""},
                {"urun": "Limon", "veri_tarihi": (bugun + timedelta(days=1)).isoformat()},
            ]
        }
        sorunlar = CokAjanliOrkestrator._bayat_kayit_kontrolu(bayat_veri, maks_gun=3)
        self.assertEqual(len(sorunlar), 3)

    def test_ayri_oturumlar_ve_skill_yollari(self):
        for ajan in ("ajan-1", "ajan-2", "ajan-3"):
            yollar = CokAjanliOrkestrator.AJAN_SKILL_KURALLARI[ajan]
            self.assertEqual(len(yollar), 3)
            for yol in yollar:
                self.assertTrue((KOK / yol).exists(), f"Eksik skill: {yol}")

        ayar = {"ad": "Test", "komut": "test-acp", "argumanlar": []}
        istemci = GercekZedACPIstemcisi("test", ayar, str(KOK))
        sayac = {"n": 0}

        def sahte_istek(method, params):
            self.assertEqual(method, "session/new")
            sayac["n"] += 1
            return sayac["n"]

        def sahte_yanit(aktif_ajan, hedef_id):
            return {"sessionId": f"oturum-{aktif_ajan}"}, ""

        with mock.patch.object(istemci, "_istek_gonder", side_effect=sahte_istek), \
             mock.patch.object(istemci, "_yanit_bekle", side_effect=sahte_yanit):
            s1 = istemci.oturum_al_veya_olustur("ajan-1")
            s2 = istemci.oturum_al_veya_olustur("ajan-2")
            s3 = istemci.oturum_al_veya_olustur("ajan-3")
            s1_tekrar = istemci.oturum_al_veya_olustur("ajan-1")

        self.assertEqual(len({s1, s2, s3}), 3)
        self.assertEqual(s1, s1_tekrar)

    def test_config_dosyalari_tutarli_ve_bomsuz(self):
        cfg_ham = (KOK / "config.json").read_bytes()
        ex_ham = (KOK / "config.example.json").read_bytes()
        self.assertFalse(cfg_ham.startswith(b"\xef\xbb\xbf"))
        self.assertFalse(ex_ham.startswith(b"\xef\xbb\xbf"))
        cfg = json.loads(cfg_ham.decode("utf-8"))
        ex = json.loads(ex_ham.decode("utf-8"))
        self.assertEqual(cfg, ex)
        self.assertEqual(cfg["varsayilan_acp_araci"], ex["varsayilan_acp_araci"])


if __name__ == "__main__":
    unittest.main()

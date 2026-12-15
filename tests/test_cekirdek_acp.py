import unittest

from src.cekirdek_acp import GercekZedACPIstemcisi


class IzinSecenegiTestleri(unittest.TestCase):
    def test_onayda_once_bir_kez_izin_secer(self):
        options = [
            {"optionId": "allow_always", "kind": "allow_always"},
            {"optionId": "allow_once", "kind": "allow_once"},
            {"optionId": "reject_once", "kind": "reject_once"},
        ]
        self.assertEqual(
            GercekZedACPIstemcisi._izin_seceneni_bul(options, True),
            "allow_once",
        )

    def test_reddetmede_once_bir_kez_reddeder(self):
        options = [
            {"optionId": "reject_always", "kind": "reject_always"},
            {"optionId": "reject_once", "kind": "reject_once"},
            {"optionId": "allow_once", "kind": "allow_once"},
        ]
        self.assertEqual(
            GercekZedACPIstemcisi._izin_seceneni_bul(options, False),
            "reject_once",
        )

    def test_eski_araclarda_option_id_metninden_secer(self):
        options = [{"optionId": "tool_allow_once"}]
        self.assertEqual(
            GercekZedACPIstemcisi._izin_seceneni_bul(options, True),
            "tool_allow_once",
        )

    def test_uygun_secenek_yoksa_none_doner(self):
        self.assertIsNone(
            GercekZedACPIstemcisi._izin_seceneni_bul(
                [{"optionId": "ask_user"}], True
            )
        )


if __name__ == "__main__":
    unittest.main()

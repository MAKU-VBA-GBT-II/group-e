import http.client
import json
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

KOK = Path(__file__).resolve().parents[1]
SRC = KOK / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import ajan2_analiz
import ajan3_denetim
import arayuz_web
import cekirdek_acp

GECERLI_G2_CSV = (
    "satis_id,tarih,urun,kategori,adet,birim_fiyat,toplam_tutar,magaza\n"
    "1,2026-12-10,Çay,Gıda,2,100.0,200.0,Antalya\n"
    "2,2026-12-11,Makarna,Gıda,3,50.0,150.0,Ankara\n"
)
GECERLI_G2_CSV_NOKTALI = (
    "satis_id;tarih;urun;kategori;adet;birim_fiyat;toplam_tutar;magaza\n"
    "1;2026-12-10;Çay;Gıda;2;120.0;240.0;Antalya\n"
    "2;2026-12-11;Bal;Gıda;1;80.0;80.0;İzmir\n"
)


class TestArayuzYardimcilari65(unittest.TestCase):
    def test_html_xss_ve_yeni_bilesenler(self):
        html = arayuz_web.HTML_SAYFA
        self.assertNotIn("innerHTML", html)
        self.assertIn("replaceChildren", html)
        self.assertIn("textContent", html)
        for kimlik in (
            "baslatBtn",
            "durdurBtn",
            "urunFiltreInput",
            "fireOranInput",
            "minMarjInput",
            "csvFileInput",
            "izTablo",
        ):
            self.assertIn(f'id="{kimlik}"', html)

    def test_parametre_dogrulama(self):
        p, hata = arayuz_web.parametreleri_dogrula({})
        self.assertIsNone(hata)
        self.assertEqual(p["fire_lojistik_yuzde"], 15.0)
        self.assertEqual(p["fire_lojistik_orani"], 0.15)
        self.assertEqual(p["min_kar_marji_yuzde"], 15.0)

        p2, hata2 = arayuz_web.parametreleri_dogrula(
            {
                "urun_filtresi": "  Domates  ",
                "fire_lojistik_yuzde": "12,5",
                "min_kar_marji_yuzde": "20",
            }
        )
        self.assertIsNone(hata2)
        self.assertEqual(p2["urun_filtresi"], "Domates")
        self.assertEqual(p2["fire_lojistik_yuzde"], 12.5)
        self.assertEqual(p2["fire_lojistik_orani"], 0.125)
        self.assertEqual(p2["min_kar_marji_yuzde"], 20.0)

        for bozuk in (
            {"fire_lojistik_yuzde": 99},
            {"min_kar_marji_yuzde": -1},
            {"fire_lojistik_yuzde": True},
            {"fire_lojistik_yuzde": "nan"},
            {"fire_lojistik_yuzde": "inf"},
        ):
            _, h = arayuz_web.parametreleri_dogrula(bozuk)
            self.assertIsNotNone(h)

        _, h_bos_liste = arayuz_web.parametreleri_dogrula(
            {"urun_filtresi": "Domates"},
            gecerli_secenekler={"urunler": [], "kategoriler": []},
        )
        self.assertIsNotNone(h_bos_liste)

    def test_csv_yukleme_dogrulama_ve_guvenlik(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            yukleme_dir = tmp_path / "runs" / "_yuklenen_csv"
            with mock.patch.object(arayuz_web, "KOK_DIZIN", tmp_path), mock.patch.object(
                arayuz_web, "YUKLENEN_CSV_DIZIN", yukleme_dir
            ):
                bilgi, hata = arayuz_web.csv_yuklemeyi_dogrula_ve_kaydet(
                    {"ad": "../../kotu.csv", "icerik": GECERLI_G2_CSV_NOKTALI}
                )
                self.assertIsNone(hata)
                self.assertEqual(bilgi["ad"], "kotu.csv")
                self.assertEqual(bilgi["satir_sayisi"], 2)
                self.assertEqual(bilgi["ayrac"], ";")
                self.assertTrue(bilgi["yol"].startswith("runs/_yuklenen_csv/"))
                self.assertTrue((tmp_path / bilgi["yol"]).exists())

                _, h_ext = arayuz_web.csv_yuklemeyi_dogrula_ve_kaydet(
                    {"ad": "veri.txt", "icerik": GECERLI_G2_CSV}
                )
                self.assertIsNotNone(h_ext)

                _, h_tek = arayuz_web.csv_yuklemeyi_dogrula_ve_kaydet(
                    {"ad": "tek.csv", "icerik": "satis_id,tarih,urun,kategori,adet,birim_fiyat,toplam_tutar,magaza\n"}
                )
                self.assertIsNotNone(h_tek)

                _, h_sema = arayuz_web.csv_yuklemeyi_dogrula_ve_kaydet(
                    {"ad": "eksik.csv", "icerik": "urun,fiyat\nDomates,40\n"}
                )
                self.assertIsNotNone(h_sema)

                _, h_magaza = arayuz_web.csv_yuklemeyi_dogrula_ve_kaydet(
                    {
                        "ad": "ankara.csv",
                        "icerik": (
                            "satis_id,tarih,urun,kategori,adet,birim_fiyat,toplam_tutar,magaza\n"
                            "1,2026-12-10,Çay,Gıda,2,100.0,200.0,Ankara\n"
                        ),
                    }
                )
                self.assertIsNotNone(h_magaza)

                _, h_buyuk = arayuz_web.csv_yuklemeyi_dogrula_ve_kaydet(
                    {"ad": "buyuk.csv", "icerik": "satis_id,tarih,urun,kategori,adet,birim_fiyat,toplam_tutar,magaza\n" + ("1,2026-12-10,Çay,Gıda,1,10,10,Antalya\n" * 60_000)}
                )
                self.assertIsNotNone(h_buyuk)

    def test_gorev_metni_parametrelerle_hazirlanir(self):
        metin = arayuz_web.gorev_metnini_hazirla(
            "Test gorev",
            {
                "urun_filtresi": "Domates",
                "fire_lojistik_yuzde": 12.5,
                "fire_lojistik_orani": 0.125,
                "min_kar_marji_yuzde": 20.0,
            },
            {
                "ad": "satis.csv",
                "yol": "runs/_yuklenen_csv/ornek.csv",
                "satir_sayisi": 3,
                "sutunlar": ["urun", "adet"],
            },
        )
        self.assertIn("Domates", metin)
        self.assertIn("%12.5", metin)
        self.assertIn("%20", metin)
        self.assertIn("runs/_yuklenen_csv/ornek.csv", metin)


def _sessiz_sunucu_yama(server):
    server.allow_reuse_address = True
    if hasattr(server, 'daemon_threads'):
        server.daemon_threads = True
    def _handle_error(request, client_address):
        return
    server.handle_error = _handle_error
    return server

class _SessizHTTPServer:
    @staticmethod
    def yama(server):
        server.allow_reuse_address = True
        if hasattr(server, 'daemon_threads'):
            server.daemon_threads = True
        orig_finish = server.finish_request
        def _finish(request, client_address):
            try:
                return orig_finish(request, client_address)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return
        server.finish_request = _finish
        return server

class TestArayuzHTTP65(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_param = Path(self._tmp.name) / "runs" / "_aktif_parametreler.json"
        self.param_patch = mock.patch.object(arayuz_web, "AKTIF_PARAM_YOLU", self.tmp_param)
        self.param_patch.start()
        self.yonetici = arayuz_web.DurumYoneticisi(izin_zaman_asimi_sn=5)
        self.yonetici_patch = mock.patch.object(arayuz_web, "YONETICI", self.yonetici)
        self.yonetici_patch.start()
        self.sunucu = _SessizHTTPServer.yama(_sessiz_sunucu_yama(ThreadingHTTPServer(("127.0.0.1", 0), arayuz_web.ArayuzHandler)))
        self.port = self.sunucu.server_address[1]
        self.thread = threading.Thread(target=self.sunucu.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.sunucu.shutdown()
        self.sunucu.server_close()
        self.thread.join(timeout=2)
        self.yonetici_patch.stop()
        self.param_patch.stop()
        self._tmp.cleanup()

    def _istek(self, method, path, body=None, csrf=True, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        raw = json.dumps(body).encode("utf-8") if body is not None else b""
        headers = {"Content-Type": "application/json"}
        if csrf:
            headers["X-CSRF-Token"] = arayuz_web.CSRF_TOKEN
        if host is not None:
            conn.putrequest(method, path, skip_host=True)
            conn.putheader("Host", host)
            for k, v in headers.items():
                conn.putheader(k, v)
            conn.putheader("Content-Length", str(len(raw)))
            conn.endheaders()
            if raw:
                conn.send(raw)
        else:
            conn.request(method, path, body=raw, headers=headers)
        res = conn.getresponse()
        veri = json.loads(res.read().decode("utf-8"))
        kod = res.status
        conn.close()
        return kod, veri

    def _izin_bekle(self):
        son = time.monotonic() + 2
        while time.monotonic() < son:
            with self.yonetici.lock:
                if self.yonetici.state.get("bekleyen_izin") is not None:
                    return
            time.sleep(0.02)
        self.fail("bekleyen_izin ayarlanamadi")

    def test_gorev_null_400_doner(self):
        arac = cekirdek_acp.ayarlari_yukle()["varsayilan_acp_araci"]
        kod, veri = self._istek("POST", "/api/start", {"gorev": None, "arac": arac})
        self.assertEqual(kod, 400)
        self.assertFalse(veri["ok"])

    def test_red_test_string_false_sayilir(self):
        arac = cekirdek_acp.ayarlari_yukle()["varsayilan_acp_araci"]
        with mock.patch.object(self.yonetici, "baslat", return_value=True) as sahte:
            kod, veri = self._istek(
                "POST",
                "/api/start",
                {"gorev": "Deneme", "arac": arac, "red_test": "true"},
            )
        self.assertEqual(kod, 200)
        self.assertTrue(veri["ok"])
        self.assertIs(sahte.call_args.args[2], False)

    def test_izin_onay_stringleri_fail_closed(self):
        for deger in ("false", "true", 1, None):
            sonuc = []
            t = threading.Thread(
                target=lambda: sonuc.append(
                    self.yonetici.izin_iste(
                        {
                            "id": "iz-1",
                            "ajan": "ajan-1",
                            "acp_araci": "vibe",
                            "islem": "terminal",
                            "hedef": "echo x",
                        }
                    )
                )
            )
            t.start()
            self._izin_bekle()
            kod, veri = self._istek("POST", "/api/permission", {"id": "iz-1", "onay": deger})
            t.join(timeout=2)
            self.assertEqual(kod, 200)
            self.assertTrue(veri["ok"])
            self.assertEqual(sonuc, [False])

    def test_izin_id_eslesmezse_409_ve_beklemeye_devam(self):
        sonuc = []
        t = threading.Thread(
            target=lambda: sonuc.append(
                self.yonetici.izin_iste(
                    {
                        "id": "iz-dogru",
                        "ajan": "ajan-1",
                        "acp_araci": "vibe",
                        "islem": "terminal",
                        "hedef": "echo ok",
                    }
                )
            )
        )
        t.start()
        self._izin_bekle()

        kod_yanlis, _ = self._istek("POST", "/api/permission", {"id": "iz-yanlis", "onay": True})
        self.assertEqual(kod_yanlis, 409)
        self.assertTrue(t.is_alive())

        kod_dogru, _ = self._istek("POST", "/api/permission", {"id": "iz-dogru", "onay": True})
        t.join(timeout=2)
        self.assertEqual(kod_dogru, 200)
        self.assertEqual(sonuc, [True])

    def test_stop_csrf_host_ve_bos_durum(self):
        kod_csrf, _ = self._istek("POST", "/api/stop", {}, csrf=False)
        self.assertEqual(kod_csrf, 403)
        kod_host, _ = self._istek("POST", "/api/stop", {}, host="evil.example")
        self.assertEqual(kod_host, 403)
        kod_ok, veri_ok = self._istek("POST", "/api/stop", {})
        self.assertEqual(kod_ok, 200)
        self.assertTrue(veri_ok["ok"])
        self.assertFalse(veri_ok["durduruldu"])

    def test_stop_istemciyi_kapatir_ve_aktif_param_temizlenir(self):
        _orijinal_ist = cekirdek_acp.GercekZedACPIstemcisi
        self.addCleanup(setattr, cekirdek_acp, "GercekZedACPIstemcisi", _orijinal_ist)
        olusturulan = []
        kosu_bitti = threading.Event()
        izin_sonucu = []
        param_kosu_sirasinda = []

        class SahteIstemci:
            def __init__(self, *args, **kwargs):
                self.kapandi = threading.Event()

            def kapat(self):
                self.kapandi.set()

        class SahteOrk:
            def __init__(self, secilen_arac, izin_callback, olay_callback):
                self.izin_callback = izin_callback

            def kosuyu_yurut(self, gorev, red_senaryosu_testi=False):
                param_kosu_sirasinda.append(arayuz_web.AKTIF_PARAM_YOLU.exists())
                ist = cekirdek_acp.GercekZedACPIstemcisi()
                olusturulan.append(ist)
                try:
                    izin_sonucu.append(
                        self.izin_callback(
                            {
                                "id": "iz-stop-1",
                                "ajan": "ajan-1",
                                "acp_araci": "vibe",
                                "islem": "terminal",
                                "hedef": "echo test",
                            }
                        )
                    )
                    return {
                        "oturum_id": "test",
                        "son_durum": "onay",
                        "toplam_geri_gonderme_turu": 0,
                        "son_cikti_ozeti": "ok",
                    }
                finally:
                    kosu_bitti.set()

        arac = cekirdek_acp.ayarlari_yukle()["varsayilan_acp_araci"]
        with mock.patch.object(
            cekirdek_acp, "GercekZedACPIstemcisi", SahteIstemci
        ), mock.patch.object(arayuz_web, "CokAjanliOrkestrator", SahteOrk):
            kod_basla, _ = self._istek(
                "POST",
                "/api/start",
                {"gorev": "Durdurma testi", "arac": arac, "urun_filtresi": "domates", "fire_lojistik_yuzde": 25},
            )
            self.assertEqual(kod_basla, 200)
            self._izin_bekle()
            kod_dur, veri_dur = self._istek("POST", "/api/stop", {})
            self.assertEqual(kod_dur, 200)
            self.assertTrue(veri_dur["durduruldu"])
            self.assertTrue(kosu_bitti.wait(timeout=2))

        self.assertEqual(param_kosu_sirasinda, [True])
        self.assertFalse(self.tmp_param.exists())
        self.assertEqual(len(olusturulan), 1)
        self.assertTrue(olusturulan[0].kapandi.is_set())
        self.assertEqual(izin_sonucu, [False])
        self.assertEqual(self.yonetici.state["durum"], "iptal_edildi")
        self.assertFalse(self.yonetici.state["calisiyor"])

    def test_api_filters_yalnizca_pilot_kapsami(self):
        kod_host, _ = self._istek("GET", "/api/filters", host="evil.example")
        self.assertEqual(kod_host, 403)
        kod, veri = self._istek("GET", "/api/filters")
        self.assertEqual(kod, 200)
        self.assertEqual(veri["kategoriler"], ["Gıda"])
        self.assertNotIn("Duş Jeli", veri["urunler"])
        self.assertNotIn("Kozmetik", veri["kategoriler"])
        self.assertIn("Domates", veri["urunler"])

    def test_kapsam_disi_filtreler_reddedilir(self):
        arac = cekirdek_acp.ayarlari_yukle()["varsayilan_acp_araci"]
        for kotu in ("araba", "Duş Jeli", "Kozmetik", "Makarna", "Domates, araba", "Elma, Duş Jeli"):
            kod, veri = self._istek("POST", "/api/start", {"gorev": "Deneme", "arac": arac, "urun_filtresi": kotu})
            self.assertEqual(kod, 400, f"{kotu} reddedilmeliydi")
            self.assertFalse(veri["ok"])
            self.assertIn("pilot", veri["hata"].lower())

    def test_gecerli_turkce_ve_kucuk_harf_filtre_kabul(self):
        arac = cekirdek_acp.ayarlari_yukle()["varsayilan_acp_araci"]
        with mock.patch.object(self.yonetici, "baslat", return_value=True):
            kod, veri = self._istek("POST", "/api/start", {"gorev": "Deneme", "arac": arac, "urun_filtresi": "domates, gida"})
        self.assertEqual(kod, 200)
        self.assertEqual(veri["parametreler"]["urun_filtresi"], "Domates, Gıda")

    def test_ozel_g2_csv_ile_baslatma_ve_bozuk_csv_reddi(self):
        arac = cekirdek_acp.ayarlari_yukle()["varsayilan_acp_araci"]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            yukleme_dir = tmp_path / "runs" / "_yuklenen_csv"
            data_dir = tmp_path / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            hal_ornek = {
                "mesaj_tipi": "piyasa_verisi",
                "kayitlar": [
                    {"urun": "Domates", "kategori": "Gıda", "veri_tarihi": bugun},
                    {"urun": "Biber", "kategori": "Gıda", "veri_tarihi": bugun},
                    {"urun": "Domates", "kategori": "Gıda", "veri_tarihi": bugun},
                    {"urun": "Salatalık", "kategori": "Gıda", "veri_tarihi": bugun},
                ],
            }
            (data_dir / "ajan1-hal-cikti.json").write_text(
                json.dumps(hal_ornek, ensure_ascii=False), encoding="utf-8"
            )
            with mock.patch.object(arayuz_web, "KOK_DIZIN", tmp_path), mock.patch.object(
                arayuz_web, "YUKLENEN_CSV_DIZIN", yukleme_dir
            ):
                with mock.patch.object(self.yonetici, "baslat", return_value=True) as sahte_baslat:
                    kod_red, veri_red = self._istek(
                        "POST",
                        "/api/start",
                        {
                            "gorev": "Deneme",
                            "arac": arac,
                            "urun_filtresi": "Duş Jeli",
                            "satis_csv": {"ad": "ozel.csv", "icerik": GECERLI_G2_CSV},
                        },
                    )
                    self.assertEqual(kod_red, 400)
                    self.assertIn("pilot", veri_red["hata"].lower())
                    sahte_baslat.assert_not_called()
                    kalan = list(yukleme_dir.glob("*.csv")) if yukleme_dir.exists() else []
                    self.assertEqual(kalan, [])

                    kod_sema, _ = self._istek(
                        "POST",
                        "/api/start",
                        {
                            "gorev": "Deneme",
                            "arac": arac,
                            "satis_csv": {"ad": "bozuk.csv", "icerik": "urun,kategori,adet\nElma,Gıda,2\n"},
                        },
                    )
                    self.assertEqual(kod_sema, 400)
                    sahte_baslat.assert_not_called()

                with mock.patch.object(self.yonetici, "baslat", return_value=True):
                    kod_ok, veri_ok = self._istek(
                        "POST",
                        "/api/start",
                        {
                            "gorev": "Deneme",
                            "arac": arac,
                            "urun_filtresi": "domates",
                            "satis_csv": {"ad": "ozel.csv", "icerik": GECERLI_G2_CSV},
                        },
                    )
                self.assertEqual(kod_ok, 200)
                self.assertEqual(veri_ok["parametreler"]["urun_filtresi"], "Domates")
                self.assertEqual(veri_ok["yuklenen_csv"]["satir_sayisi"], 2)


class TestAjan2Ve3ParametreEntegrasyonu65(unittest.TestCase):
    def test_parametreler_ajan2_ve_ajan3_raporuna_yansir(self):
        bugun = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        hal_ornek = {
            "mesaj_tipi": "piyasa_verisi",
            "kayitlar": [
                {"urun": "Domates", "kategori": "Gıda", "piyasa_min_fiyat": 30.0, "piyasa_max_fiyat": 55.0, "birim": "TL/kg", "veri_tarihi": bugun},
                {"urun": "Biber", "kategori": "Gıda", "piyasa_min_fiyat": 35.0, "piyasa_max_fiyat": 75.0, "birim": "TL/kg", "veri_tarihi": bugun},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            hal_yolu = tdir / "ajan1-hal-cikti.json"
            csv_yolu = tdir / "ozel.csv"
            analiz_yolu = tdir / "ajan2.json"
            red2_yolu = tdir / "ajan2_red.json"
            final_yolu = tdir / "ajan3.json"
            red3_yolu = tdir / "ajan3_red.json"
            rapor_dir = tdir / "reports"
            rapor_yolu = rapor_dir / "final-yonetici-raporu.md"
            param_yolu = tdir / "runs" / "_aktif_parametreler.json"
            param_yolu.parent.mkdir(parents=True, exist_ok=True)
            hal_yolu.write_text(json.dumps(hal_ornek, ensure_ascii=False), encoding="utf-8")
            csv_yolu.write_text(GECERLI_G2_CSV, encoding="utf-8")
            (tdir / "fire-zayiat-oranlari.json").write_text(
                json.dumps(
                    {
                        "kayitlar": [
                            {"urun": "Domates", "fire_zayiat_orani_yuzde": 10},
                            {"urun": "Biber", "fire_zayiat_orani_yuzde": 15},
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            with mock.patch.object(ajan2_analiz, "ROOT_DIR", tdir), mock.patch.object(
                ajan2_analiz, "HAL_VERI_YOLU", hal_yolu
            ), mock.patch.object(ajan2_analiz, "ANALIZ_CIKTI_YOLU", analiz_yolu), mock.patch.object(
                ajan2_analiz, "RED_CIKTI_YOLU", red2_yolu
            ), mock.patch.object(ajan2_analiz, "AKTIF_PARAM_YOLU", param_yolu), mock.patch.object(
                ajan3_denetim, "ROOT_DIR", tdir
            ), mock.patch.object(ajan3_denetim, "ANALIZ_GIRIS_YOLU", analiz_yolu), mock.patch.object(
                ajan3_denetim, "AJAN2_RED_YOLU", red2_yolu
            ), mock.patch.object(ajan3_denetim, "FINAL_JSON_YOLU", final_yolu), mock.patch.object(
                ajan3_denetim, "REPORTS_DIR", rapor_dir
            ), mock.patch.object(ajan3_denetim, "FINAL_MD_YOLU", rapor_yolu), mock.patch.object(
                ajan3_denetim, "AJAN3_RED_YOLU", red3_yolu
            ), mock.patch.object(ajan3_denetim, "AKTIF_PARAM_YOLU", param_yolu):
                # Senaryo 1: Elma, %25 fire, %35 min marj -> %36.0 >= %35 -> ONAYLANDI
                param_yolu.write_text(
                    json.dumps(
                        {
                            "urun_filtresi": "Domates",
                            "fire_lojistik_orani": 0.25,
                            "min_kar_marji_yuzde": 35.0,
                            "satis_csv_yolu": "ozel.csv",
                        }
                    ),
                    encoding="utf-8",
                )
                ajan2_analiz.calistir()
                a2 = json.loads(analiz_yolu.read_text(encoding="utf-8"))
                self.assertEqual(len(a2["urun_bazli_analizler"]), 1)
                domates = a2["urun_bazli_analizler"][0]
                self.assertEqual(domates["urun"], "Domates")
                # Domates icin urun bazli fire %10 (temp fire-zayiat-oranlari.json)
                self.assertEqual(domates["fire_orani"], 0.1)
                self.assertEqual(domates["fire_orani_kaynagi"], "data/fire-zayiat-oranlari.json")
                self.assertEqual(domates["fire_lojistik_dahil_maliyet"], 47.22)
                self.assertIsNone(domates["market_medyani"])
                self.assertIsNone(domates["bugun_marj_yuzde"])
                self.assertIsNone(domates["hedef_marj_yuzde"])
                self.assertIsNone(domates["onerilen_raf_fiyati"])
                self.assertEqual(domates["tedarik_karari"], "Market fiyatı yok")
                self.assertFalse(domates["hedef_marj_saglandi"])
                self.assertEqual(a2["sirket_gida_portfoy_ozeti"]["antalya_magaza_gida_ort_fiyat"], 100.0)

                ajan3_denetim.calistir()
                final = json.loads(final_yolu.read_text(encoding="utf-8"))
                self.assertEqual(final["durum"], "ONAYLANDI")
                self.assertEqual(len(final["onaylanan_urun_tablosu"]), 1)
                rapor_md = rapor_yolu.read_text(encoding="utf-8")
                self.assertIn("Market Medyanı (TL/kg)", rapor_md)
                self.assertIn("market fiyatı yok", rapor_md)
                self.assertIn("Filtre: Domates", rapor_md)
                self.assertIn("ozel.csv", rapor_md)
                self.assertNotIn("| Biber |", rapor_md)

                # Senaryo 2: ajan3 hatali raf fiyatini/formulu reddetmeli
                csv_gercek = ajan3_denetim.bagimsiz_csv_kontrolu(csv_yolu=csv_yolu)
                bozuk_formul = json.loads(json.dumps(a2))
                bozuk_formul["urun_bazli_analizler"][0]["fire_lojistik_dahil_maliyet"] = 53.12
                ok_fire, kod_fire, *_ = ajan3_denetim.ajan2_ciktisini_denetle(
                    bozuk_formul, csv_gercek, fire_lojistik_orani=0.15
                )
                self.assertFalse(ok_fire)
                self.assertEqual(kod_fire, "AUD_FORMULA_MISMATCH")

                ok_filtre, kod_filtre, *_ = ajan3_denetim.ajan2_ciktisini_denetle(
                    a2, csv_gercek, fire_lojistik_orani=0.25, urun_filtresi="Biber"
                )
                self.assertFalse(ok_filtre)
                self.assertEqual(kod_filtre, "AUD_FILTER_MISMATCH")

                # Senaryo 3: min marj %40 -> piyasa verisi olmadigi icin hedef saglanmaz
                param_yolu.write_text(
                    json.dumps(
                        {
                            "urun_filtresi": "Domates",
                            "fire_lojistik_orani": 0.25,
                            "min_kar_marji_yuzde": 40.0,
                            "satis_csv_yolu": "ozel.csv",
                        }
                    ),
                    encoding="utf-8",
                )
                ajan2_analiz.calistir()
                a2_dusuk = json.loads(analiz_yolu.read_text(encoding="utf-8"))
                self.assertFalse(a2_dusuk["urun_bazli_analizler"][0]["hedef_marj_saglandi"])
                self.assertEqual(a2_dusuk["urun_bazli_analizler"][0]["tedarik_karari"], "Market fiyatı yok")
                ajan3_denetim.calistir()
                self.assertIn("Market fiyatı yok", rapor_yolu.read_text(encoding="utf-8"))

                # Senaryo 4: Kapsam disi filtre dogrudan yazilsa bile ajan2 reddetmeli
                param_yolu.write_text(
                    json.dumps({"urun_filtresi": "Duş Jeli", "fire_lojistik_orani": 0.15}),
                    encoding="utf-8",
                )
                import contextlib, io
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as cm:
                        ajan2_analiz.calistir()
                self.assertEqual(cm.exception.code, 1)
                red2 = json.loads(red2_yolu.read_text(encoding="utf-8"))
                self.assertEqual(red2["hata_kodu"], "VAL_FILTER_MISMATCH")


    def test_bayat_rapor_korumasi_red_ve_eski_final(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            (tdir / "data").mkdir(parents=True, exist_ok=True)
            (tdir / "reports").mkdir(parents=True, exist_ok=True)
            red2 = tdir / "data" / "ajan2-red-cikti.json"
            final_md = tdir / "reports" / "final-yonetici-raporu.md"
            final_md.write_text("eski rapor", encoding="utf-8")
            with mock.patch.object(arayuz_web, "KOK_DIZIN", tdir):
                onceki = arayuz_web.DurumYoneticisi._cikti_mtime_al()
                s1, m1 = arayuz_web.DurumYoneticisi._bayat_rapor_kontrol(
                    {"son_durum": "onay", "son_cikti_ozeti": "eski rapor"}, onceki
                )
                self.assertEqual(s1["son_durum"], "hata")
                self.assertIn("bayat", s1["son_cikti_ozeti"].lower())
                self.assertTrue(m1)
                time.sleep(0.02)
                red2.write_text(
                    json.dumps({"hata_kodu": "VAL_STALE_DATA", "red_gerekcesi": "4 gun eski"}),
                    encoding="utf-8",
                )
                s2, m2 = arayuz_web.DurumYoneticisi._bayat_rapor_kontrol(
                    {"son_durum": "onay", "son_cikti_ozeti": "eski rapor"}, onceki
                )
                self.assertEqual(s2["son_durum"], "red")
                self.assertIn("VAL_STALE_DATA", s2["son_cikti_ozeti"])
                self.assertTrue(m2)

if __name__ == "__main__":
    unittest.main()

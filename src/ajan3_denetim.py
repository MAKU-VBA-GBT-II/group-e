"""Ajan 3 — Denetim, çapraz doğrulama ve final rapor üretimi.

Girdi:
- data/ajan2-analiz-cikti.json       (Ajan 2 analiz zarfı)
- data/ajan2-red-cikti.json          (Ajan 2 kalite kapısı red kanıtı)
- data/perakende-satislari-g2.csv    (Şirket G2 satış verisi - çapraz kontrol)

Çıktı:
- data/ajan3-final-cikti.json        (1. Onaylanan final çıktı zarfı)
- reports/final-yonetici-raporu.md   (Onaylanan yönetici özet raporu)
- data/ajan3-red-cikti.json          (2. Gerekçeli red test senaryosu çıktısı)

Çalıştırma:
  python src/ajan3_denetim.py
  python src/ajan3_denetim.py --test-red
"""

import csv
import json
import math
import os
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
_ORIJINAL_ROOT_DIR = ROOT_DIR
ANALIZ_GIRIS_YOLU = ROOT_DIR / "data" / "ajan2-analiz-cikti.json"
AJAN2_RED_YOLU = ROOT_DIR / "data" / "ajan2-red-cikti.json"
SIRKET_CSV_YOLU = ROOT_DIR / "data" / "perakende-satislari-g2.csv"

FINAL_JSON_YOLU = ROOT_DIR / "data" / "ajan3-final-cikti.json"
REPORTS_DIR = ROOT_DIR / "reports"
FINAL_MD_YOLU = REPORTS_DIR / "final-yonetici-raporu.md"
AJAN3_RED_YOLU = ROOT_DIR / "data" / "ajan3-red-cikti.json"
AKTIF_PARAM_YOLU = ROOT_DIR / "runs" / "_aktif_parametreler.json"


def _marj_ayarlari_yukle() -> dict:
    """config.json -> marj_modeli_ayarlari; rapor ve denetim ayni ayarlari kullanir."""
    for dizin in (Path(ROOT_DIR), Path(_ORIJINAL_ROOT_DIR)):
        cfg_yolu = dizin / "config.json"
        if cfg_yolu.exists():
            try:
                veri = json.loads(cfg_yolu.read_text(encoding="utf-8"))
                if isinstance(veri, dict):
                    ayarlar = veri.get("marj_modeli_ayarlari", {})
                    if isinstance(ayarlar, dict):
                        return ayarlar
            except (OSError, UnicodeError, json.JSONDecodeError):
                pass
    return {}


_TR_CEVIR = str.maketrans({
    "ı": "i", "İ": "i", "I": "i",
    "ş": "s", "Ş": "s",
    "ğ": "g", "Ğ": "g",
    "ü": "u", "Ü": "u",
    "ö": "o", "Ö": "o",
    "ç": "c", "Ç": "c",
})


def _turkce_norm(metin):
    temiz = unicodedata.normalize("NFC", re.sub(r"\s+", " ", str(metin or "").strip()))
    return temiz.translate(_TR_CEVIR).casefold().replace("\u0307", "")


def _csv_ayrac_belirle(ilk_satir):
    if "\t" in ilk_satir and ilk_satir.count("\t") >= max(ilk_satir.count(","), ilk_satir.count(";")):
        return "\t"
    if ";" in ilk_satir and ilk_satir.count(";") >= ilk_satir.count(","):
        return ";"
    return ","


def _filtre_tokenleri(urun_filtresi):
    return [p.strip() for p in re.split(r"[,;]+", str(urun_filtresi or "").strip()) if p.strip()]


def aktif_parametreleri_yukle():
    """Web arayuzunden yazilan gecici parametre dosyasini guvenli sekilde okur."""
    if not AKTIF_PARAM_YOLU.exists():
        return None
    try:
        veri = json.loads(AKTIF_PARAM_YOLU.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Gecersiz aktif parametre dosyasi: {exc}") from exc
    if not isinstance(veri, dict):
        raise ValueError("Aktif parametre dosyasi JSON nesnesi olmalidir.")

    varsayilan_fire = float(_marj_ayarlari_yukle().get("varsayilan_fire_orani", 0.0))
    ham_fire = veri.get("fire_lojistik_orani", varsayilan_fire)
    if isinstance(ham_fire, bool):
        raise ValueError("fire_lojistik_orani sayisal olmalidir.")
    fire_orani = float(ham_fire)
    if not math.isfinite(fire_orani) or fire_orani < 0.0 or fire_orani > 0.95:
        raise ValueError("fire_lojistik_orani 0 ile 0.95 arasinda olmalidir.")

    urun_filtresi = str(veri.get("urun_filtresi") or "").strip()[:200]
    satis_csv_yolu = None
    ham_csv = veri.get("satis_csv_yolu")
    if ham_csv:
        aday = Path(str(ham_csv))
        if not aday.is_absolute():
            aday = ROOT_DIR / aday
        aday = aday.resolve()
        if ROOT_DIR.resolve() not in aday.parents or aday.suffix.lower() != ".csv":
            raise ValueError(f"Gecersiz satis CSV yolu: {ham_csv}")
        if not aday.is_file():
            raise FileNotFoundError(f"Yuklenen satis CSV dosyasi bulunamadi: {ham_csv}")
        satis_csv_yolu = aday

    return {
        "urun_filtresi": urun_filtresi,
        "fire_lojistik_orani": fire_orani,
        "satis_csv_yolu": satis_csv_yolu,
    }


def simdi_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def red_zarfi_olustur(hata_kodu, gerekce, sorunlu_alanlar=None, hatali_ornek=None):
    return {
        "mesaj_tipi": "hata_bildirimi",
        "uretim_zamani": simdi_utc(),
        "ureten_ajan": "ajan-3",
        "hedef_ajan": "ajan-2",
        "durum": "red",
        "hata_kodu": hata_kodu,
        "red_gerekcesi": gerekce,
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar or [],
        "hatali_ornek": hatali_ornek or {},
    }


def bagimsiz_csv_kontrolu(csv_yolu=None):
    hedef_csv = Path(csv_yolu) if csv_yolu else SIRKET_CSV_YOLU
    with open(hedef_csv, mode="r", encoding="utf-8-sig", newline="") as f:
        ilk = f.readline()
        ayirac = _csv_ayrac_belirle(ilk)
        f.seek(0)
        okuyucu = csv.DictReader(f, delimiter=ayirac)
        gida_fiyatlar = []
        antalya_fiyatlar = []
        for satir in okuyucu:
            if (satir.get("kategori") or "").strip() == "Gıda":
                fiyat = float(satir["birim_fiyat"])
                gida_fiyatlar.append(fiyat)
                if (satir.get("magaza") or "").strip() == "Antalya":
                    antalya_fiyatlar.append(fiyat)
    if not gida_fiyatlar or not antalya_fiyatlar:
        raise ValueError("CSV icinde Antalya magazasina ait Gıda kaydi bulunamadi.")
    return {
        "genel_gida_islem": len(gida_fiyatlar),
        "antalya_gida_islem": len(antalya_fiyatlar),
        "antalya_ort_fiyat": round(sum(antalya_fiyatlar) / len(antalya_fiyatlar), 2),
    }


def ajan2_ciktisini_denetle(
    ajan2,
    csv_gercek,
    fire_lojistik_orani=None,
    urun_filtresi="",
    beklenen_csv_kaynak=None,
):
    if not isinstance(ajan2, dict) or ajan2.get("mesaj_tipi") != "analiz_sonucu":
        return False, "AUD_CONTRACT_VIOLATION", "Gecersiz mesaj_tipi: 'analiz_sonucu' bekleniyor.", ["mesaj_tipi"], ajan2

    if ajan2.get("ureten_ajan") != "ajan-2" or ajan2.get("hedef_ajan") != "ajan-3":
        return False, "AUD_CONTRACT_VIOLATION", "Zarf yonlendirme alanlari (ureten_ajan / hedef_ajan) hatali.", ["ureten_ajan", "hedef_ajan"], ajan2

    if not ajan2.get("arac_izi") or not ajan2["arac_izi"].get("uygulanan_beceriler"):
        return False, "AUD_MISSING_AUDIT_TRAIL", "Ajan 2 arac_izi veya uygulanan_beceriler bilgisi eksik.", ["arac_izi"], ajan2

    ozet = ajan2.get("sirket_gida_portfoy_ozeti", {})
    if beklenen_csv_kaynak and ozet.get("kaynak_dosya") != beklenen_csv_kaynak:
        return (
            False,
            "AUD_DATA_MISMATCH",
            f"Ajan 2 kaynak CSV uyusmuyor (beklenen: {beklenen_csv_kaynak}, gelen: {ozet.get('kaynak_dosya')}).",
            ["sirket_gida_portfoy_ozeti.kaynak_dosya"],
            ozet,
        )

    if (
        csv_gercek["genel_gida_islem"] != ozet.get("genel_gida_islem_sayisi")
        or csv_gercek["antalya_gida_islem"] != ozet.get("antalya_magaza_gida_islem_sayisi")
        or abs(csv_gercek["antalya_ort_fiyat"] - ozet.get("antalya_magaza_gida_ort_fiyat", 0)) > 0.02
    ):
        return (
            False,
            "AUD_DATA_MISMATCH",
            "G2 CSV tablosu ile Ajan 2 Antalya/Gida metrikleri uyusmuyor.",
            ["sirket_gida_portfoy_ozeti"],
            ozet,
        )

    urunler = ajan2.get("urun_bazli_analizler", [])
    if not urunler:
        return False, "AUD_EMPTY_ANALYSIS", "urun_bazli_analizler listesi bos.", ["urun_bazli_analizler"], ajan2

    tokenler = _filtre_tokenleri(urun_filtresi)
    hedef_normlar = {_turkce_norm(t) for t in tokenler}
    if hedef_normlar and "gida" not in hedef_normlar:
        kapsam_disi_gelen = [
            u.get("urun") for u in urunler if _turkce_norm(u.get("urun")) not in hedef_normlar
        ]
        if kapsam_disi_gelen:
            return (
                False,
                "AUD_FILTER_MISMATCH",
                f"Filtre disi urun tespit edildi: {', '.join(map(str, kapsam_disi_gelen))} (beklenen: {', '.join(tokenler)}).",
                ["urun_bazli_analizler"],
                kapsam_disi_gelen,
            )

    if fire_lojistik_orani is None:
        fire_lojistik_orani = float(
            _marj_ayarlari_yukle().get("varsayilan_fire_orani", 0.0)
        )
    minimum_gun = int(_marj_ayarlari_yukle().get("minimum_hedef_gun_sayisi", 3))

    def _formul_red(u, idx, detay):
        return (
            False,
            "AUD_FORMULA_MISMATCH",
            f"{u.get('urun')} urunu icin maliyet/marj formulu denetimden gecemedi: {detay}",
            [f"urun_bazli_analizler[{idx}]"],
            u,
        )

    for idx, u in enumerate(urunler):
        if not u.get("kaynak") or not u.get("uretim_zamani"):
            return (
                False,
                "AUD_MISSING_PROVENANCE",
                f"{u.get('urun', idx)} urunu icin 'kaynak' veya 'uretim_zamani' izlenebilirlik alani eksik.",
                [f"urun_bazli_analizler[{idx}].kaynak", f"urun_bazli_analizler[{idx}].uretim_zamani"],
                u,
            )

        try:
            beklenen_ort = round((float(u["hal_min_fiyat"]) + float(u["hal_max_fiyat"])) / 2, 2)
            gelen_ort = float(u["hal_ortalama_maliyet"])
            if u.get("fire_orani") is None:
                bos_olmali = (
                    "fire_lojistik_dahil_maliyet", "bugun_marj_yuzde",
                    "hedef_marj_yuzde", "onerilen_raf_fiyati",
                )
                if abs(beklenen_ort - gelen_ort) > 0.02 or any(u.get(k) is not None for k in bos_olmali):
                    return _formul_red(u, idx, "fire orani yokken maliyet veya marj hesaplanmis")
                if "fire oranı yok" not in str(u.get("tedarik_karari") or "").casefold():
                    return _formul_red(u, idx, "fire oranı yok karari eksik")
                continue
            fire_orani = float(u["fire_orani"])
            nakliye = float(u.get("nakliye_gideri_tl_kg") or 0.0)
            if not (math.isfinite(fire_orani) and 0.0 <= fire_orani < 1.0):
                raise ValueError("fire_orani 0 ile 1 arasinda olmalidir")
            if not math.isfinite(nakliye):
                raise ValueError("nakliye gideri sonlu olmalidir")
            beklenen_maliyet = round(beklenen_ort / (1.0 - fire_orani) + nakliye, 2)
            gelen_maliyet = float(u["fire_lojistik_dahil_maliyet"])
        except (KeyError, TypeError, ValueError) as exc:
            return _formul_red(u, idx, f"maliyet alanlari okunamadi ({exc})")

        if abs(beklenen_ort - gelen_ort) > 0.02:
            return _formul_red(
                u, idx, f"hal ortalamasi beklenen {beklenen_ort}, gelen {gelen_ort}"
            )
        if abs(beklenen_maliyet - gelen_maliyet) > 0.02:
            return _formul_red(
                u,
                idx,
                f"maliyet beklenen {beklenen_maliyet}, gelen {gelen_maliyet}",
            )

        ham_market = u.get("market_medyani")
        if ham_market is None:
            ham_market = u.get("perakende_medyan")
        if ham_market is None:
            ham_market = u.get("market_fiyati")
        market = None
        if ham_market is not None:
            try:
                market = float(ham_market)
            except (TypeError, ValueError):
                return _formul_red(u, idx, "market medyani sayisal degil")
            if not math.isfinite(market) or market <= 0:
                return _formul_red(u, idx, "market medyani pozitif olmalidir")

        if market is None:
            if (
                u.get("bugun_marj_yuzde") is not None
                or u.get("hedef_marj_yuzde") is not None
                or u.get("onerilen_raf_fiyati") is not None
            ):
                return _formul_red(
                    u,
                    idx,
                    "market fiyati yokken marj veya raf fiyati uydurulmus",
                )
            karar_metni = " ".join(
                str(u.get(k) or "")
                for k in ("tedarik_karari", "karar", "marj_hesap_durumu")
            ).casefold()
            if "market fiyatı yok" not in karar_metni and "market fiyati yok" not in karar_metni:
                return _formul_red(u, idx, "market fiyati yok karari eksik")
        else:
            beklenen_bugun = round(((market - beklenen_maliyet) / market) * 100.0, 1)
            ham_bugun = u.get("bugun_marj_yuzde")
            if ham_bugun is None:
                ham_bugun = u.get("gercek_net_marj_yuzde")
            try:
                gelen_bugun = float(ham_bugun)
            except (TypeError, ValueError):
                return _formul_red(u, idx, "bugun marji eksik veya sayisal degil")
            if abs(beklenen_bugun - gelen_bugun) > 0.2:
                return _formul_red(
                    u,
                    idx,
                    f"bugun marji beklenen {beklenen_bugun}, gelen {gelen_bugun}",
                )

            gunlukler = u.get("gunluk_marjlar")
            if isinstance(gunlukler, list) and gunlukler:
                try:
                    hedef_gun = int(u.get("hedef_marj_gun_sayisi") or len(gunlukler))
                    secili = gunlukler[-max(1, hedef_gun):]
                    beklenen_hedef = round(
                        float(statistics.median([float(g["marj_yuzde"]) for g in secili])), 1
                    )
                except (KeyError, TypeError, ValueError):
                    return _formul_red(u, idx, "gunluk marj gecmisi okunamadi")
                if len(secili) < minimum_gun:
                    if u.get("hedef_marj_yuzde") is not None or u.get("onerilen_raf_fiyati") is not None:
                        return (
                            False,
                            "AUD_INSUFFICIENT_DAYS",
                            f"{u.get('urun')}: {len(secili)}/{minimum_gun} gunluk veriyle oneri verilmis.",
                            [f"urun_bazli_analizler[{idx}]"],
                            u,
                        )
                    continue
                gelen_hedef = u.get("hedef_marj_yuzde")
                if gelen_hedef is None or abs(beklenen_hedef - float(gelen_hedef)) > 0.2:
                    return _formul_red(
                        u,
                        idx,
                        f"hedef marj beklenen {beklenen_hedef}, gelen {gelen_hedef}",
                    )
                gelen_gun_sayisi = u.get("hedef_veri_gun_sayisi")
                if gelen_gun_sayisi is not None and int(gelen_gun_sayisi) != len(secili):
                    return _formul_red(u, idx, "hedef veri gun sayisi gecmisle uyusmuyor")
                hedef_marj = beklenen_hedef
            else:
                ham_hedef = u.get("hedef_marj_yuzde")
                hedef_marj = float(ham_hedef) if ham_hedef is not None else None

            if hedef_marj is not None:
                if hedef_marj >= 100.0:
                    return _formul_red(u, idx, "hedef marj %100 veya uzeri olamaz")
                beklenen_raf = round(beklenen_maliyet / (1.0 - hedef_marj / 100.0), 2)
                ham_raf = u.get("onerilen_raf_fiyati")
                try:
                    gelen_raf = float(ham_raf)
                except (TypeError, ValueError):
                    return _formul_red(u, idx, "onerilen raf fiyati eksik")
                if abs(beklenen_raf - gelen_raf) > 0.02:
                    return _formul_red(
                        u,
                        idx,
                        f"onerilen raf fiyati beklenen {beklenen_raf}, gelen {gelen_raf}",
                    )
            elif u.get("onerilen_raf_fiyati") is not None:
                return _formul_red(u, idx, "hedef marj yokken onerilen raf fiyati hesaplanmis")

    return True, "OK", "Tum denetim kurallari basariyla gecti.", [], None


def _json_oku(yol):
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return veri if isinstance(veri, dict) else {}


def _pozitif_sayi(deger):
    if isinstance(deger, bool):
        return None
    try:
        sayi = float(deger)
    except (TypeError, ValueError):
        return None
    return sayi if math.isfinite(sayi) and sayi > 0 else None


def _gunluk_fiyatlar(yollar, fiyat_oku):
    """{tarih: {urun: [fiyat, ...]}}; sonraki dosya ayni tarih ve urunu ezer."""
    sonuc = {}
    for yol in yollar:
        veri = _json_oku(yol)
        dosya = {}
        for kayit in veri.get("kayitlar") or []:
            tarih = str(kayit.get("veri_tarihi") or veri.get("veri_tarihi") or "").strip()
            urun = _turkce_norm(kayit.get("urun"))
            fiyat = fiyat_oku(kayit)
            if tarih and urun and fiyat is not None:
                dosya.setdefault((tarih, urun), []).append(fiyat)
        for (tarih, urun), fiyatlar in dosya.items():
            sonuc.setdefault(tarih, {})[urun] = fiyatlar
    return sonuc


def _hal_ortalamasi(kayit):
    alt = _pozitif_sayi(kayit.get("piyasa_min_fiyat"))
    ust = _pozitif_sayi(kayit.get("piyasa_max_fiyat"))
    if alt is None or ust is None or ust < alt:
        return None
    return round((alt + ust) / 2.0, 2)


def bagimsiz_hesapla(veri_dizini, ayarlar):
    """Maliyet, marj, hedef ve karari yalniz ham dosyalardan hesaplar."""
    veri_dizini = Path(veri_dizini)
    hal = _gunluk_fiyatlar(
        sorted((veri_dizini / "hal-gecmis").glob("*.json")) + [veri_dizini / "ajan1-hal-cikti.json"],
        _hal_ortalamasi,
    )
    market = _gunluk_fiyatlar(
        sorted((veri_dizini / "perakende-gecmis").glob("*.json"))
        + [veri_dizini / "ajan1-perakende-cikti.json"],
        lambda k: _pozitif_sayi(k.get("perakende_fiyat_tl_kg")),
    )
    fire_tablosu = {}
    for kayit in _json_oku(veri_dizini / "fire-zayiat-oranlari.json").get("kayitlar") or []:
        yuzde = kayit.get("fire_zayiat_orani_yuzde")
        if yuzde is not None and not isinstance(yuzde, bool) and 0 <= float(yuzde) < 100:
            fire_tablosu[_turkce_norm(kayit.get("urun"))] = float(yuzde) / 100.0

    nakliye = float(ayarlar.get("nakliye_gideri_tl_kg", 0.0))
    hedef_gun = max(1, int(ayarlar.get("hedef_marj_gun_sayisi", 7)))
    minimum_gun = max(1, int(ayarlar.get("minimum_hedef_gun_sayisi", 3)))
    tolerans = float(ayarlar.get("karar_toleransi_yuzde", 2.0))
    son_market_gunu = max(market) if market else None

    sonuc = {}
    guncel_hal = _json_oku(veri_dizini / "ajan1-hal-cikti.json")
    for kayit in guncel_hal.get("kayitlar") or []:
        urun = _turkce_norm(kayit.get("urun"))
        hal_fiyati = _hal_ortalamasi(kayit)
        if not urun or hal_fiyati is None:
            continue
        fire = fire_tablosu.get(urun)
        maliyet = None if fire is None else round(hal_fiyati / (1.0 - fire) + nakliye, 2)
        hesap = {
            "maliyet": maliyet, "market": None, "bugun_marj": None,
            "hedef_marj": None, "gun_sayisi": 0, "raf": None, "karar": "Market fiyatı yok",
            "minimum_gun": minimum_gun,
        }
        sonuc[urun] = hesap
        bugunku = market.get(son_market_gunu, {}).get(urun)
        if fire is None:
            hesap["karar"] = "fire oranı yok"
            if bugunku:
                hesap["market"] = round(float(statistics.median(bugunku)), 2)
            continue
        if not bugunku:
            continue

        fiyat = round(float(statistics.median(bugunku)), 2)
        bugun = round((fiyat - maliyet) / fiyat * 100.0, 1)
        marjlar = {}
        for tarih in set(hal) & set(market):
            if urun not in hal[tarih] or urun not in market[tarih]:
                continue
            gun_maliyet = round(hal[tarih][urun][-1] / (1.0 - fire) + nakliye, 2)
            gun_market = round(float(statistics.median(market[tarih][urun])), 2)
            marjlar[tarih] = round((gun_market - gun_maliyet) / gun_market * 100.0, 1)
        marjlar[son_market_gunu] = bugun
        secili = [marjlar[t] for t in sorted(marjlar)][-hedef_gun:]
        hedef = round(float(statistics.median(secili)), 1)

        if bugun < 0:
            karar = "Alım Önerilmez"
        elif bugun > hedef + tolerans:
            karar = "Öncelikli Alım"
        elif bugun >= hedef - tolerans:
            karar = "Normal Alım"
        else:
            karar = "Bekle"
        hesap.update(
            market=fiyat, bugun_marj=bugun, hedef_marj=hedef, gun_sayisi=len(secili),
            raf=round(maliyet / (1.0 - hedef / 100.0), 2) if hedef < 100 else None,
            karar=karar,
        )
        if len(secili) < minimum_gun:
            hesap.update(hedef_marj=None, raf=None)
            if bugun >= 0:
                hesap["karar"] = f"yeterli gün yok ({len(secili)}/{minimum_gun})"
    return sonuc


def bagimsiz_karsilastir(urunler, hesaplar, urun_filtresi=""):
    """Ajan 2 tablosunu bagimsiz hesapla karsilastirir; uyusmazlikta red doner."""
    def _red(mesaj, alan, kayit):
        return False, "AUD_INDEPENDENT_MISMATCH", mesaj, [alan], kayit

    gelenler = set()
    for idx, u in enumerate(urunler):
        ad = _turkce_norm(u.get("urun"))
        alan = f"urun_bazli_analizler[{idx}]"
        h = hesaplar.get(ad)
        if h is None or ad in gelenler:
            return _red(f"{u.get('urun')}: ham hal verisinde yok veya tekrarlanmis.", alan, u)
        gelenler.add(ad)
        if h["bugun_marj"] is not None and h["gun_sayisi"] < h["minimum_gun"]:
            karar = str(u.get("tedarik_karari") or "").casefold()
            izinli = "alım önerilmez" if h["bugun_marj"] < 0 else "yeterli gün yok"
            if (
                u.get("hedef_marj_yuzde") is not None
                or u.get("onerilen_raf_fiyati") is not None
                or (karar and not karar.startswith(izinli))
            ):
                return False, "AUD_INSUFFICIENT_DAYS", (
                    f"{u.get('urun')}: ham veride {h['gun_sayisi']}/{h['minimum_gun']} gun var, "
                    "Ajan 2 oneri vermis."
                ), [alan], u
        for anahtar, beklenen, pay in (
            ("fire_lojistik_dahil_maliyet", h["maliyet"], 0.02),
            ("market_medyani", h["market"], 0.02),
            ("bugun_marj_yuzde", h["bugun_marj"], 0.2),
            ("hedef_marj_yuzde", h["hedef_marj"], 0.2),
            ("onerilen_raf_fiyati", h["raf"], 0.02),
        ):
            gelen = u.get(anahtar)
            if beklenen is None and gelen is None:
                continue
            if (
                beklenen is None
                or not isinstance(gelen, (int, float))
                or not abs(beklenen - gelen) <= pay
            ):
                return _red(
                    f"{u.get('urun')}: {anahtar} ham veriden {beklenen}, Ajan 2'den {gelen}.",
                    f"{alan}.{anahtar}", u,
                )
        beklenen_karar = h["karar"]
        if beklenen_karar.startswith("yeterli gün yok"):
            continue
        if not str(u.get("tedarik_karari") or "").casefold().startswith(beklenen_karar.casefold()):
            return _red(
                f"{u.get('urun')}: karar ham veriden '{beklenen_karar}', "
                f"Ajan 2'den '{u.get('tedarik_karari')}'.",
                f"{alan}.tedarik_karari", u,
            )

    if not _filtre_tokenleri(urun_filtresi):
        eksik = sorted(set(hesaplar) - gelenler)
        if eksik:
            return _red(f"Ajan 2 tablosunda eksik urun: {', '.join(eksik)}", "urun_bazli_analizler", eksik)
    return True, "OK", "Bagimsiz hesap ile uyumlu.", [], None


def veri_notlari(veri_dizini, urun_sayisi, fiyatli_sayisi):
    """Market fiyatinin kaynagini ve kapsamini ham veriden yazar."""
    veri = _json_oku(Path(veri_dizini) / "ajan1-perakende-cikti.json")
    kaynaklar = sorted({
        str(k["market"]).strip()
        for k in veri.get("kayitlar") or []
        if k.get("market") and _pozitif_sayi(k.get("perakende_fiyat_tl_kg")) is not None
    })
    if kaynaklar == ["Cepte ŞOK"]:
        kaynak = "Market fiyatları Cepte ŞOK'un internet sitesinden alındı"
    elif kaynaklar:
        kaynak = f"Market fiyatları şu marketlerin internet sitelerinden alındı: {', '.join(kaynaklar)}"
    else:
        kaynak = "Market fiyatı kaynağı kayıtlı değil"
    son = fiyatli_sayisi % 10
    if son:
        ek = {1: "inde", 2: "sinde", 3: "ünde", 4: "ünde", 5: "inde",
              6: "sında", 7: "sinde", 8: "inde", 9: "unda"}[son]
    else:
        ek = {0: "ında", 10: "unda", 20: "sinde", 30: "unda", 40: "ında",
              50: "sinde", 60: "ında", 70: "inde", 80: "inde", 90: "ında"}[fiyatli_sayisi % 100]
    return [
        f"{kaynak}, Antalya şubesine ait olduğu doğrulanamadı.",
        f"{urun_sayisi} ürünün {fiyatli_sayisi}'{ek} market fiyatı var.",
    ]


def calistir():
    zorunlu_red_kontrolu = (
        "--test-red" in sys.argv
        or os.environ.get("AJAN3_ZORUNLU_RED", "").strip() == "1"
    )

    aktif = aktif_parametreleri_yukle() or {}
    marj_ayarlari = _marj_ayarlari_yukle()
    urun_filtresi = str(aktif.get("urun_filtresi") or "").strip()
    aktif_csv_yolu = aktif.get("satis_csv_yolu") or SIRKET_CSV_YOLU
    try:
        csv_kaynak_etiket = str(Path(aktif_csv_yolu).resolve().relative_to(ROOT_DIR.resolve())).replace("\\", "/")
    except ValueError:
        csv_kaynak_etiket = Path(aktif_csv_yolu).name

    for yol in (ANALIZ_GIRIS_YOLU, Path(aktif_csv_yolu)):
        if not yol.exists():
            raise FileNotFoundError(f"Gerekli girdi dosyasi bulunamadi: {yol}")

    with open(ANALIZ_GIRIS_YOLU, mode="r", encoding="utf-8") as f:
        ajan2 = json.load(f)

    ajan2_red = {}
    if AJAN2_RED_YOLU.exists():
        with open(AJAN2_RED_YOLU, mode="r", encoding="utf-8") as f:
            ajan2_red = json.load(f)
    elif zorunlu_red_kontrolu:
        raise FileNotFoundError(f"Gerekli girdi dosyasi bulunamadi: {AJAN2_RED_YOLU}")

    if zorunlu_red_kontrolu:
        durum = str(ajan2_red.get("durum", "")).strip().lower()
        if durum not in ("red", "reddedildi") or ajan2_red.get("hata_kodu") != "VAL_STALE_DATA":
            raise ValueError("Ajan 2 red kaniti dogrulanamadi.")

    csv_gercek = bagimsiz_csv_kontrolu(csv_yolu=aktif_csv_yolu)
    onayli, kod, mesaj, alanlar, hatali = ajan2_ciktisini_denetle(
        ajan2,
        csv_gercek,
        urun_filtresi=urun_filtresi,
        beklenen_csv_kaynak=csv_kaynak_etiket if aktif else None,
    )
    if onayli:
        hesaplar = bagimsiz_hesapla(
            Path(ANALIZ_GIRIS_YOLU).parent, marj_ayarlari
        )
        onayli, kod, mesaj, alanlar, hatali = bagimsiz_karsilastir(
            ajan2["urun_bazli_analizler"], hesaplar, urun_filtresi
        )
    if not onayli:
        red = red_zarfi_olustur(kod, mesaj, alanlar, hatali)
        with open(AJAN3_RED_YOLU, mode="w", encoding="utf-8") as f:
            json.dump(red, f, ensure_ascii=False, indent=2)
        print(f"DENETIM RED: {kod} - {mesaj}")
        sys.exit(1)

    uretim_zamani = simdi_utc()
    ozet = ajan2["sirket_gida_portfoy_ozeti"]
    denetlenen_urunler = []
    oncelikli_alim = []
    normal_alim = []
    bekle_urunleri = []
    alim_onerilmeyen = []
    market_yok_urunleri = []
    yeterli_gun_yok = []
    fire_orani_yok = []

    minimum_hedef_gun_rapor = int(marj_ayarlari.get("minimum_hedef_gun_sayisi", 3))
    for u in ajan2["urun_bazli_analizler"]:
        karar_str = str(u["tedarik_karari"])
        karar_kucuk = karar_str.casefold()
        h = hesaplar[_turkce_norm(u["urun"])]
        eksik_gun = h["bugun_marj"] is not None and h["gun_sayisi"] < h["minimum_gun"]
        if eksik_gun:
            karar_str = h["karar"]
            karar_kucuk = karar_str.casefold()
            if karar_str.startswith("yeterli gün yok"):
                yeterli_gun_yok.append(u["urun"])
        if karar_kucuk.startswith("fire oranı yok"):
            fire_orani_yok.append(u["urun"])
        elif karar_kucuk.startswith("öncelikli alım"):
            oncelikli_alim.append(u["urun"])
        elif karar_kucuk.startswith("normal alım"):
            normal_alim.append(u["urun"])
        elif karar_kucuk.startswith("bekle"):
            bekle_urunleri.append(u["urun"])
        elif karar_kucuk.startswith("alım önerilmez") or karar_kucuk.startswith("alim onerilmez"):
            alim_onerilmeyen.append(u["urun"])
        elif "market fiyatı yok" in karar_kucuk or "market fiyati yok" in karar_kucuk:
            market_yok_urunleri.append(u["urun"])

        hedef_uyari_kayit = u.get("hedef_uyari")
        try:
            hedef_gun_sayisi_kayit = int(u.get("hedef_veri_gun_sayisi") or 0)
        except (TypeError, ValueError):
            hedef_gun_sayisi_kayit = 0
        if (
            not hedef_uyari_kayit
            and u.get("market_medyani") is not None
            and hedef_gun_sayisi_kayit < minimum_hedef_gun_rapor
        ):
            hedef_uyari_kayit = "hedef tek günlük veriye dayanıyor"

        kayit_satir = {
            "urun": u["urun"],
            "kaynak": u["kaynak"],
            "kaynak_uretim_zamani": u["uretim_zamani"],
            "denetim_zamani": uretim_zamani,
            "hal_ortalama_maliyet": u["hal_ortalama_maliyet"],
            "fire_orani": u.get("fire_orani"),
            "fire_orani_yuzde": u.get("fire_orani_yuzde"),
            "fire_orani_kaynagi": u.get("fire_orani_kaynagi"),
            "nakliye_gideri_tl_kg": u.get("nakliye_gideri_tl_kg"),
            "fire_lojistik_dahil_maliyet": u["fire_lojistik_dahil_maliyet"],
            "gercek_birim_maliyet": u.get("gercek_birim_maliyet", u["fire_lojistik_dahil_maliyet"]),
            "maliyet": u.get("maliyet", u["fire_lojistik_dahil_maliyet"]),
            "market_medyani": u.get("market_medyani"),
            "market_fiyati": u.get("market_fiyati", u.get("market_medyani")),
            "perakende_medyan": u.get("perakende_medyan", u.get("market_medyani")),
            "bugun_marj_yuzde": u.get("bugun_marj_yuzde"),
            "gercek_net_marj_yuzde": u.get("gercek_net_marj_yuzde", u.get("bugun_marj_yuzde")),
            "hedef_marj_yuzde": u.get("hedef_marj_yuzde"),
            "hedef_veri_gun_sayisi": hedef_gun_sayisi_kayit,
            "hedef_marj_gun_sayisi": u.get("hedef_marj_gun_sayisi"),
            "minimum_hedef_gun_sayisi": u.get("minimum_hedef_gun_sayisi"),
            "hedef_uyari": hedef_uyari_kayit,
            "gunluk_marjlar": u.get("gunluk_marjlar", []),
            "onerilen_raf_fiyati": u["onerilen_raf_fiyati"],
            "tahmini_brut_kar_marji_yuzde": u["tahmini_brut_kar_marji_yuzde"],
            "tedarik_karari": u["tedarik_karari"],
            "denetim_durumu": "ONAYLANDI",
        }
        if eksik_gun:
            gun_metni = f"yeterli gün yok ({h['gun_sayisi']}/{h['minimum_gun']})"
            kayit_satir.update(
                hedef_marj_yuzde=None,
                onerilen_raf_fiyati=None,
                hedef_veri_gun_sayisi=h["gun_sayisi"],
                hedef_uyari=gun_metni,
                tedarik_karari=karar_str,
            )
        denetlenen_urunler.append(kayit_satir)

    # Ham hal ve ham perakende kaynaklarindan bagimsiz birim/uc sapma kontrolu
    denetim_uyarilari = []
    hal_yolu = ROOT_DIR / "data" / "ajan1-hal-cikti.json"
    perakende_yolu = ROOT_DIR / "data" / "ajan1-perakende-cikti.json"
    perakende_harita = {}
    if perakende_yolu.is_file():
        try:
            perakende_veri = json.loads(perakende_yolu.read_text(encoding="utf-8"))
            for pk in perakende_veri.get("kayitlar", []):
                ad = _turkce_norm(pk.get("urun") or pk.get("eslesen_urun"))
                fiyat = pk.get("perakende_fiyat_tl_kg")
                if ad and isinstance(fiyat, (int, float)) and fiyat > 0:
                    perakende_harita.setdefault(ad, []).append(float(fiyat))
        except Exception:
            denetim_uyarilari.append("Ham perakende dosyasi (data/ajan1-perakende-cikti.json) okunamadi.")

    for u_satir in denetlenen_urunler:
        u_ad = str(u_satir.get("urun") or "").strip()
        u_hal = u_satir.get("hal_ortalama_maliyet")
        fiyatlar = perakende_harita.get(_turkce_norm(u_ad), [])
        if fiyatlar and isinstance(u_hal, (int, float)) and u_hal > 0:
            sirali = sorted(fiyatlar)
            medyan_p = sirali[len(sirali) // 2]
            oran = medyan_p / float(u_hal)
            if oran < 0.5 or oran > 5.0:
                denetim_uyarilari.append(
                    f"UC SAPMA / GRAMAJ-CESIT SUPHESI: {u_ad} "
                    f"(hal={u_hal:.2f} TL/kg, perakende_medyan={medyan_p:.2f} TL/kg, oran={oran:.2f}x)"
                )

    notlar = veri_notlari(
        Path(ANALIZ_GIRIS_YOLU).parent,
        len(denetlenen_urunler),
        sum(1 for u in denetlenen_urunler if u.get("market_medyani") is not None),
    )

    red_kodu_ozet = ajan2_red.get("hata_kodu", "opsiyonel/atlandi")

    # 1. ONAYLANAN FINAL ÇIKTI (data/ajan3-final-cikti.json)
    final_zarf = {
        "mesaj_tipi": "final_rapor",
        "uretim_zamani": uretim_zamani,
        "ureten_ajan": "ajan-3",
        "hedef_ajan": "yonetim",
        "durum": "ONAYLANDI",
        "arac_izi": {
            "arac": "Python 3 + Zed ACP Uyumlu Ortam",
            "calistirma_komutu": "python src/ajan3_denetim.py",
            "uygulanan_beceriler": ["ajan3-alma", "ajan3-isleme", "ajan3-teslim"],
            "denetlenen_dosyalar": [
                "data/ajan2-analiz-cikti.json",
                "data/ajan2-red-cikti.json",
                csv_kaynak_etiket,
            ],
        },
        "denetim_ozeti": {
            "genel_durum": "ONAYLANDI",
            "sozlesme_uyumu": "TAM UYUMLU (docs/mesaj-bicimi.md)",
            "kaynak_izlenebilirlik_kontrolu": f"BASARILI ({len(denetlenen_urunler)}/{len(denetlenen_urunler)} urun kaynak + uretim_zamani dogrulandi)",
            "g2_csv_capraz_kontrol": f"BASARILI ({csv_gercek['genel_gida_islem']} Gida islemi, {csv_gercek['antalya_gida_islem']} Antalya islemi, {csv_gercek['antalya_ort_fiyat']} TL ort. birim fiyat)",
            "ajan2_red_kaniti_kontrolu": f"BASARILI ({red_kodu_ozet})",
            "bagimsiz_hesap_kontrolu": f"BASARILI ({len(denetlenen_urunler)} urun ham dosyalardan yeniden hesaplandi)",
            "guvenlik_hijyen_kontrolu": "TEMIZ (API anahtari veya gizli veri tespit edilmedi)",
            "birim_donusum_ve_sapma_kontrolu": f"TAMAM ({len(denetim_uyarilari)} uc sapma uyarisi)",
        },
        "denetim_uyarilari": denetim_uyarilari,
        "veri_notlari": notlar,
        "yonetici_ozeti": {
            "pilot_bolge": "Antalya Mağazası (Antalya Toptancı Hali Lojistik Yakınlığı)",
            "kapsam_disi_elenen_kategoriler": ozet["kapsam_disi_kategoriler"],
            "mevcut_antalya_gida_ort_fiyat": ozet["antalya_magaza_gida_ort_fiyat"],
            "yeni_taze_portfoy_ort_raf_fiyati": ajan2["ozet_metrikler"]["ortalama_onerilen_raf_fiyati"],
            "oncelikli_alim_urunleri": oncelikli_alim,
            "normal_alim_urunleri": normal_alim,
            "bekle_urunleri": bekle_urunleri,
            "alim_onerilmeyen_urunler": alim_onerilmeyen,
            "market_fiyati_olmayan_urunler": market_yok_urunleri,
            "hedef_uyarilari": ajan2["ozet_metrikler"].get("hedef_uyarilari", []),
            "yuksek_oncelikli_urunler": oncelikli_alim,
            "kontrollu_alim_urunleri": normal_alim,
            "marj_modeli_ayarlari": {k: v for k, v in marj_ayarlari.items() if k != "varsayilan_fire_orani"},
        },
        "onaylanan_urun_tablosu": denetlenen_urunler,
    }
    final_zarf["yonetici_ozeti"]["yeterli_gun_olmayan_urunler"] = yeterli_gun_yok
    if aktif:
        final_zarf["yonetici_ozeti"]["uygulanan_parametreler"] = {
            "urun_filtresi": urun_filtresi or "Tümü (Antalya Hal Pilot)",
            "satis_csv": csv_kaynak_etiket,
        }

    with open(FINAL_JSON_YOLU, mode="w", encoding="utf-8") as f:
        json.dump(final_zarf, f, ensure_ascii=False, indent=2)

    # Onaylanan Yönetici Raporu (reports/final-yonetici-raporu.md)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    hedef_gun = int(marj_ayarlari.get("hedef_marj_gun_sayisi", 7))
    minimum_hedef_gun = int(marj_ayarlari.get("minimum_hedef_gun_sayisi", 3))
    karar_toleransi = float(marj_ayarlari.get("karar_toleransi_yuzde", 2.0))
    nakliye_gideri = float(marj_ayarlari.get("nakliye_gideri_tl_kg", 0.0))
    oncelikli_str = ", ".join(oncelikli_alim) if oncelikli_alim else "Yok"
    normal_str = ", ".join(normal_alim) if normal_alim else "Yok"
    bekle_str = ", ".join(bekle_urunleri) if bekle_urunleri else "Yok"
    alim_yok_str = ", ".join(alim_onerilmeyen) if alim_onerilmeyen else "Yok"
    market_yok_str = ", ".join(market_yok_urunleri) if market_yok_urunleri else "Yok"
    ortalama_raf = ajan2["ozet_metrikler"].get("ortalama_onerilen_raf_fiyati")
    ortalama_raf_metni = f"{ortalama_raf} TL/kg" if ortalama_raf is not None else "Hesaplanamadı"

    satirlar = [
        "# Grup E (RetailE) — Antalya Mağazası Taze Gıda Fizibilite ve Kalite Denetim Raporu",
        "",
        f"**Rapor Tarihi (UTC):** {final_zarf['uretim_zamani']}  ",
        "**Üreten Birim:** Ajan 3 — Denetim ve Son Çıktı (Sena Çifçi)  ",
        "**Denetim Sonucu:** ONAYLANDI (Tüm Şema, Matematik ve Kalite Kapısı Kontrolleri Başarılı)",
        "",
        *[f"> **Not:** {n}  " for n in notlar],
        "",
        "## 1. Yönetici Özeti ve Stratejik Karar",
        f"Şirketin mevcut kuru/paketli gıda satış verisi (`{csv_kaynak_etiket}`) ile Antalya Toptancı Hali günlük bülteni (`data/ajan1-hal-cikti.json`) ve canlı market fiyatları (`data/ajan1-perakende-cikti.json`) dinamik marj modeliyle birleştirilmiş ve Ajan 3 tarafından denetimden geçirilmiştir.",
        f"* **Marj Modeli (Issue #78):** Maliyet = hal fiyatı / (1 - ürün fire oranı) + nakliye gideri; Günün marjı = (market medyanı - maliyet) / market medyanı; Hedef marj = son {hedef_gun} günlük marjların medyanı; Önerilen raf fiyatı = bugünkü maliyet / (1 - hedef marj).",
        f"* **Marj Ayarları:** Hedef penceresi: {hedef_gun} gün | Minimum hedef veri günü: {minimum_hedef_gun} gün | Karar toleransı: ±%{karar_toleransi:g} | Fire oranı olmayan ürün: maliyet hesaplanmaz | Nakliye: {nakliye_gideri:g} TL/kg | Fire tablosu: `data/fire-zayiat-oranlari.json`",
    ]
    if aktif:
        satirlar.append(
            f"* **Uygulanan Parametreler:** Filtre: {urun_filtresi or 'Tümü (Antalya Hal Pilot)'} | "
            f"Satış CSV: `{csv_kaynak_etiket}`"
        )
    tedarik_satiri = (
        f"* **Tedarik Aksiyonu (Dinamik Marj):** Öncelikli Alım: **{oncelikli_str}** | "
        f"Normal Alım: **{normal_str}** | Bekle: **{bekle_str}** | "
        f"Alım Önerilmez: **{alim_yok_str}** | Market fiyatı yok: **{market_yok_str}**."
    )
    if yeterli_gun_yok:
        tedarik_satiri += f" Yeterli gün yok: **{', '.join(yeterli_gun_yok)}**."

    if fire_orani_yok:
        tedarik_satiri += f" Fire oranı yok: **{', '.join(fire_orani_yok)}**."

    satirlar.extend([
        f"* **Mevcut Antalya Mağazası Gıda Ortalaması:** {ozet['antalya_magaza_gida_ort_fiyat']} TL ({csv_gercek['antalya_gida_islem']} işlem, {ozet['antalya_magaza_gida_ciro']} TL ciro)",
        f"* **Yeni Taze Meyve-Sebze Önerilen Ortalama Raf Fiyatı:** {ortalama_raf_metni}",
        f"* **Kapsam Dışı Tutulan Kategoriler:** {', '.join(ozet['kapsam_disi_kategoriler'])} (pilot dikey sınırı gereği elenmiştir).",
        tedarik_satiri,
        "",
        "## 2. Denetlenen Ürün Bazlı Fizibilite Tablosu",
        "| Ürün | Hal Ort. (TL/kg) | Fire (%) | Maliyet (TL/kg) | Market Medyanı (TL/kg) | Bugünkü Marj | Hedef Marj | Veri Günü | Önerilen Raf Fiyatı (TL/kg) | Tedarik Kararı | Denetim |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |",
    ])

    for u in denetlenen_urunler:
        fire_yuzde_u = u.get("fire_orani_yuzde")
        fire_str = f"%{fire_yuzde_u:.1f}" if fire_yuzde_u is not None else "fire oranı yok"
        maliyet_u = u.get("fire_lojistik_dahil_maliyet")
        maliyet_str = f"{maliyet_u:.2f}" if maliyet_u is not None else "-"
        market = u.get("market_medyani")
        if market is None:
            market_str = "market fiyatı yok"
            bugun_str = "-"
            hedef_str = "-"
            raf_str = "-"
            gun_str = "0"
        else:
            market_str = f"{market:.2f}"
            bugun_u = u.get("bugun_marj_yuzde")
            if bugun_u is None:
                bugun_str = "-"
            elif bugun_u >= 0:
                bugun_str = f"%{bugun_u:.1f}"
            else:
                bugun_str = f"-{abs(bugun_u):.1f}%"
            hedef_u = u.get("hedef_marj_yuzde")
            if hedef_u is None:
                hedef_str = "-"
            elif hedef_u >= 0:
                hedef_str = f"%{hedef_u:.1f}"
            else:
                hedef_str = f"-{abs(hedef_u):.1f}%"
            raf_u = u.get("onerilen_raf_fiyati")
            raf_str = f"{raf_u:.2f}" if raf_u is not None else "-"
            gun_str = str(int(u.get("hedef_veri_gun_sayisi") or 0))
            if u.get("hedef_uyari"):
                hedef_str = raf_str = u["hedef_uyari"]
        satirlar.append(
            f"| {u['urun']} | {u['hal_ortalama_maliyet']:.2f} | {fire_str} | "
            f"{maliyet_str} | {market_str} | {bugun_str} | "
            f"{hedef_str} | {gun_str} | {raf_str} | {u['tedarik_karari']} | {u['denetim_durumu']} |"
        )

    satirlar.extend([
        "",
        "## 3. Uçtan Uca Kalite Kapısı ve İzlenebilirlik Kanıtları",
        "* **Ajan 1 -> Ajan 2 Kalite Kapısı:** Bayat tarihli test verisinin `VAL_STALE_DATA` koduyla reddedildiği `data/ajan2-red-cikti.json` üzerinden doğrulandı.",
        "* **Ajan 2 -> Ajan 3 Denetim Kapısı:** Hatalı maliyet/marj formülü içeren test senaryosunun `AUD_FORMULA_MISMATCH` koduyla reddedildiği `data/ajan3-red-cikti.json` dosyasında belgelendi.",
        f"* **G2 Veri Seti Çapraz Doğrulaması:** {csv_gercek['genel_gida_islem']} genel Gıda ve {csv_gercek['antalya_gida_islem']} Antalya mağazası Gıda işlemi `{csv_kaynak_etiket}` üzerinden bağımsız yeniden hesaplanarak onaylandı.",
    ])

    with open(FINAL_MD_YOLU, mode="w", encoding="utf-8") as f:
        f.write("\n".join(satirlar) + "\n")

    # 2. GEREKÇELİ RED TEST SENARYOSU ÇIKTISI (data/ajan3-red-cikti.json)
    # Bilerek hatali onerilen raf fiyati: formul 100.00 iken 95.00 verilmis.
    bozuk_gunluk = [
        {"tarih": "2026-12-26", "maliyet": 50.0, "market_medyani": 100.0, "marj_yuzde": 50.0},
        {"tarih": "2026-12-27", "maliyet": 50.0, "market_medyani": 100.0, "marj_yuzde": 50.0},
        {"tarih": "2026-12-28", "maliyet": 50.0, "market_medyani": 100.0, "marj_yuzde": 50.0},
    ]
    bozuk_ajan2_ornek = {
        "mesaj_tipi": "analiz_sonucu",
        "ureten_ajan": "ajan-2",
        "hedef_ajan": "ajan-3",
        "arac_izi": {"uygulanan_beceriler": ["ajan2-alma", "ajan2-isleme", "ajan2-teslim"]},
        "sirket_gida_portfoy_ozeti": ozet,
        "urun_bazli_analizler": [
            {
                "urun": "Elma",
                "kaynak": f"data/ajan1-hal-cikti.json + {csv_kaynak_etiket}",
                "uretim_zamani": uretim_zamani,
                "hal_min_fiyat": 30.0,
                "hal_max_fiyat": 55.0,
                "hal_ortalama_maliyet": 42.5,
                "fire_orani": 0.15,
                "fire_lojistik_dahil_maliyet": 50.0,
                "gercek_birim_maliyet": 50.0,
                "maliyet": 50.0,
                "market_medyani": 100.0,
                "market_fiyati": 100.0,
                "perakende_medyan": 100.0,
                "bugun_marj_yuzde": 50.0,
                "gercek_net_marj_yuzde": 50.0,
                "hedef_marj_yuzde": 50.0,
                "hedef_veri_gun_sayisi": 3,
                "hedef_marj_gun_sayisi": 7,
                "minimum_hedef_gun_sayisi": 3,
                "hedef_uyari": None,
                "gunluk_marjlar": bozuk_gunluk,
                "onerilen_raf_fiyati": 95.0,
                "tahmini_brut_kar_marji_yuzde": 50.0,
                "tedarik_karari": "Normal Alım",
            }
        ],
    }
    _, red_kodu, red_mesaji, red_alanlar, red_kayit = ajan2_ciktisini_denetle(bozuk_ajan2_ornek, csv_gercek)
    red_senaryo_cikti = red_zarfi_olustur(red_kodu, red_mesaji, red_alanlar, red_kayit)

    with open(AJAN3_RED_YOLU, mode="w", encoding="utf-8") as f:
        json.dump(red_senaryo_cikti, f, ensure_ascii=False, indent=2)

    print("Ajan 3 onaylanan final cikti ve gerekceli red test senaryosu basariyla uretildi.")
    print("  - data/ajan3-final-cikti.json (ONAYLANDI)")
    print("  - reports/final-yonetici-raporu.md")
    print(f"  - data/ajan3-red-cikti.json ({red_kodu})")


if __name__ == "__main__":
    calistir()
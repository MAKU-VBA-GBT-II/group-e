"""Ajan 2 — Veri alma, kalite doğrulama, birleştirme ve finansal fizibilite analizi.

Girdi:
- data/ajan1-hal-cikti.json          (Ajan 1 canlı piyasa verisi)
- data/ajan1-perakende-cikti.json    (Ajan 1 canlı market fiyatları)
- data/perakende-satislari-g2.csv    (şirketin sentetik G2 satış verisi)
- data/fire-zayiat-oranlari.json     (ürün bazlı fire oranları)
- data/hal-gecmis/*.json             (günlük hal geçmişi)
- data/perakende-gecmis/*.json       (günlük market fiyat geçmişi)
- config.json                        (marj_modeli_ayarlari)

Çıktı:
- data/ajan2-analiz-cikti.json       (Ajan 3'e teslim edilecek analiz zarfı)
- data/ajan2-red-cikti.json          (bayat/bozuk girdi için gerekçeli red kanıtı)

Çalıştırma:
  python src/ajan2_analiz.py
"""

import csv
import json
import math
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
_ORIJINAL_ROOT_DIR = ROOT_DIR
HAL_VERI_YOLU = ROOT_DIR / "data" / "ajan1-hal-cikti.json"
SIRKET_CSV_YOLU = ROOT_DIR / "data" / "perakende-satislari-g2.csv"
ANALIZ_CIKTI_YOLU = ROOT_DIR / "data" / "ajan2-analiz-cikti.json"
RED_CIKTI_YOLU = ROOT_DIR / "data" / "ajan2-red-cikti.json"
AKTIF_PARAM_YOLU = ROOT_DIR / "runs" / "_aktif_parametreler.json"

ZORUNLU_ALANLAR = [
    "urun",
    "kategori",
    "piyasa_min_fiyat",
    "piyasa_max_fiyat",
    "birim",
    "veri_tarihi",
]

SIRKET_ZORUNLU_SUTUNLAR = [
    "satis_id",
    "tarih",
    "urun",
    "kategori",
    "adet",
    "birim_fiyat",
    "toplam_tutar",
    "magaza",
]

REFERANS_TARIH = datetime.now(timezone.utc).strftime("%Y-%m-%d")
ARAC_ADI = "Python 3.12 + OpenCode (ACP uyumlu)"

# Dinamik marj modeli varsayilanlari (asil ayarlar config.json -> marj_modeli_ayarlari).
VARSAYILAN_MARJ_AYARLARI = {
    "hedef_marj_gun_sayisi": 7,
    "minimum_hedef_gun_sayisi": 3,
    "karar_toleransi_yuzde": 2.0,
    "varsayilan_fire_orani": 0.15,
    "nakliye_gideri_tl_kg": 0.0,
}

HEDEF_UYARI_TEK_GUN = "hedef tek günlük veriye dayanıyor"
MARKET_YOK_METNI = "market fiyatı yok"


def _config_marj_ayarlari_yukle() -> dict:
    adaylar = []
    for dizin in (Path(ROOT_DIR), Path(_ORIJINAL_ROOT_DIR)):
        cfg_yolu = dizin / "config.json"
        if cfg_yolu not in adaylar:
            adaylar.append(cfg_yolu)
    for cfg_yolu in adaylar:
        if cfg_yolu.exists():
            try:
                veri = json.loads(cfg_yolu.read_text(encoding="utf-8"))
                if isinstance(veri, dict):
                    ayarlar = dict(VARSAYILAN_MARJ_AYARLARI)
                    ham = veri.get("marj_modeli_ayarlari", {}) or {}
                    if isinstance(ham, dict):
                        ayarlar.update(ham)
                    return ayarlar
            except Exception:
                pass
    return dict(VARSAYILAN_MARJ_AYARLARI)


_MARJ_AYARLARI = _config_marj_ayarlari_yukle()
VARSAYILAN_FIRE_LOJISTIK_ORANI = float(_MARJ_AYARLARI.get("varsayilan_fire_orani", 0.15))


def _veri_dizini() -> Path:
    return Path(HAL_VERI_YOLU).parent


def _json_oku_guvenli(yol: Path):
    try:
        return json.loads(yol.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None


def _fire_orani_tablosu_yukle() -> dict:
    ham = _json_oku_guvenli(_veri_dizini() / "fire-zayiat-oranlari.json")
    sonuc = {}
    if isinstance(ham, dict):
        for kayit in ham.get("kayitlar", []) or []:
            if not isinstance(kayit, dict):
                continue
            urun = kayit.get("urun")
            deger = kayit.get("fire_zayiat_orani_yuzde")
            if urun is None or deger is None or isinstance(deger, bool):
                continue
            try:
                oran = float(deger) / 100.0
            except (TypeError, ValueError):
                continue
            if math.isfinite(oran) and 0.0 <= oran < 1.0:
                sonuc[_turkce_norm(urun)] = oran
    return sonuc


def _hal_fiyat_ortalamasi(kayit: dict):
    try:
        min_f = float(kayit["piyasa_min_fiyat"])
        max_f = float(kayit["piyasa_max_fiyat"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (math.isfinite(min_f) and math.isfinite(max_f)) or min_f <= 0 or max_f < min_f:
        return None
    return round((min_f + max_f) / 2.0, 2)


def _hal_gunluk_ortalamalari(veri) -> dict:
    """{tarih: {norm_urun: ortalama_hal_fiyati}} dondurur."""
    sonuc = {}
    if not isinstance(veri, dict):
        return sonuc
    kayitlar = veri.get("kayitlar", [])
    if not isinstance(kayitlar, list):
        return sonuc
    ust_tarih = str(veri.get("veri_tarihi") or "").strip()
    for kayit in kayitlar:
        if not isinstance(kayit, dict):
            continue
        urun = str(kayit.get("urun") or "").strip()
        if not urun:
            continue
        tarih = str(kayit.get("veri_tarihi") or ust_tarih).strip()
        if not tarih:
            continue
        ortalama = _hal_fiyat_ortalamasi(kayit)
        if ortalama is None:
            continue
        sonuc.setdefault(tarih, {})[_turkce_norm(urun)] = ortalama
    return sonuc


def _retail_gunluk_kayitlari(veri) -> dict:
    """{tarih: {norm_urun: [perakende_fiyat_tl_kg, ...]}} dondurur."""
    sonuc = {}
    if not isinstance(veri, dict):
        return sonuc
    kayitlar = veri.get("kayitlar", [])
    if not isinstance(kayitlar, list):
        return sonuc
    ust_tarih = str(veri.get("veri_tarihi") or "").strip()
    for kayit in kayitlar:
        if not isinstance(kayit, dict):
            continue
        urun = str(kayit.get("urun") or "").strip()
        if not urun:
            continue
        tarih = str(kayit.get("veri_tarihi") or ust_tarih).strip()
        if not tarih:
            continue
        ham_fiyat = kayit.get("perakende_fiyat_tl_kg")
        if ham_fiyat is None or isinstance(ham_fiyat, bool):
            continue
        try:
            fiyat = float(ham_fiyat)
        except (TypeError, ValueError):
            continue
        if math.isfinite(fiyat) and fiyat > 0:
            sonuc.setdefault(tarih, {}).setdefault(_turkce_norm(urun), []).append(fiyat)
    return sonuc


def _tum_piyasa_gecmisi():
    """Hal ve market fiyatlarini günlük olarak birlestirir."""
    veri_dizini = _veri_dizini()
    hal_by_date = {}
    retail_by_date = {}

    hal_gecmis = veri_dizini / "hal-gecmis"
    if hal_gecmis.is_dir():
        for yol in sorted(hal_gecmis.glob("*.json")):
            for tarih, urunler in _hal_gunluk_ortalamalari(_json_oku_guvenli(yol)).items():
                hal_by_date.setdefault(tarih, {}).update(urunler)

    perakende_gecmis = veri_dizini / "perakende-gecmis"
    if perakende_gecmis.is_dir():
        for yol in sorted(perakende_gecmis.glob("*.json")):
            for tarih, urunler in _retail_gunluk_kayitlari(_json_oku_guvenli(yol)).items():
                hedef = retail_by_date.setdefault(tarih, {})
                for urun, fiyatlar in urunler.items():
                    hedef[urun] = list(fiyatlar)

    # Guncel dosyalar gecmiste ayni tarih varsa guncel kabul edilir.
    guncel_hal = _json_oku_guvenli(Path(HAL_VERI_YOLU))
    for tarih, urunler in _hal_gunluk_ortalamalari(guncel_hal).items():
        hal_by_date.setdefault(tarih, {}).update(urunler)

    guncel_retail = _json_oku_guvenli(veri_dizini / "ajan1-perakende-cikti.json")
    for tarih, urunler in _retail_gunluk_kayitlari(guncel_retail).items():
        hedef = retail_by_date.setdefault(tarih, {})
        for urun, fiyatlar in urunler.items():
            hedef[urun] = list(fiyatlar)

    return hal_by_date, retail_by_date


def simdi_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def red_zarfi_olustur(hata_kodu, gerekce, hatali_kayit=None, sorunlu_alanlar=None):
    """docs/mesaj-bicimi.md red zarfı + Ajan 2'ye özgü hata kodu alanları."""
    return {
        "mesaj_tipi": "hata_bildirimi",
        "uretim_zamani": simdi_utc(),
        "ureten_ajan": "ajan-2",
        "hedef_ajan": "ajan-1",
        "durum": "red",
        "hata_kodu": hata_kodu,
        "red_gerekcesi": gerekce,
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar or [],
        "hatali_ornek": hatali_kayit or {},
    }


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

    guncel_varsayilan_fire = float(
        _config_marj_ayarlari_yukle().get("varsayilan_fire_orani", VARSAYILAN_FIRE_LOJISTIK_ORANI)
    )
    ham_fire = veri.get("fire_lojistik_orani", guncel_varsayilan_fire)
    if isinstance(ham_fire, bool):
        raise ValueError("fire_lojistik_orani sayisal olmalidir.")
    fire_orani = float(ham_fire)
    if not math.isfinite(fire_orani) or fire_orani < 0.0 or fire_orani > 0.95:
        raise ValueError("fire_lojistik_orani 0 ile 0.95 arasinda olmalidir.")

    ham_marj = veri.get("min_kar_marji_yuzde")
    min_marj = None
    if ham_marj is not None:
        if isinstance(ham_marj, bool):
            raise ValueError("min_kar_marji_yuzde sayisal olmalidir.")
        min_marj = float(ham_marj)
        if not math.isfinite(min_marj) or min_marj < 0.0 or min_marj > 100.0:
            raise ValueError("min_kar_marji_yuzde 0 ile 100 arasinda olmalidir.")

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
        "min_kar_marji_yuzde": min_marj,
        "satis_csv_yolu": satis_csv_yolu,
    }


def _bos_mu(deger):
    if deger is None:
        return True
    if isinstance(deger, str) and not deger.strip():
        return True
    return False


def _sayi_mi(deger):
    try:
        float(deger)
        return True
    except (TypeError, ValueError):
        return False


def hal_verisini_dogrula(veri, referans_tarih_str=REFERANS_TARIH):
    """Ajan 1 çıktısını şema, tip, birim ve tazelik açısından denetler."""
    if not isinstance(veri, dict) or veri.get("mesaj_tipi") != "piyasa_verisi":
        return (
            False,
            "VAL_SCHEMA_ERROR",
            "Gecersiz mesaj_tipi: 'piyasa_verisi' bekleniyordu.",
            None,
            ["mesaj_tipi"],
        )

    kayitlar = veri.get("kayitlar", [])
    if not isinstance(kayitlar, list) or not kayitlar:
        return (
            False,
            "VAL_SCHEMA_ERROR",
            "Bos veya gecersiz kayit listesi: en az 1 piyasa kaydi gerekli.",
            None,
            ["kayitlar"],
        )

    ref_tarih = datetime.strptime(referans_tarih_str, "%Y-%m-%d").date()

    for idx, kayit in enumerate(kayitlar):
        if not isinstance(kayit, dict):
            return (
                False,
                "VAL_SCHEMA_ERROR",
                "Kayit nesnesi sozluk (object) olmalidir.",
                None,
                [f"kayitlar[{idx}]"],
            )

        for alan in ZORUNLU_ALANLAR:
            if alan not in kayit or _bos_mu(kayit[alan]):
                return (
                    False,
                    "VAL_MISSING_FIELD",
                    f"Eksik veya bos zorunlu alan: '{alan}'",
                    kayit,
                    [f"kayitlar[{idx}].{alan}"],
                )

        if str(kayit["kategori"]).strip() != "Gıda":
            return (
                False,
                "VAL_MISSING_FIELD",
                f"Kategori kapsam disi: '{kayit['kategori']}' yerine 'Gıda' bekleniyor.",
                kayit,
                [f"kayitlar[{idx}].kategori"],
            )

        if str(kayit["birim"]).strip() != "TL/kg":
            return (
                False,
                "VAL_UNIT_MISMATCH",
                f"Birim uyusmazligi: '{kayit['birim']}' yerine 'TL/kg' bekleniyor.",
                kayit,
                [f"kayitlar[{idx}].birim"],
            )

        if not _sayi_mi(kayit["piyasa_min_fiyat"]) or not _sayi_mi(kayit["piyasa_max_fiyat"]):
            return (
                False,
                "VAL_SCHEMA_ERROR",
                "Fiyat alanlari sayisal degere donusturulemedi.",
                kayit,
                [f"kayitlar[{idx}].piyasa_min_fiyat", f"kayitlar[{idx}].piyasa_max_fiyat"],
            )

        min_f = float(kayit["piyasa_min_fiyat"])
        max_f = float(kayit["piyasa_max_fiyat"])
        if min_f <= 0 or max_f <= 0 or max_f < min_f:
            return (
                False,
                "VAL_SCHEMA_ERROR",
                f"Gecersiz fiyat araligi: min={min_f}, max={max_f}",
                kayit,
                [f"kayitlar[{idx}].piyasa_min_fiyat", f"kayitlar[{idx}].piyasa_max_fiyat"],
            )

        try:
            veri_tarihi = datetime.strptime(str(kayit["veri_tarihi"]), "%Y-%m-%d").date()
        except ValueError:
            return (
                False,
                "VAL_SCHEMA_ERROR",
                f"Gecersiz tarih bicimi: '{kayit['veri_tarihi']}' (YYYY-MM-DD bekleniyor).",
                kayit,
                [f"kayitlar[{idx}].veri_tarihi"],
            )

        gun_farki = (ref_tarih - veri_tarihi).days
        if gun_farki > 3:
            return (
                False,
                "VAL_STALE_DATA",
                f"Bayat veri: {kayit['veri_tarihi']} tarihli kayit 3 gunluk tazelik sinirini asiyor ({gun_farki} gun).",
                kayit,
                [f"kayitlar[{idx}].veri_tarihi"],
            )
        if gun_farki < 0:
            return (
                False,
                "VAL_SCHEMA_ERROR",
                f"Gelecek tarihli kayit: {kayit['veri_tarihi']} referans tarihinden ({referans_tarih_str}) sonra.",
                kayit,
                [f"kayitlar[{idx}].veri_tarihi"],
            )

    return True, "OK", "Dogrulama basarili.", None, []


def sirket_gida_ozeti_getir(uretim_zamani, csv_yolu=None):
    hedef_csv = Path(csv_yolu) if csv_yolu else SIRKET_CSV_YOLU
    try:
        kaynak_etiket = str(hedef_csv.resolve().relative_to(ROOT_DIR.resolve())).replace("\\", "/")
    except ValueError:
        kaynak_etiket = hedef_csv.name

    if not hedef_csv.exists():
        raise FileNotFoundError(f"{kaynak_etiket} dosyasi bulunamadi.")
    if hedef_csv.stat().st_size == 0:
        raise ValueError(f"{kaynak_etiket} dosyasi bos.")

    with open(hedef_csv, mode="r", encoding="utf-8-sig", newline="") as f:
        ilk_satir = f.readline()
        ayirac = _csv_ayrac_belirle(ilk_satir)
        f.seek(0)

        okuyucu = csv.DictReader(f, delimiter=ayirac)
        eksik_sutunlar = [s for s in SIRKET_ZORUNLU_SUTUNLAR if s not in (okuyucu.fieldnames or [])]
        if eksik_sutunlar:
            raise ValueError(
                f"{kaynak_etiket} basligi eksik sutunlar iceriyor: {', '.join(eksik_sutunlar)}"
            )

        gida_kayitlari = []
        antalya_gida_kayitlari = []
        kapsam_disi = set()

        for satir_no, satir in enumerate(okuyucu, start=2):
            kat = (satir.get("kategori") or "").strip()
            if kat == "Gıda":
                try:
                    fiyat = float(satir["birim_fiyat"])
                    tutar = float(satir["toplam_tutar"])
                    adet = int(satir["adet"])
                except (TypeError, ValueError) as hata:
                    raise ValueError(
                        f"{kaynak_etiket} satir {satir_no}: sayisal alan hatasi ({hata})"
                    ) from hata
                gida_kayitlari.append((fiyat, tutar, adet))
                if (satir.get("magaza") or "").strip() == "Antalya":
                    antalya_gida_kayitlari.append((fiyat, tutar, adet))
            elif kat:
                kapsam_disi.add(kat)

    if not gida_kayitlari:
        raise ValueError(f"{kaynak_etiket} icinde kategori == 'Gıda' olan kayit bulunamadi.")
    if not antalya_gida_kayitlari:
        raise ValueError(f"{kaynak_etiket} icinde Antalya magazasina ait Gıda kaydi bulunamadi.")

    genel_ort_fiyat = round(sum(x[0] for x in gida_kayitlari) / len(gida_kayitlari), 2)
    genel_toplam_ciro = round(sum(x[1] for x in gida_kayitlari), 2)
    genel_toplam_adet = sum(x[2] for x in gida_kayitlari)

    antalya_ort_fiyat = round(
        sum(x[0] for x in antalya_gida_kayitlari) / len(antalya_gida_kayitlari), 2
    )
    antalya_toplam_ciro = round(sum(x[1] for x in antalya_gida_kayitlari), 2)
    antalya_toplam_adet = sum(x[2] for x in antalya_gida_kayitlari)

    return {
        "kaynak": kaynak_etiket,
        "kaynak_dosya": kaynak_etiket,
        "uretim_zamani": uretim_zamani,
        "alt_portfoy": "Mevcut Kuru/Paketli Gıda Portföyü",
        "eslestirme_anahtari": "kategori == 'Gıda' & magaza == 'Antalya'",
        "kapsam_disi_kategoriler": sorted(list(kapsam_disi)),
        "genel_gida_islem_sayisi": len(gida_kayitlari),
        "genel_gida_toplam_adet": genel_toplam_adet,
        "genel_gida_ort_birim_fiyat": genel_ort_fiyat,
        "genel_gida_toplam_ciro": genel_toplam_ciro,
        "antalya_magaza_gida_islem_sayisi": len(antalya_gida_kayitlari),
        "antalya_magaza_gida_toplam_adet": antalya_toplam_adet,
        "antalya_magaza_gida_ort_fiyat": antalya_ort_fiyat,
        "antalya_magaza_gida_ciro": antalya_toplam_ciro,
    }

def _red_yaz(red):
    with open(RED_CIKTI_YOLU, mode="w", encoding="utf-8") as f:
        json.dump(red, f, ensure_ascii=False, indent=2)


def maliyet_hesapla(
    hal_ortalama_maliyet,
    fire_orani=VARSAYILAN_FIRE_LOJISTIK_ORANI,
    nakliye_gideri_tl_kg=0.0,
):
    """Issue #78 maliyet formulu: hal / (1 - fire) + nakliye."""
    hal = float(hal_ortalama_maliyet)
    fire = float(fire_orani)
    nakliye = float(nakliye_gideri_tl_kg or 0.0)
    if not math.isfinite(hal) or hal <= 0:
        raise ValueError("hal_ortalama_maliyet pozitif olmalidir.")
    if not math.isfinite(fire) or fire < 0.0 or fire >= 1.0:
        raise ValueError("fire_orani 0 ile 1 arasinda olmalidir.")
    if not math.isfinite(nakliye):
        raise ValueError("nakliye_gideri_tl_kg sonlu olmalidir.")
    return round(hal / (1.0 - fire) + nakliye, 2)


def gunluk_marj_hesapla(maliyet, market_medyani):
    """Issue #78 gunun marji: (market medyani - maliyet) / market medyani."""
    if market_medyani is None or maliyet is None:
        return None
    market = float(market_medyani)
    maliyet = float(maliyet)
    if market <= 0:
        return None
    return round(((market - maliyet) / market) * 100.0, 1)


def gercek_kar_marji_hesapla(
    hal_ortalama_maliyet,
    perakende_medyan,
    fire_lojistik_orani=VARSAYILAN_FIRE_LOJISTIK_ORANI,
    nakliye_gideri_tl_kg=0.0,
):
    """Gercek perakende medyanina gore net kar marjini Issue #78 formuluyle hesaplar."""
    perakende_medyan = float(perakende_medyan)
    if not math.isfinite(perakende_medyan) or perakende_medyan <= 0:
        raise ValueError("perakende_medyan pozitif olmalidir.")
    gercek_birim_maliyet = maliyet_hesapla(
        hal_ortalama_maliyet, fire_lojistik_orani, nakliye_gideri_tl_kg
    )
    gercek_kar_tl = round(perakende_medyan - gercek_birim_maliyet, 2)
    gercek_net_marj_yuzde = gunluk_marj_hesapla(gercek_birim_maliyet, perakende_medyan)
    return {
        "gercek_birim_maliyet": gercek_birim_maliyet,
        "gercek_kar_tl": gercek_kar_tl,
        "gercek_net_marj_yuzde": gercek_net_marj_yuzde,
    }


def dinamik_karar_ver(
    bugun_marj_yuzde,
    hedef_marj_yuzde,
    karar_toleransi_yuzde=2.0,
):
    """Issue #78 karar kurali: hedefe gore öncelikli/normal/bekle/alim yok."""
    if bugun_marj_yuzde is None:
        return "Market fiyatı yok"
    marj = float(bugun_marj_yuzde)
    if marj < 0:
        return "Alım Önerilmez"
    if hedef_marj_yuzde is None:
        return "Hedef Marj Bekleniyor"
    hedef = float(hedef_marj_yuzde)
    tolerans = float(karar_toleransi_yuzde)
    if marj > hedef + tolerans:
        return "Öncelikli Alım"
    if marj >= hedef - tolerans:
        return "Normal Alım"
    return "Bekle"


def kar_marji_siniflandir(
    gercek_net_marj_yuzde,
    hedef_marj_yuzde=None,
    tolerans_yuzde=2.0,
):
    """Eski cagrilar icin dinamik karar metnine geriye donuk sarmalayici."""
    return dinamik_karar_ver(gercek_net_marj_yuzde, hedef_marj_yuzde, tolerans_yuzde)


def gercek_marj_alanlari_olustur(
    kayit,
    hal_ortalama_maliyet,
    fire_lojistik_orani=VARSAYILAN_FIRE_LOJISTIK_ORANI,
    hedef_marj_yuzde=None,
    karar_toleransi_yuzde=2.0,
    nakliye_gideri_tl_kg=0.0,
):
    """Ajan 1 kaydinda perakende_medyan varsa dinamik marj alanlarini dondurur.

    Perakende verisi yoksa None dondurur; market fiyati uydurulmaz.
    """
    ham_medyan = kayit.get("perakende_medyan")
    if _bos_mu(ham_medyan):
        return None
    try:
        perakende_medyan = float(ham_medyan)
    except (TypeError, ValueError):
        return None
    if perakende_medyan <= 0:
        return None

    hesap = gercek_kar_marji_hesapla(
        hal_ortalama_maliyet,
        perakende_medyan,
        fire_lojistik_orani,
        nakliye_gideri_tl_kg,
    )
    alanlar = {
        "market_medyani": round(perakende_medyan, 2),
        "perakende_medyan": round(perakende_medyan, 2),
        "gercek_birim_maliyet": hesap["gercek_birim_maliyet"],
        "gercek_kar_tl": hesap["gercek_kar_tl"],
        "gercek_net_marj_yuzde": hesap["gercek_net_marj_yuzde"],
        "bugun_marj_yuzde": hesap["gercek_net_marj_yuzde"],
        "kar_marji_sinifi": dinamik_karar_ver(
            hesap["gercek_net_marj_yuzde"], hedef_marj_yuzde, karar_toleransi_yuzde
        ),
    }
    for alan in ("perakende_min_fiyat", "perakende_max_fiyat"):
        ham = kayit.get(alan)
        if _bos_mu(ham):
            continue
        try:
            alanlar[alan] = round(float(ham), 2)
        except (TypeError, ValueError):
            pass
    return alanlar


def calistir(
    fire_lojistik_orani=None,
    urun_filtresi=None,
    min_kar_marji_yuzde=None,
    satis_csv_yolu=None,
):
    marj_ayarlari = _config_marj_ayarlari_yukle()
    varsayilan_fire_ayari = float(marj_ayarlari.get("varsayilan_fire_orani", 0.15))
    acik_param_verildi = any(
        v is not None
        for v in (fire_lojistik_orani, urun_filtresi, min_kar_marji_yuzde, satis_csv_yolu)
    )
    aktif = aktif_parametreleri_yukle() or {}
    if fire_lojistik_orani is None:
        fire_lojistik_orani = float(aktif.get("fire_lojistik_orani", varsayilan_fire_ayari))
    else:
        fire_lojistik_orani = float(fire_lojistik_orani)
    if not math.isfinite(fire_lojistik_orani) or fire_lojistik_orani < 0.0 or fire_lojistik_orani > 0.95:
        raise ValueError("fire_lojistik_orani 0 ile 0.95 arasinda olmalidir.")

    if urun_filtresi is None:
        urun_filtresi = str(aktif.get("urun_filtresi") or "").strip()
    else:
        urun_filtresi = str(urun_filtresi).strip()

    if min_kar_marji_yuzde is None:
        min_kar_marji_yuzde = aktif.get("min_kar_marji_yuzde")
    else:
        min_kar_marji_yuzde = float(min_kar_marji_yuzde)

    if satis_csv_yolu is None and aktif.get("satis_csv_yolu") is not None:
        satis_csv_yolu = aktif["satis_csv_yolu"]

    param_aktif = bool(aktif) or acik_param_verildi

    if not HAL_VERI_YOLU.exists():
        raise FileNotFoundError("data/ajan1-hal-cikti.json dosyasi bulunamadi.")

    try:
        with open(HAL_VERI_YOLU, mode="r", encoding="utf-8") as f:
            hal_veri = json.load(f)
    except json.JSONDecodeError as hata:
        red = red_zarfi_olustur(
            "VAL_SCHEMA_ERROR",
            f"JSON ayristirma hatasi: {hata}",
            sorunlu_alanlar=["data/ajan1-hal-cikti.json"],
        )
        _red_yaz(red)
        print(f"RED: {red['hata_kodu']} - {red['red_gerekcesi']}")
        sys.exit(1)

    gecerli, hata_kodu, mesaj, hatali, sorunlu_alanlar = hal_verisini_dogrula(hal_veri)
    if not gecerli:
        red = red_zarfi_olustur(hata_kodu, mesaj, hatali, sorunlu_alanlar=sorunlu_alanlar)
        _red_yaz(red)
        print(f"RED: {red['hata_kodu']} - {red['red_gerekcesi']}")
        sys.exit(1)

    secili_kayitlar = hal_veri["kayitlar"]
    if urun_filtresi:
        tokenler = _filtre_tokenleri(urun_filtresi)
        if tokenler:
            hedef_normlar = {_turkce_norm(t) for t in tokenler}
            eslesen_normlar = set()
            filtrelenmis = []
            for k in hal_veri["kayitlar"]:
                u_norm = _turkce_norm(k["urun"])
                k_norm = _turkce_norm(k["kategori"])
                if u_norm in hedef_normlar or k_norm in hedef_normlar:
                    filtrelenmis.append(k)
                    if u_norm in hedef_normlar:
                        eslesen_normlar.add(u_norm)
                    if k_norm in hedef_normlar:
                        eslesen_normlar.add(k_norm)
            eslesmeyen = [t for t in tokenler if _turkce_norm(t) not in eslesen_normlar]
            if eslesmeyen or not filtrelenmis:
                red = red_zarfi_olustur(
                    "VAL_FILTER_MISMATCH",
                    f"Urun/kategori filtresi pilot veri kapsaminda bulunamadi: {', '.join(eslesmeyen or tokenler)}",
                    {"urun_filtresi": urun_filtresi},
                    sorunlu_alanlar=["urun_filtresi"],
                )
                _red_yaz(red)
                print(f"RED: {red['hata_kodu']} - {red['red_gerekcesi']}")
                sys.exit(1)
            secili_kayitlar = filtrelenmis

    # Issue #78 dinamik marj ayarlari: hedef gun sayisi, tolerans, fire ve nakliye.
    hedef_gun_sayisi = max(1, int(marj_ayarlari.get("hedef_marj_gun_sayisi", 7)))
    minimum_hedef_gun_sayisi = max(1, int(marj_ayarlari.get("minimum_hedef_gun_sayisi", 3)))
    karar_toleransi_yuzde = float(marj_ayarlari.get("karar_toleransi_yuzde", 2.0))
    nakliye_gideri_tl_kg = float(marj_ayarlari.get("nakliye_gideri_tl_kg", 0.0))
    fire_tablosu = _fire_orani_tablosu_yukle()
    hal_by_date, retail_by_date = _tum_piyasa_gecmisi()
    latest_retail_tarih = max(retail_by_date) if retail_by_date else None

    uretim_zamani = simdi_utc()
    sirket_ozet = sirket_gida_ozeti_getir(uretim_zamani, csv_yolu=satis_csv_yolu)
    csv_kaynak = sirket_ozet["kaynak_dosya"]
    urun_analizleri = []
    firsat_kayitlari = []
    hedef_uyarilari = []

    for kayit in secili_kayitlar:
        min_f = float(kayit["piyasa_min_fiyat"])
        max_f = float(kayit["piyasa_max_fiyat"])
        ort_maliyet = round((min_f + max_f) / 2, 2)
        urun = kayit["urun"]
        urun_norm = _turkce_norm(urun)

        if urun_norm in fire_tablosu:
            fire_orani = float(fire_tablosu[urun_norm])
            fire_kaynagi = "data/fire-zayiat-oranlari.json"
        else:
            fire_orani = float(fire_lojistik_orani)
            fire_kaynagi = "config.json:marj_modeli_ayarlari.varsayilan_fire_orani"

        fire_lojistik_maliyet = maliyet_hesapla(
            ort_maliyet, fire_orani, nakliye_gideri_tl_kg
        )

        market_medyani = None
        if latest_retail_tarih is not None:
            fiyatlar = retail_by_date.get(latest_retail_tarih, {}).get(urun_norm)
            if fiyatlar:
                market_medyani = round(float(statistics.median(fiyatlar)), 2)
        if market_medyani is None:
            # Geriye donuk uyumluluk: Ajan 1 kaydi market medyanini tasiyorsa kullanilir.
            ham_market = kayit.get("market_medyani")
            if _bos_mu(ham_market):
                ham_market = kayit.get("perakende_medyan")
            if not _bos_mu(ham_market):
                try:
                    aday_market = float(ham_market)
                except (TypeError, ValueError):
                    aday_market = None
                if aday_market is not None and math.isfinite(aday_market) and aday_market > 0:
                    market_medyani = round(aday_market, 2)

        bugun_marj = None
        gunluk_marjlar = []
        hedef_marj = None
        hedef_veri_gun_sayisi = 0
        hedef_uyari = None
        onerilen_raf = None

        if market_medyani is not None:
            bugun_marj = gunluk_marj_hesapla(fire_lojistik_maliyet, market_medyani)

            gunluk_map = {}
            for tarih in sorted(set(hal_by_date) & set(retail_by_date)):
                hal_fiyat = hal_by_date.get(tarih, {}).get(urun_norm)
                perakende_fiyatlar = retail_by_date.get(tarih, {}).get(urun_norm)
                if hal_fiyat is None or not perakende_fiyatlar:
                    continue
                gun_maliyet = maliyet_hesapla(hal_fiyat, fire_orani, nakliye_gideri_tl_kg)
                gun_market = round(float(statistics.median(perakende_fiyatlar)), 2)
                gun_marj = gunluk_marj_hesapla(gun_maliyet, gun_market)
                if gun_marj is not None:
                    gunluk_map[tarih] = {
                        "tarih": tarih,
                        "maliyet": gun_maliyet,
                        "market_medyani": gun_market,
                        "marj_yuzde": gun_marj,
                    }

            # Bugunun marji her zaman en guncel hal maliyeti ve en guncel market medyani ile hesaplanir.
            if latest_retail_tarih is not None and bugun_marj is not None:
                gunluk_map[latest_retail_tarih] = {
                    "tarih": latest_retail_tarih,
                    "maliyet": fire_lojistik_maliyet,
                    "market_medyani": market_medyani,
                    "marj_yuzde": bugun_marj,
                }

            gunluk_marjlar = [gunluk_map[t] for t in sorted(gunluk_map)]
            secili_gunler = gunluk_marjlar[-hedef_gun_sayisi:]
            hedef_veri_gun_sayisi = len(secili_gunler)
            if secili_gunler:
                hedef_marj = round(
                    float(statistics.median([x["marj_yuzde"] for x in secili_gunler])), 1
                )
            if hedef_veri_gun_sayisi < minimum_hedef_gun_sayisi:
                hedef_uyari = HEDEF_UYARI_TEK_GUN
                hedef_uyarilari.append(
                    {
                        "urun": urun,
                        "uyari": HEDEF_UYARI_TEK_GUN,
                        "hedef_veri_gun_sayisi": hedef_veri_gun_sayisi,
                        "minimum_hedef_gun_sayisi": minimum_hedef_gun_sayisi,
                    }
                )
            if hedef_marj is not None and hedef_marj < 100.0:
                onerilen_raf = round(fire_lojistik_maliyet / (1.0 - hedef_marj / 100.0), 2)

        hedef_saglandi = None
        if min_kar_marji_yuzde is not None:
            hedef_saglandi = (
                bugun_marj is not None and bugun_marj >= float(min_kar_marji_yuzde)
            )

        if bugun_marj is None:
            karar = "Market fiyatı yok"
        elif bugun_marj < 0:
            karar = "Alım Önerilmez"
        elif hedef_saglandi is False:
            karar = (
                f"Hedef Marj Altında (%{bugun_marj:.1f} < %{min_kar_marji_yuzde:g} - "
                "Yeniden Değerlendirme Gerekli)"
            )
        else:
            karar = dinamik_karar_ver(
                bugun_marj, hedef_marj, karar_toleransi_yuzde
            )

        kaynak_bilgisi = f"{kayit.get('kaynak', 'data/ajan1-hal-cikti.json')} + {csv_kaynak}"
        karsilastirma = (
            round(onerilen_raf - sirket_ozet["antalya_magaza_gida_ort_fiyat"], 2)
            if onerilen_raf is not None
            else None
        )
        gercek_kar_tl = (
            round(market_medyani - fire_lojistik_maliyet, 2)
            if market_medyani is not None
            else None
        )

        urun_kaydi = {
            "urun": urun,
            "alt_portfoy": "Yeni Taze Meyve-Sebze (Antalya Hal)",
            "birim": kayit["birim"],
            "veri_tarihi": kayit["veri_tarihi"],
            "kaynak": kaynak_bilgisi,
            "uretim_zamani": uretim_zamani,
            "hal_min_fiyat": min_f,
            "hal_max_fiyat": max_f,
            "hal_ortalama_maliyet": ort_maliyet,
            "fire_orani": round(fire_orani, 4),
            "fire_orani_yuzde": round(fire_orani * 100.0, 1),
            "fire_orani_kaynagi": fire_kaynagi,
            "nakliye_gideri_tl_kg": round(nakliye_gideri_tl_kg, 2),
            "fire_lojistik_dahil_maliyet": fire_lojistik_maliyet,
            "gercek_birim_maliyet": fire_lojistik_maliyet,
            "maliyet": fire_lojistik_maliyet,
            "market_medyani": market_medyani,
            "market_fiyati": market_medyani,
            "perakende_medyan": market_medyani,
            "gercek_kar_tl": gercek_kar_tl,
            "bugun_marj_yuzde": bugun_marj,
            "gercek_net_marj_yuzde": bugun_marj,
            "hedef_marj_yuzde": hedef_marj,
            "hedef_veri_gun_sayisi": hedef_veri_gun_sayisi,
            "hedef_marj_gun_sayisi": hedef_gun_sayisi,
            "minimum_hedef_gun_sayisi": minimum_hedef_gun_sayisi,
            "hedef_uyari": hedef_uyari,
            "gunluk_marjlar": gunluk_marjlar,
            "onerilen_raf_fiyati": onerilen_raf,
            "tahmini_brut_kar_marji_yuzde": bugun_marj,
            "antalya_gida_ort_fiyat_karsilastirma": karsilastirma,
            "tedarik_karari": karar,
            "karar": karar,
            "kar_marji_sinifi": karar,
            "marj_hesap_durumu": "hesaplandi" if market_medyani is not None else MARKET_YOK_METNI,
        }
        if min_kar_marji_yuzde is not None:
            urun_kaydi["hedef_kar_marji_yuzde"] = round(float(min_kar_marji_yuzde), 2)
            urun_kaydi["hedef_marj_saglandi"] = hedef_saglandi

        if bugun_marj is not None:
            firsat_kayitlari.append((bugun_marj, urun, karar))
        urun_analizleri.append(urun_kaydi)

    yuksek_oncelikli_sayisi = sum(
        1 for u in urun_analizleri if u["tedarik_karari"] == "Öncelikli Alım"
    )
    market_yok_sayisi = sum(
        1 for u in urun_analizleri if u["market_medyani"] is None
    )
    onerilen_gecerli = [u["onerilen_raf_fiyati"] for u in urun_analizleri if u["onerilen_raf_fiyati"] is not None]
    ortalama_onerilen = (
        round(sum(onerilen_gecerli) / len(onerilen_gecerli), 2)
        if onerilen_gecerli
        else None
    )

    sonuc = {
        "mesaj_tipi": "analiz_sonucu",
        "uretim_zamani": uretim_zamani,
        "ureten_ajan": "ajan-2",
        "hedef_ajan": "ajan-3",
        "arac_izi": {
            "arac": ARAC_ADI,
            "calistirma_komutu": "python src/ajan2_analiz.py",
            "uygulanan_beceriler": ["ajan2-alma", "ajan2-isleme", "ajan2-teslim"],
            "girdi_dosyalari": [
                "data/ajan1-hal-cikti.json",
                "data/ajan1-perakende-cikti.json",
                "data/fire-zayiat-oranlari.json",
                "config.json",
                csv_kaynak,
            ],
            "birlestirme_kurali": "Sirket sentetik verisinde taze meyve-sebze SKU'su bulunmadigindan kategori == 'Gıda' ve Antalya magaza bolgesi uzerinden fizibilite ve kar marji birlestirmesi yapilmistir. Marj modeli urun bazli fire, guncel market medyani ve son gunluk marjlarin medyanindan dinamik olarak hesaplanir.",
            "marj_modeli_ayarlari": {
                "hedef_marj_gun_sayisi": hedef_gun_sayisi,
                "minimum_hedef_gun_sayisi": minimum_hedef_gun_sayisi,
                "karar_toleransi_yuzde": karar_toleransi_yuzde,
                "varsayilan_fire_orani": round(varsayilan_fire_ayari, 4),
                "nakliye_gideri_tl_kg": round(nakliye_gideri_tl_kg, 2),
            },
        },
        "sirket_gida_portfoy_ozeti": sirket_ozet,
        "ozet_metrikler": {
            "kaynak": f"data/ajan1-hal-cikti.json + data/ajan1-perakende-cikti.json + {csv_kaynak}",
            "uretim_zamani": uretim_zamani,
            "analiz_edilen_urun_sayisi": len(urun_analizleri),
            "yuksek_oncelikli_urun_sayisi": yuksek_oncelikli_sayisi,
            "market_fiyati_olmayan_urun_sayisi": market_yok_sayisi,
            "tek_gun_uyarisi_olan_urun_sayisi": len(hedef_uyarilari),
            "ortalama_hal_maliyeti": round(
                sum(u["hal_ortalama_maliyet"] for u in urun_analizleri) / len(urun_analizleri), 2
            ),
            "ortalama_onerilen_raf_fiyati": ortalama_onerilen,
            "hedef_uyarilari": hedef_uyarilari,
        },
        "urun_bazli_analizler": urun_analizleri,
    }

    if param_aktif:
        sonuc["uygulanan_parametreler"] = {
            "urun_filtresi": urun_filtresi,
            "fire_lojistik_orani": round(fire_lojistik_orani, 4),
            "fire_lojistik_yuzde": round(fire_lojistik_orani * 100.0, 2),
            "min_kar_marji_yuzde": round(float(min_kar_marji_yuzde), 2) if min_kar_marji_yuzde is not None else None,
            "satis_csv": csv_kaynak,
            "hedef_marj_gun_sayisi": hedef_gun_sayisi,
            "minimum_hedef_gun_sayisi": minimum_hedef_gun_sayisi,
            "karar_toleransi_yuzde": karar_toleransi_yuzde,
            "nakliye_gideri_tl_kg": round(nakliye_gideri_tl_kg, 2),
        }

    # Gercek perakende verisi bulunan urunler icin bugunku marj siralamasi.
    if firsat_kayitlari:
        sirali = sorted(firsat_kayitlari, key=lambda x: (-x[0], x[1]))
        sonuc["firsat_siralamasi"] = [
            {
                "sira": i,
                "urun": urun,
                "gercek_net_marj_yuzde": marj,
                "bugun_marj_yuzde": marj,
                "kar_marji_sinifi": sinif,
                "tedarik_karari": sinif,
            }
            for i, (marj, urun, sinif) in enumerate(sirali, start=1)
        ]
        sinif_sayilari = {}
        for _, _, sinif in firsat_kayitlari:
            sinif_sayilari[sinif] = sinif_sayilari.get(sinif, 0) + 1
        sonuc["ozet_metrikler"].update(
            {
                "gercek_marj_hesaplanan_urun_sayisi": len(firsat_kayitlari),
                "ortalama_gercek_net_marj_yuzde": round(
                    sum(x[0] for x in firsat_kayitlari) / len(firsat_kayitlari), 1
                ),
                "kar_marji_siniflandirmasi": sinif_sayilari,
            }
        )

    with open(ANALIZ_CIKTI_YOLU, mode="w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=2)

    # Kalite kapisinin red kaniti: 3 gunden eski tarihli bozuk ornek
    bozuk_ornek = {
        "mesaj_tipi": "piyasa_verisi",
        "kayitlar": [
            {
                "urun": "Domates",
                "kategori": "Gıda",
                "piyasa_min_fiyat": 25.0,
                "piyasa_max_fiyat": 50.0,
                "birim": "TL/kg",
                "veri_tarihi": "2026-11-20",
            }
        ],
    }
    _, red_kodu, red_mesaji, red_kayit, red_alanlar = hal_verisini_dogrula(bozuk_ornek)
    red_kanit = red_zarfi_olustur(
        red_kodu,
        red_mesaji,
        red_kayit,
        sorunlu_alanlar=red_alanlar,
    )
    _red_yaz(red_kanit)

    print("Ajan 2 analiz ve red testi ciktilari basariyla uretildi.")
    print("  - data/ajan2-analiz-cikti.json")
    print(f"  - data/ajan2-red-cikti.json ({red_kodu})")

if __name__ == "__main__":
    calistir()

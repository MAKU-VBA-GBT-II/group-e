from urun_marj_modeli import urun_hedef_marj_bilgisi
"""Ajan 2 — Veri alma, kalite doğrulama, birleştirme ve finansal fizibilite analizi.

Girdi:
- data/ajan1-hal-cikti.json          (Ajan 1 canlı piyasa verisi)
- data/perakende-satislari-g2.csv    (şirketin sentetik G2 satış verisi)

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
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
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

# Gercek perakende marji hesabi icin varsayilan parametreler.
def _config_marj_ayarlari_yukle() -> dict:
    cfg_yolu = Path(__file__).resolve().parent.parent / "config.json"
    if cfg_yolu.exists():
        try:
            veri = json.loads(cfg_yolu.read_text(encoding="utf-8"))
            if isinstance(veri, dict):
                return veri.get("marj_modeli_ayarlari", {}) or {}
        except Exception:
            pass
    return {}

_MARJ_AYARLARI = _config_marj_ayarlari_yukle()
VARSAYILAN_FIRE_LOJISTIK_ORANI = float(_MARJ_AYARLARI.get("varsayilan_fire_orani", 0.0))
VARSAYILAN_YUKSEK_MARJ_ESIGI = 25.0
VARSAYILAN_ORTA_MARJ_ESIGI = 10.0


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

    ham_fire = veri.get("fire_lojistik_orani", VARSAYILAN_FIRE_LOJISTIK_ORANI)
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


def gercek_kar_marji_hesapla(
    hal_ortalama_maliyet,
    perakende_medyan,
    fire_lojistik_orani=VARSAYILAN_FIRE_LOJISTIK_ORANI,
):
    """Gercek perakende medyan fiyatina gore net kar marjini hesaplar.

    Formul (Issue #62):
      gercek_birim_maliyet = hal_ort * (1 + fire_lojistik_orani)
      gercek_kar_tl        = perakende_medyan - gercek_birim_maliyet
      gercek_net_marj      = (gercek_kar_tl / perakende_medyan) * 100
    """
    hal_ortalama_maliyet = float(hal_ortalama_maliyet)
    perakende_medyan = float(perakende_medyan)
    fire_lojistik_orani = float(fire_lojistik_orani)
    if perakende_medyan <= 0:
        raise ValueError("perakende_medyan pozitif olmalidir.")
    if fire_lojistik_orani < 0:
        raise ValueError("fire_lojistik_orani negatif olamaz.")

    gercek_birim_maliyet = round(hal_ortalama_maliyet * (1.0 + fire_lojistik_orani), 2)
    gercek_kar_tl = round(perakende_medyan - gercek_birim_maliyet, 2)
    gercek_net_marj_yuzde = round((gercek_kar_tl / perakende_medyan) * 100.0, 1)
    return {
        "gercek_birim_maliyet": gercek_birim_maliyet,
        "gercek_kar_tl": gercek_kar_tl,
        "gercek_net_marj_yuzde": gercek_net_marj_yuzde,
    }


def kar_marji_siniflandir(
    gercek_net_marj_yuzde,
    yuksek_esik=VARSAYILAN_YUKSEK_MARJ_ESIGI,
    orta_esik=VARSAYILAN_ORTA_MARJ_ESIGI,
):
    """Net kar marjini Issue #62'deki uc firsat sinifina ayirir."""
    yuksek_esik = float(yuksek_esik)
    orta_esik = float(orta_esik)
    if yuksek_esik < orta_esik:
        raise ValueError("yuksek_esik, orta_esik degerinden kucuk olamaz.")
    marj = float(gercek_net_marj_yuzde)
    if marj >= yuksek_esik:
        return "Yüksek Kâr Fırsatı"
    if marj >= orta_esik:
        return "Orta Marj"
    return "Düşük / Negatif Marj (Riskli)"


def gercek_marj_alanlari_olustur(
    kayit,
    hal_ortalama_maliyet,
    fire_lojistik_orani=VARSAYILAN_FIRE_LOJISTIK_ORANI,
    yuksek_esik=VARSAYILAN_YUKSEK_MARJ_ESIGI,
    orta_esik=VARSAYILAN_ORTA_MARJ_ESIGI,
):
    """Ajan 1 kaydinda perakende_medyan varsa gercek marj alanlarini dondurur.

    Perakende verisi yoksa None dondurur; mevcut Ajan 2/Ajan 3 sozlesmesi
    degismeden korunur (geriye donuk uyumlu ek alanlar).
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
    )
    alanlar = {
        "perakende_medyan": round(perakende_medyan, 2),
        "gercek_birim_maliyet": hesap["gercek_birim_maliyet"],
        "gercek_kar_tl": hesap["gercek_kar_tl"],
        "gercek_net_marj_yuzde": hesap["gercek_net_marj_yuzde"],
        "kar_marji_sinifi": kar_marji_siniflandir(
            hesap["gercek_net_marj_yuzde"], yuksek_esik, orta_esik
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
    acik_param_verildi = any(
        v is not None
        for v in (fire_lojistik_orani, urun_filtresi, min_kar_marji_yuzde, satis_csv_yolu)
    )
    aktif = aktif_parametreleri_yukle() or {}
    if fire_lojistik_orani is None:
        fire_lojistik_orani = float(aktif.get("fire_lojistik_orani", VARSAYILAN_FIRE_LOJISTIK_ORANI))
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

    uretim_zamani = simdi_utc()
    sirket_ozet = sirket_gida_ozeti_getir(uretim_zamani, csv_yolu=satis_csv_yolu)
    csv_kaynak = sirket_ozet["kaynak_dosya"]
    urun_analizleri = []
    firsat_kayitlari = []

    for kayit in secili_kayitlar:
        min_f = float(kayit["piyasa_min_fiyat"])
        max_f = float(kayit["piyasa_max_fiyat"])
        ort_maliyet = round((min_f + max_f) / 2, 2)
        fire_lojistik_maliyet = round(ort_maliyet * (1.0 + fire_lojistik_orani), 2)
        hedef_oran, _, _ = urun_hedef_marj_bilgisi(kayit["urun"])
        onerilen_raf = round(fire_lojistik_maliyet / (1.0 - hedef_oran), 2)
        kar_marji = round(((onerilen_raf - fire_lojistik_maliyet) / onerilen_raf) * 100, 1)

        hedef_saglandi = None
        if min_kar_marji_yuzde is not None:
            hedef_saglandi = kar_marji >= min_kar_marji_yuzde
        if hedef_saglandi is False:
            karar = f"Hedef Marj Altında (%{kar_marji:.1f} < %{min_kar_marji_yuzde:g} - Yeniden Değerlendirme Gerekli)"
        elif ort_maliyet <= 45.0:
            karar = "Yüksek Öncelikli Alım (Antalya Mağaza Taze Reyon)"
        else:
            karar = "Kontrollü Alım (Yüksek Birim Maliyet - Günlük Fire Takibi Gerekli)"

        kaynak_bilgisi = f"{kayit.get('kaynak', 'data/ajan1-hal-cikti.json')} + {csv_kaynak}"

        urun_kaydi = {
            "urun": kayit["urun"],
            "alt_portfoy": "Yeni Taze Meyve-Sebze (Antalya Hal)",
            "birim": kayit["birim"],
            "veri_tarihi": kayit["veri_tarihi"],
            "kaynak": kaynak_bilgisi,
            "uretim_zamani": uretim_zamani,
            "hal_min_fiyat": min_f,
            "hal_max_fiyat": max_f,
            "hal_ortalama_maliyet": ort_maliyet,
            "fire_lojistik_dahil_maliyet": fire_lojistik_maliyet,
            "onerilen_raf_fiyati": onerilen_raf,
            "tahmini_brut_kar_marji_yuzde": kar_marji,
            "antalya_gida_ort_fiyat_karsilastirma": round(
                onerilen_raf - sirket_ozet["antalya_magaza_gida_ort_fiyat"], 2
            ),
            "tedarik_karari": karar,
        }
        if min_kar_marji_yuzde is not None:
            urun_kaydi["hedef_kar_marji_yuzde"] = round(min_kar_marji_yuzde, 2)
            urun_kaydi["hedef_marj_saglandi"] = hedef_saglandi

        orta_esik = VARSAYILAN_ORTA_MARJ_ESIGI if min_kar_marji_yuzde is None else min_kar_marji_yuzde
        yuksek_esik = max(VARSAYILAN_YUKSEK_MARJ_ESIGI, orta_esik)
        gercek_alanlar = gercek_marj_alanlari_olustur(
            kayit, ort_maliyet, fire_lojistik_orani, yuksek_esik=yuksek_esik, orta_esik=orta_esik
        )
        if gercek_alanlar:
            urun_kaydi.update(gercek_alanlar)
            firsat_kayitlari.append(
                (
                    gercek_alanlar["gercek_net_marj_yuzde"],
                    kayit["urun"],
                    gercek_alanlar["kar_marji_sinifi"],
                )
            )
        urun_analizleri.append(urun_kaydi)

    yuksek_oncelikli_sayisi = sum(
        1 for u in urun_analizleri if u["tedarik_karari"].startswith("Yüksek Öncelikli")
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
                csv_kaynak,
            ],
            "birlestirme_kurali": "Sirket sentetik verisinde taze meyve-sebze SKU'su bulunmadigindan kategori == 'Gıda' ve Antalya magaza bolgesi uzerinden fizibilite ve kar marji birlestirmesi yapilmistir.",
        },
        "sirket_gida_portfoy_ozeti": sirket_ozet,
        "ozet_metrikler": {
            "kaynak": f"data/ajan1-hal-cikti.json + {csv_kaynak}",
            "uretim_zamani": uretim_zamani,
            "analiz_edilen_urun_sayisi": len(urun_analizleri),
            "yuksek_oncelikli_urun_sayisi": yuksek_oncelikli_sayisi,
            "ortalama_hal_maliyeti": round(
                sum(u["hal_ortalama_maliyet"] for u in urun_analizleri) / len(urun_analizleri), 2
            ),
            "ortalama_onerilen_raf_fiyati": round(
                sum(u["onerilen_raf_fiyati"] for u in urun_analizleri) / len(urun_analizleri), 2
            ),
        },
        "urun_bazli_analizler": urun_analizleri,
    }

    if param_aktif:
        sonuc["uygulanan_parametreler"] = {
            "urun_filtresi": urun_filtresi,
            "fire_lojistik_orani": round(fire_lojistik_orani, 4),
            "fire_lojistik_yuzde": round(fire_lojistik_orani * 100.0, 2),
            "min_kar_marji_yuzde": round(min_kar_marji_yuzde, 2) if min_kar_marji_yuzde is not None else None,
            "satis_csv": csv_kaynak,
        }

    # Gercek perakende verisi bulunan urunler icin firsat siralamasi (Issue #62).
    if firsat_kayitlari:
        sirali = sorted(firsat_kayitlari, key=lambda x: (-x[0], x[1]))
        sonuc["firsat_siralamasi"] = [
            {
                "sira": i,
                "urun": urun,
                "gercek_net_marj_yuzde": marj,
                "kar_marji_sinifi": sinif,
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

    # Kalite kapısının red kanıtı: 3 günden eski tarihli bozuk örnek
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

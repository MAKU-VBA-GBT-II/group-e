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
import os
from datetime import datetime, timezone

HAL_VERI_YOLU = "data/ajan1-hal-cikti.json"
SIRKET_CSV_YOLU = "data/perakende-satislari-g2.csv"
ANALIZ_CIKTI_YOLU = "data/ajan2-analiz-cikti.json"
RED_CIKTI_YOLU = "data/ajan2-red-cikti.json"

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


def simdi_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def red_zarfi_olustur(hata_kodu, gerekce, hatali_kayit=None, sorunlu_alanlar=None):
    """docs/mesaj-bicimi.md red zarfı + Ajan 2'ye özgü hata kodu alanları."""
    return {
        "mesaj_tipi": "hata_bildirimi",
        "uretim_zamani": simdi_utc(),
        "ureten_ajan": "ajan-2",
        "hedef_ajan": "ajan-1",
        "durum": "REDDEDILDI",
        "hata_kodu": hata_kodu,
        "red_gerekcesi": gerekce,
        # Ortak sözleşmedeki alan adlarıyla uyumluluk
        "gerekce": gerekce,
        "sorunlu_alanlar": sorunlu_alanlar or [],
        "hatali_ornek": hatali_kayit or {},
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
        )

    kayitlar = veri.get("kayitlar", [])
    if not isinstance(kayitlar, list) or not kayitlar:
        return (
            False,
            "VAL_SCHEMA_ERROR",
            "Bos veya gecersiz kayit listesi: en az 1 piyasa kaydi gerekli.",
            None,
        )

    ref_tarih = datetime.strptime(referans_tarih_str, "%Y-%m-%d").date()

    for kayit in kayitlar:
        if not isinstance(kayit, dict):
            return (
                False,
                "VAL_SCHEMA_ERROR",
                "Kayit nesnesi sozluk (object) olmalidir.",
                None,
            )

        for alan in ZORUNLU_ALANLAR:
            if alan not in kayit or _bos_mu(kayit[alan]):
                return (
                    False,
                    "VAL_MISSING_FIELD",
                    f"Eksik veya bos zorunlu alan: '{alan}'",
                    kayit,
                )

        if str(kayit["kategori"]).strip() != "Gıda":
            return (
                False,
                "VAL_MISSING_FIELD",
                f"Kategori kapsam disi: '{kayit['kategori']}' yerine 'Gıda' bekleniyor.",
                kayit,
            )

        if str(kayit["birim"]).strip() != "TL/kg":
            return (
                False,
                "VAL_UNIT_MISMATCH",
                f"Birim uyusmazligi: '{kayit['birim']}' yerine 'TL/kg' bekleniyor.",
                kayit,
            )

        if not _sayi_mi(kayit["piyasa_min_fiyat"]) or not _sayi_mi(kayit["piyasa_max_fiyat"]):
            return (
                False,
                "VAL_SCHEMA_ERROR",
                "Fiyat alanlari sayisal degere donusturulemedi.",
                kayit,
            )

        min_f = float(kayit["piyasa_min_fiyat"])
        max_f = float(kayit["piyasa_max_fiyat"])
        if min_f <= 0 or max_f <= 0 or max_f < min_f:
            return (
                False,
                "VAL_SCHEMA_ERROR",
                f"Gecersiz fiyat araligi: min={min_f}, max={max_f}",
                kayit,
            )

        try:
            veri_tarihi = datetime.strptime(str(kayit["veri_tarihi"]), "%Y-%m-%d").date()
        except ValueError:
            return (
                False,
                "VAL_SCHEMA_ERROR",
                f"Gecersiz tarih bicimi: '{kayit['veri_tarihi']}' (YYYY-MM-DD bekleniyor).",
                kayit,
            )

        gun_farki = (ref_tarih - veri_tarihi).days
        if gun_farki > 3:
            return (
                False,
                "VAL_STALE_DATA",
                f"Bayat veri: {kayit['veri_tarihi']} tarihli kayit 3 gunluk tazelik sinirini asiyor ({gun_farki} gun).",
                kayit,
            )
        if gun_farki < 0:
            return (
                False,
                "VAL_SCHEMA_ERROR",
                f"Gelecek tarihli kayit: {kayit['veri_tarihi']} referans tarihinden ({referans_tarih_str}) sonra.",
                kayit,
            )

    return True, "OK", "Dogrulama basarili.", None


def sirket_gida_ozeti_getir():
    if not os.path.exists(SIRKET_CSV_YOLU):
        raise FileNotFoundError(f"{SIRKET_CSV_YOLU} dosyasi bulunamadi.")
    if os.path.getsize(SIRKET_CSV_YOLU) == 0:
        raise ValueError(f"{SIRKET_CSV_YOLU} dosyasi bos.")

    with open(SIRKET_CSV_YOLU, mode="r", encoding="utf-8-sig", newline="") as f:
        ilk_satir = f.readline()
        ayirac = "\t" if "\t" in ilk_satir else ","
        f.seek(0)

        okuyucu = csv.DictReader(f, delimiter=ayirac)
        eksik_sutunlar = [s for s in SIRKET_ZORUNLU_SUTUNLAR if s not in (okuyucu.fieldnames or [])]
        if eksik_sutunlar:
            raise ValueError(
                f"{SIRKET_CSV_YOLU} basligi eksik sutunlar iceriyor: {', '.join(eksik_sutunlar)}"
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
                        f"{SIRKET_CSV_YOLU} satir {satir_no}: sayisal alan hatasi ({hata})"
                    ) from hata
                gida_kayitlari.append((fiyat, tutar, adet))
                if (satir.get("magaza") or "").strip() == "Antalya":
                    antalya_gida_kayitlari.append((fiyat, tutar, adet))
            elif kat:
                kapsam_disi.add(kat)

    if not gida_kayitlari:
        raise ValueError(f"{SIRKET_CSV_YOLU} icinde kategori == 'Gıda' olan kayit bulunamadi.")
    if not antalya_gida_kayitlari:
        raise ValueError(f"{SIRKET_CSV_YOLU} icinde Antalya magazasina ait Gıda kaydi bulunamadi.")

    genel_ort_fiyat = round(sum(x[0] for x in gida_kayitlari) / len(gida_kayitlari), 2)
    genel_toplam_ciro = round(sum(x[1] for x in gida_kayitlari), 2)
    genel_toplam_adet = sum(x[2] for x in gida_kayitlari)

    antalya_ort_fiyat = round(
        sum(x[0] for x in antalya_gida_kayitlari) / len(antalya_gida_kayitlari), 2
    )
    antalya_toplam_ciro = round(sum(x[1] for x in antalya_gida_kayitlari), 2)
    antalya_toplam_adet = sum(x[2] for x in antalya_gida_kayitlari)

    return {
        "kaynak_dosya": SIRKET_CSV_YOLU,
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


def calistir():
    if not os.path.exists(HAL_VERI_YOLU):
        raise FileNotFoundError(f"{HAL_VERI_YOLU} dosyasi bulunamadi.")

    try:
        with open(HAL_VERI_YOLU, mode="r", encoding="utf-8") as f:
            hal_veri = json.load(f)
    except json.JSONDecodeError as hata:
        red = red_zarfi_olustur("VAL_SCHEMA_ERROR", f"JSON ayristirma hatasi: {hata}")
        _red_yaz(red)
        print(f"RED: {red['hata_kodu']} - {red['red_gerekcesi']}")
        return

    gecerli, hata_kodu, mesaj, hatali = hal_verisini_dogrula(hal_veri)
    if not gecerli:
        red = red_zarfi_olustur(hata_kodu, mesaj, hatali)
        _red_yaz(red)
        print(f"RED: {red['hata_kodu']} - {red['red_gerekcesi']}")
        return

    sirket_ozet = sirket_gida_ozeti_getir()
    urun_analizleri = []

    for kayit in hal_veri["kayitlar"]:
        min_f = float(kayit["piyasa_min_fiyat"])
        max_f = float(kayit["piyasa_max_fiyat"])
        ort_maliyet = round((min_f + max_f) / 2, 2)
        fire_lojistik_maliyet = round(ort_maliyet * 1.15, 2)
        onerilen_raf = round(fire_lojistik_maliyet * 1.25, 2)
        kar_marji = round(((onerilen_raf - ort_maliyet) / onerilen_raf) * 100, 1)

        if ort_maliyet <= 45.0:
            karar = "Yüksek Öncelikli Alım (Antalya Mağaza Taze Reyon)"
        else:
            karar = "Kontrollü Alım (Yüksek Birim Maliyet - Günlük Fire Takibi Gerekli)"

        urun_analizleri.append(
            {
                "urun": kayit["urun"],
                "alt_portfoy": "Yeni Taze Meyve-Sebze (Antalya Hal)",
                "birim": kayit["birim"],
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
        )

    yuksek_oncelikli_sayisi = sum(
        1 for u in urun_analizleri if u["tedarik_karari"].startswith("Yüksek Öncelikli")
    )

    sonuc = {
        "mesaj_tipi": "analiz_sonucu",
        "uretim_zamani": simdi_utc(),
        "ureten_ajan": "ajan-2",
        "hedef_ajan": "ajan-3",
        "arac_izi": {
            "arac": ARAC_ADI,
            "calistirma_komutu": "python src/ajan2_analiz.py",
            "uygulanan_beceriler": ["ajan2-alma", "ajan2-isleme", "ajan2-teslim"],
            "girdi_dosyalari": [HAL_VERI_YOLU, SIRKET_CSV_YOLU],
            "birlestirme_kurali": "Sirket sentetik verisinde taze meyve-sebze SKU'su bulunmadigindan kategori == 'Gıda' ve Antalya magaza bolgesi uzerinden fizibilite ve kar marji birlestirmesi yapilmistir.",
        },
        "sirket_gida_portfoy_ozeti": sirket_ozet,
        "ozet_metrikler": {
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
    _, red_kodu, red_mesaji, red_kayit = hal_verisini_dogrula(bozuk_ornek)
    red_kanit = red_zarfi_olustur(
        red_kodu,
        red_mesaji,
        red_kayit,
        sorunlu_alanlar=["kayitlar[0].veri_tarihi"],
    )
    _red_yaz(red_kanit)

    print("Ajan 2 analiz ve red testi ciktilari basariyla uretildi.")
    print(f"  - {ANALIZ_CIKTI_YOLU}")
    print(f"  - {RED_CIKTI_YOLU} ({red_kodu})")


if __name__ == "__main__":
    calistir()


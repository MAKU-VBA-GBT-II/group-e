import json
import math
from pathlib import Path
from datetime import date, datetime

from ajan1_hal import URUNLER as HAL_URUNLER

ROOT = Path(__file__).resolve().parent.parent
DOSYA = ROOT / "data/ajan1-hal-cikti.json"
URUNLER = set(HAL_URUNLER)

ALANLAR = {
    "urun", "kategori", "piyasa_min_fiyat",
    "piyasa_max_fiyat", "birim", "veri_tarihi",
    "kaynak", "uretim_zamani"
}


def kontrol(kosul, mesaj):
    if not kosul:
        raise ValueError(mesaj)


def zaman_kontrol(deger):
    datetime.strptime(deger, "%Y-%m-%dT%H:%M:%SZ")


def sayi_mi(deger):
    return type(deger) in (int, float) and math.isfinite(deger)


def dogrula():
    with open(DOSYA, encoding="utf-8-sig") as f:
        veri = json.load(f)

    kontrol(veri["mesaj_tipi"] == "piyasa_verisi",
            "Mesaj tipi hatali")
    kontrol(veri["ureten_ajan"] == "ajan-1",
            "Ajan adi hatali")
    kontrol(isinstance(veri["arac_izi"], dict),
            "Arac izi hatali")
    kontrol(veri.get("sepet_hedefi") == len(URUNLER),
            "Sepet hedefi hatali")

    zaman_kontrol(veri["uretim_zamani"])

    kayitlar = veri["kayitlar"]
    kontrol(isinstance(kayitlar, list),
            "Kayitlar liste olmali")
    kontrol(len(kayitlar) == len(URUNLER),
            "Kayit sayisi hatali")

    urun_adlari = [k.get("urun") for k in kayitlar]
    kontrol(len(set(urun_adlari)) == len(urun_adlari),
            "Tekrarlanan urun kaydi var")
    kontrol(set(urun_adlari) == URUNLER,
            "Urun listesi hatali")

    for k in kayitlar:
        kontrol(ALANLAR.issubset(k),
                "Zorunlu alan eksik")

        minimum = k["piyasa_min_fiyat"]
        maksimum = k["piyasa_max_fiyat"]

        kontrol(sayi_mi(minimum) and sayi_mi(maksimum),
                "Fiyat sayisal olmali")
        kontrol(0 < minimum <= maksimum,
                "Fiyat araligi hatali")
        kontrol(k["birim"] == "TL/kg",
                "Olcu birimi hatali")
        kontrol(k["kategori"] == "Gıda",
                "Kategori hatali")

        tarih = date.fromisoformat(k["veri_tarihi"])
        fark = (date.today() - tarih).days

        kontrol(0 <= fark <= 3,
                "Veri eski veya ileri tarihli")
        kontrol(k["kaynak"].startswith("https://"),
                "Kaynak adresi hatali")

        zaman_kontrol(k["uretim_zamani"])
        print("URUN KAYDI - GECTI")

    print(f"BASARILI: {len(kayitlar)}/{len(URUNLER)} urun dogrulandi.")
    print("JSON, Ajan 2 icin yapisal olarak uygun.")


if __name__ == "__main__":
    try:
        dogrula()
    except Exception as hata:
        raise SystemExit(f"RED: {hata}")

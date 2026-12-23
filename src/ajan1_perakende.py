"""Ajan 1: marketfiyati.org.tr canli API'den fiyat toplama ve TL/kg normalizasyonu.

Oncelikle resmi Market Fiyati REST API'sinden (BİM, A101, ŞOK, Migros, Tarim Kredi)
canli meyve-sebze fiyatlari cekilir. Canli erisim olmazsa fail-closed davranip
CSV fallback'e duser.
"""
from __future__ import annotations

import csv
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_YOLU = ROOT / "data" / "perakende-ornek.csv"
CIKTI_YOLU = ROOT / "data" / "ajan1-perakende-cikti.json"
AJAN = "RetailE-Egitim-Ajan1"

# Varsayilan konum (Burdur/Isparta bolgesi; degistirilebilir)
DEFAULT_LAT = 37.7624
DEFAULT_LON = 30.5843
DEFAULT_DISTANCE_KM = 10

API_NEAREST = "https://api.marketfiyati.org.tr/api/v2/nearest"
API_SEARCH_CAT = "https://api.marketfiyati.org.tr/api/v3/searchByCategories"
API_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Content-Type": "application/json",
    "Origin": "https://marketfiyati.org.tr",
    "Referer": "https://marketfiyati.org.tr/",
}

URUN_ESLESTIRME = {
    "Biber (Sivri)": ("sivri biber",),
    "Biber (Dolma)": ("dolma biber", "dolmalik biber", "dolmalık biber"),
    "Biber (Kapya)": ("kapya biber",),
    "Biber (Çarliston)": ("çarliston biber", "carliston biber"),
    "Brokoli": ("brokoli",),
    "Çilek": ("çilek", "cilek"),
    "Domates": ("domates", "domates kg", "domates yerli", "salkım domates", "salkim domates"),
    "Havuç": ("havuç", "havuc"),
    "Ispanak": ("ıspanak", "ispanak"),
    "Kabak (Bal)": ("kabak bal", "bal kabak", "bal kabağı", "balkabağı"),
    "Kabak (Sakız)": ("sakız kabak", "sakiz kabak", "kabak sakız", "kabak sakiz", "kabak"),
    "Karnabahar": ("karnabahar",),
    "Lahana (Beyaz)": ("beyaz lahana", "lahana beyaz"),
    "Limon": ("limon", "limon kg", "limon lamas"),
    "Mandalina": ("mandalina", "mandalina satsuma"),
    "Muz (Yerli)": ("yerli muz", "muz"),
    "Patates": ("patates", "patates kg"),
    "Patlıcan (Kemer)": ("patlıcan kemer", "kemer patlıcan", "patlican kemer", "patlıcan"),
    "Salatalık": ("salatalık", "hıyar", "hiyar", "çengelkoy salatalık", "çengelköy salatalık", "salatalik sera", "salatalik"),
    "Soğan (Kuru)": ("soğan", "sogan", "kuru soğan", "kuru sogan", "sogan kg"),
}

MARKET_ADLARI = {
    "bim": "BİM",
    "a101": "A101",
    "sok": "ŞOK",
    "migros": "Migros",
    "tarim_kredi": "Tarım Kredi",
    "carrefour": "CarrefourSA",
}


def _norm(metin: str) -> str:
    return re.sub(r"\s+", " ", (metin or "").strip().casefold())


def urun_eslestir(kaynak_adi: str) -> str | None:
    """Tam eslesme veya urun basliginin basinda/iceriginde gecen standart urunu bulur."""
    ad = _norm(kaynak_adi)
    # Kurutulmus/konserve/salca gibi islenmis urunleri ele
    yasak = ("kurutulmu?", "kurutulmus", "konserve", "sal?a", "salca", "tur?u", "tursu", "sos", "suyu", "shot", "kurusu", "dondurulmu?", "dondurulmus")
    if "kuru" in ad and "so?an" not in ad and "sogan" not in ad:
        return None
    if any(k in ad for k in yasak):
        return None
    for standart, varyantlar in URUN_ESLESTIRME.items():
        if ad in {_norm(v) for v in varyantlar}:
            return standart
    # "Domates Kg", "Patates 1 Kg" gibi basliklar icin gevsek eslestirme
    temiz = re.sub(r"\b(\d+(?:[.,]\d+)?\s*(?:kg|gr|g|gram|adet|paket|file|tabak|bağ|bag))\b", "", ad)
    temiz = re.sub(r"\s+", " ", temiz).strip(" -")
    for standart, varyantlar in URUN_ESLESTIRME.items():
        if temiz in {_norm(v) for v in varyantlar}:
            return standart
    for standart, varyantlar in URUN_ESLESTIRME.items():
        for v in varyantlar:
            vn = _norm(v)
            if re.search(rf"\b{re.escape(vn)}\b", temiz):
                return standart
    return None


def tl_kg_hesapla(fiyat_tl: float, miktar: float, birim: str) -> float:
    if fiyat_tl <= 0 or miktar <= 0:
        raise ValueError("Fiyat ve miktar sifirdan buyuk olmali.")
    birim = _norm(birim)
    if birim in {"kg", "kilogram"}:
        kg = miktar
    elif birim in {"g", "gr", "gram"}:
        kg = miktar / 1000
    else:
        raise ValueError(f"Agirlik birimi desteklenmiyor: {birim}")
    return round(fiyat_tl / kg, 4)


def _api_post(url: str, payload: dict, timeout: int = 15) -> dict | list:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=API_HEADERS,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def marketfiyati_canli_topla(
    lat: float = DEFAULT_LAT,
    lon: float = DEFAULT_LON,
    distance: int = DEFAULT_DISTANCE_KM,
    max_sayfa: int = 6,
    sayfa_boyutu: int = 24,
) -> tuple[list[dict], dict]:
    """marketfiyati.org.tr API uzerinden canli Meyve ve Sebze fiyatlarini toplar."""
    tarih = datetime.now(timezone.utc).date().isoformat()
    durumlar: dict = {}
    kayitlar: list[dict] = []

    try:
        nearest = _api_post(API_NEAREST, {"latitude": lat, "longitude": lon, "distance": distance})
        depots = [d["id"] for d in nearest[:50] if "id" in d]
        if not depots:
            durumlar["Market Fiyatı API"] = {
                "url": API_NEAREST,
                "durum": "DEPOT_BULUNAMADI",
                "toplama": "ATLANDI",
            }
            return [], durumlar
    except Exception as hata:
        durumlar["Market Fiyatı API"] = {
            "url": API_NEAREST,
            "durum": f"ERISIM_HATASI_{type(hata).__name__}",
            "toplama": "ATLANDI",
        }
        return [], durumlar

    toplam_bulunan = None
    for sayfa in range(max_sayfa):
        payload = {
            "pages": sayfa,
            "size": sayfa_boyutu,
            "menu_category": ["Meyve ve Sebze"],
            "latitude": lat,
            "longitude": lon,
            "distance": distance,
            "depots": depots,
        }
        try:
            veri = _api_post(API_SEARCH_CAT, payload)
        except Exception as hata:
            durumlar["Market Fiyatı API"] = {
                "url": API_SEARCH_CAT,
                "durum": f"ERISIM_HATASI_SAYFA_{sayfa}_{type(hata).__name__}",
                "toplanan_kayit": len(kayitlar),
            }
            break

        if toplam_bulunan is None:
            toplam_bulunan = veri.get("numberOfFound", 0)
        urunler = veri.get("content") or []
        if not urunler:
            break

        for u in urunler:
            baslik = (u.get("title") or "").strip()
            urun = urun_eslestir(baslik)
            if not urun:
                continue
            for info in u.get("productDepotInfoList") or []:
                unit_price_val = info.get("unitPriceValue")
                unit_price_str = _norm(info.get("unitPrice") or "")
                price = info.get("price")
                # Sadece TL/kg birim fiyati olan veya dogrulanmis kg/gr urunlerini al
                if not unit_price_val or "/kg" not in unit_price_str:
                    continue
                market_kod = info.get("marketAdi") or ""
                market_ad = MARKET_ADLARI.get(market_kod, market_kod or "Market")
                sube = info.get("depotName") or ""
                index_time = info.get("indexTime") or tarih
                kayitlar.append({
                    "urun": urun,
                    "kaynak_urun": baslik,
                    "perakende_fiyat_tl_kg": round(float(unit_price_val), 4),
                    "paket_fiyati_tl": float(price) if price is not None else None,
                    "veri_tarihi": index_time,
                    "kaynak": "https://marketfiyati.org.tr/kategori/meyve-ve-sebze",
                    "market": f"{market_ad} ({sube})" if sube else market_ad,
                    "kaynak_durum": "canli_web",
                })

        if (sayfa + 1) * sayfa_boyutu >= (toplam_bulunan or 0):
            break

    durumlar["Market Fiyatı API"] = {
        "url": API_SEARCH_CAT,
        "durum": "ERISILDI",
        "toplam_api_urun": toplam_bulunan,
        "toplanan_kayit": len(kayitlar),
        "not": "Resmi marketfiyati.org.tr API uzerinden canli TL/kg birim fiyatlari alindi.",
    }
    return kayitlar, durumlar


def csv_oku(yol: Path = CSV_YOLU) -> list[dict]:
    kayitlar = []
    if not yol.exists():
        return kayitlar
    with yol.open(encoding="utf-8-sig", newline="") as dosya:
        for satir in csv.DictReader(dosya):
            if not any((v or "").strip() for v in satir.values()):
                continue
            urun = urun_eslestir(satir.get("kaynak_urun", ""))
            if not urun:
                continue
            try:
                fiyat = float((satir.get("fiyat_tl") or "").replace(",", "."))
                miktar = float((satir.get("miktar") or "").replace(",", "."))
                tl_kg = tl_kg_hesapla(fiyat, miktar, satir.get("birim", ""))
            except (ValueError, TypeError):
                continue
            kayitlar.append({
                "urun": urun,
                "kaynak_urun": satir["kaynak_urun"],
                "perakende_fiyat_tl_kg": tl_kg,
                "veri_tarihi": satir.get("veri_tarihi", ""),
                "kaynak": satir.get("kaynak_url", ""),
                "market": satir.get("market", "CSV"),
                "kaynak_durum": satir.get("kaynak_durum", "csv_fallback"),
            })
    return kayitlar


def cikti_uret(kayitlar: list[dict], kaynak_durumlari: dict, cikti: Path = CIKTI_YOLU):
    veri = {
        "mesaj_tipi": "perakende_piyasa_verisi",
        "ureten_ajan": "ajan-1",
        "uretim_zamani": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "veri_modu": "canli_web" if kayitlar and all(
            k.get("kaynak_durum") == "canli_web" for k in kayitlar
        ) else ("karma" if kayitlar else "csv_fallback"),
        "kaynak_durumlari": kaynak_durumlari,
        "kayitlar": kayitlar,
        "not": "Agirligi belirsiz adet/bag urunleri TL/kg karsilastirmasina alinmaz.",
    }
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return veri


if __name__ == "__main__":
    try:
        canli, durum = marketfiyati_canli_topla()
        if not canli:
            canli = csv_oku()
            durum.setdefault("CSV Fallback", {"durum": "CANLI_VERI_YOK", "toplama": "CSV_FALLBACK"})
        veri = cikti_uret(canli, durum)
        eslesen_urunler = len({k["urun"] for k in canli})
        print(f"{len(canli)} fiyat kaydi ({eslesen_urunler} farkli urun); mod={veri['veri_modu']}")
    except Exception as hata:
        veri = cikti_uret(csv_oku(), {"canli_toplama": {"durum": f"HATA_{type(hata).__name__}"}})
        print(f"Canli toplama tamamlanamadi; fallback={len(veri['kayitlar'])}")

"""Ajan 1: perakende fiyatlarini eslestirir ve TL/kg'ye normalize eder.

Canli veri kaynagi robots.txt kontrolunu gecmeden acilmaz. Engelli/erisim
saglanamayan kaynak icin fiyat uydurulmaz; CSV sablonu ve durum raporu kullanilir.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent.parent
CSV_YOLU = ROOT / "data" / "perakende-ornek.csv"
CIKTI_YOLU = ROOT / "data" / "ajan1-perakende-cikti.json"
AJAN = "RetailE-Egitim-Ajan1"

# Anahtarlar kaynakta gorulebilecek ad/cesit varyantlaridir.
URUN_ESLESTIRME = {
    "Domates": ("domates", "salkim domates", "pembe domates"),
    "Salatalık": ("salatalik", "hıyar", "hiyar"),
    "Biber": ("biber", "çarliston biber", "carliston biber", "sivri biber"),
    "Patlıcan": ("patlıcan", "patlican", "kemer patlıcan"),
    "Kabak": ("kabak", "sakız kabak", "sakiz kabak"),
    "Havuç": ("havuç", "havuc"),
    "Patates": ("patates",),
    "Soğan": ("soğan", "sogan", "kuru soğan"),
    "Sarımsak": ("sarımsak", "sarimsak"),
    "Limon": ("limon",),
    "Portakal": ("portakal",),
    "Mandalina": ("mandalina",),
    "Elma": ("elma", "golden elma", "starking elma"),
    "Armut": ("armut",),
    "Muz": ("muz",),
    "Üzüm": ("üzüm", "uzum"),
    "Çilek": ("çilek", "cilek"),
    "Karpuz": ("karpuz",),
    "Kavun": ("kavun",),
    "Ispanak": ("ıspanak", "ispanak"),
}

def _norm(metin: str) -> str:
    return re.sub(r"\s+", " ", (metin or "").strip().casefold())

def urun_eslestir(kaynak_adi: str) -> str | None:
    ad = _norm(kaynak_adi)
    # Cesitlerin yanlis urune dusmesini engelle: yalnizca acik eslesme.
    for standart, varyantlar in URUN_ESLESTIRME.items():
        if ad in {_norm(v) for v in varyantlar}:
            return standart
    return None

def tl_kg_hesapla(fiyat_tl: float, miktar: float, birim: str) -> float:
    """Paket toplam fiyatini TL/kg yapar; adet/paket agirligi bilinmiyorsa reddeder."""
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

def robots_kontrolu(request_context, url: str) -> str:
    """Playwright request context ile robots.txt alir; belirsizlikte fail-closed."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return "GECERSIZ_URL"
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        yanit = request_context.get(robots_url, timeout=15000)
        if yanit.status != 200:
            return f"ROBOTS_DOGRULANAMADI_HTTP_{yanit.status}"
        metin = yanit.text()
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(metin.splitlines())
        return "ROBOTS_UYGUN" if parser.can_fetch(AJAN, url) else "ROBOTS_ENGELLI"
    except Exception as hata:
        return f"ROBOTS_DOGRULANAMADI_{type(hata).__name__}"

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
                "urun": urun, "kaynak_urun": satir["kaynak_urun"],
                "perakende_fiyat_tl_kg": tl_kg,
                "veri_tarihi": satir.get("veri_tarihi", ""),
                "kaynak": satir.get("kaynak_url", ""),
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
        ) else "csv_fallback",
        "kaynak_durumlari": kaynak_durumlari,
        "kayitlar": kayitlar,
        "not": "Bos/engelli kaynaklar icin fiyat uretilmedi; CSV sablonu kullanilabilir.",
    }
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return veri

if __name__ == "__main__":
    kayitlar = csv_oku()
    durum = {
        "marketfiyati.org.tr": {
            "durum": "CANLI_KONTROL_GEREKLI",
            "not": "Playwright ile robots_kontrolu gecmeden sayfa taranmaz."
        }
    }
    veri = cikti_uret(kayitlar, durum)
    print(f"{len(kayitlar)} perakende kaydi; mod={veri['veri_modu']}")

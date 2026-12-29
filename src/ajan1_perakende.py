"""Ajan 1: acik market sayfalarindan fiyat toplama ve TL/kg normalizasyonu.

Canli sayfaya gecmeden once robots.txt kontrol edilir. Erisim/robots belirsizligi
fail-closed davranir. Kaynak fiyatlari urun ve gramaj eslesmesi dogrulanmadan
karsilastirmaya sokulmaz.
"""
from __future__ import annotations

import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent.parent
CSV_YOLU = ROOT / "data" / "perakende-ornek.csv"
CIKTI_YOLU = ROOT / "data" / "ajan1-perakende-cikti.json"
AJAN = "RetailE-Egitim-Ajan1"

URUN_ESLESTIRME = {
    "Biber (Sivri)": ("sivri biber",),
    "Biber (Dolma)": ("dolma biber", "dolmalik biber"),
    "Biber (Kapya)": ("kapya biber",),
    "Biber (Çarliston)": ("çarliston biber", "carliston biber"),
    "Brokoli": ("brokoli",),
    "Çilek": ("çilek", "cilek"),
    "Domates": ("domates", "domates kg", "domates yerli"),
    "Havuç": ("havuç", "havuc"),
    "Ispanak": ("ıspanak", "ispanak"),
    "Kabak (Bal)": ("kabak bal", "bal kabak", "bal kabağı"),
    "Kabak (Sakız)": ("sakız kabak", "sakiz kabak", "kabak sakız", "kabak sakiz"),
    "Karnabahar": ("karnabahar",),
    "Lahana (Beyaz)": ("beyaz lahana", "lahana beyaz"),
    "Limon": ("limon", "limon kg", "limon lamas"),
    "Mandalina": ("mandalina", "mandalina satsuma"),
    "Muz (Yerli)": ("yerli muz",),
    "Patates": ("patates", "patates kg"),
    "Patlıcan (Kemer)": ("patlıcan kemer", "kemer patlıcan", "patlican kemer", "patlıcan kemer pazar"),
    "Salatalık": ("salatalık", "hıyar", "hiyar", "çengelköy salatalık", "salatalik sera"),
    "Soğan (Kuru)": ("soğan", "sogan", "kuru soğan", "sogan kg"),
}

# Kaynakta gramajla satilan paketler icin ad varyantlari. Adet/bağ gibi
# agirligi belirsiz urunler bilerek TL/kg'ye cev inmez.
KAYNAKLAR = {
    "A101 Kapıda": "https://www.a101.com.tr/kapida/meyve-sebze",
    "CarrefourSA Hızlı Gelsin": "https://www.carrefoursa.com/hizli-gelsin/meyve-sebze/c/31014",
    "CarrefourSA Hızlı Gelsin (sayfa 2)": "https://www.carrefoursa.com/hizli-gelsin/meyve-sebze/c/31014?sayfa=2",
}

def _norm(metin: str) -> str:
    return re.sub(r"\s+", " ", (metin or "").strip().casefold())

def urun_eslestir(kaynak_adi: str) -> str | None:
    ad = _norm(kaynak_adi)
    for standart, varyantlar in URUN_ESLESTIRME.items():
        if ad in {_norm(v) for v in varyantlar}:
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

def robots_kontrolu(request_context, url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return "GECERSIZ_URL"
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        yanit = request_context.get(robots_url, timeout=15000)
        if yanit.status != 200:
            return f"ROBOTS_DOGRULANAMADI_HTTP_{yanit.status}"
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(yanit.text().splitlines())
        return "ROBOTS_UYGUN" if parser.can_fetch(AJAN, url) else "ROBOTS_ENGELLI"
    except Exception as hata:
        return f"ROBOTS_DOGRULANAMADI_{type(hata).__name__}"

def _fiyat_sayi(metin: str) -> float:
    metin = metin.strip().replace(" ", "")
    if "," in metin:
        metin = metin.replace(".", "").replace(",", ".")
    elif "." in metin and len(metin.rsplit(".", 1)[1]) != 2:
        metin = metin.replace(".", "")
    return float(metin)

def _satir_kayitlari(metin: str, kaynak: str, url: str, tarih: str) -> list[dict]:
    """A101 listesinde urun+gramaj+TL ayni satirda; belirsiz birimleri atlar."""
    bulunan = []
    # Ornek: Sivri Biber Paket 300 G₺54,90 / Domates Kg₺99,50
    desen = re.compile(
        r"(?P<ad>[A-Za-zÇĞİÖŞÜçğıöşü()'’ -]{2,}?)"
        r"(?:\s+(?:paket|file|tabak))?\s*"
        r"(?:(?P<miktar>\d+(?:[.,]\d+)?)\s*)?(?P<birim>gram|gr|kg|g)"
        r"\s*₺\s*(?P<fiyat>\d[\d.]*[,\.]?\d*)",
        re.IGNORECASE,
    )
    for es in desen.finditer(metin):
        kaynak_adi = es.group("ad").strip(" -")
        urun = urun_eslestir(kaynak_adi)
        if not urun:
            continue
        birim = es.group("birim").lower()
        miktar = float((es.group("miktar") or "1").replace(",", "."))
        fiyat = _fiyat_sayi(es.group("fiyat"))
        try:
            tlkg = tl_kg_hesapla(fiyat, miktar, birim)
        except ValueError:
            continue
        bulunan.append({
            "urun": urun,
            "kaynak_urun": kaynak_adi,
            "perakende_fiyat_tl_kg": tlkg,
            "paket_fiyati_tl": fiyat,
            "paket_miktari": miktar,
            "paket_birimi": birim,
            "veri_tarihi": tarih,
            "kaynak": url,
            "market": kaynak,
            "kaynak_durum": "canli_web",
        })
    return bulunan

def _carrefour_kayitlari(metin: str, kaynak: str, url: str, tarih: str) -> list[dict]:
    """CarrefourSA kategori metninde urun adi ve takip eden TL satirini esler."""
    satirlar = [s.strip() for s in metin.splitlines() if s.strip()]
    sonuc = []
    urun_deseni = re.compile(
        r"^(?P<ad>.+?)\s+(?:(?P<miktar>\d+(?:[.,]\d+)?)\s*(?P<birim>gram|gr|kg|g)|(?P<birim2>kg))$",
        re.IGNORECASE,
    )
    fiyat_deseni = re.compile(r"([0-9][0-9.,]*)\s*TL", re.IGNORECASE)
    for i, satir in enumerate(satirlar):
        es = urun_deseni.match(satir)
        if not es:
            continue
        ad = es.group("ad").strip()
        urun = urun_eslestir(ad)
        if not urun:
            continue
        birim = (es.group("birim") or es.group("birim2") or "").lower()
        miktar = float((es.group("miktar") or "1").replace(",", "."))
        fiyat_satiri = next((satirlar[j] for j in range(i + 1, min(i + 4, len(satirlar)))
                             if fiyat_deseni.search(satirlar[j])), None)
        if not fiyat_satiri:
            continue
        fiyatlar = fiyat_deseni.findall(fiyat_satiri)
        if not fiyatlar:
            continue
        # Kampanya satirinda son fiyat gecerli indirimli fiyattir.
        fiyat = _fiyat_sayi(fiyatlar[-1])
        try:
            tlkg = tl_kg_hesapla(fiyat, miktar, birim)
        except ValueError:
            continue
        sonuc.append({
            "urun": urun, "kaynak_urun": ad,
            "perakende_fiyat_tl_kg": tlkg, "paket_fiyati_tl": fiyat,
            "paket_miktari": miktar, "paket_birimi": birim,
            "veri_tarihi": tarih, "kaynak": url, "market": kaynak,
            "kaynak_durum": "canli_web",
            "fiyat_notu": "Son fiyat satiri kullanildi; kampanya/konum etkisi olabilir."
        })
    return sonuc

def canli_topla(playwright, kaynaklar: dict | None = None) -> tuple[list[dict], dict]:
    """Playwright Chromium ile izinli kategori sayfalarini tek tek okur."""
    kaynaklar = kaynaklar or KAYNAKLAR
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent=AJAN,
        locale="tr-TR",
    )
    kayitlar, durumlar = [], {}
    tarih = datetime.now(timezone.utc).date().isoformat()
    try:
        for ad, url in kaynaklar.items():
            durum = robots_kontrolu(context.request, url)
            if durum != "ROBOTS_UYGUN":
                durumlar[ad] = {"url": url, "durum": durum, "toplama": "ATLANDI"}
                continue
            page = context.new_page()
            try:
                yanit = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if yanit is None or yanit.status >= 400:
                    durumlar[ad] = {
                        "url": url,
                        "durum": f"ERISIM_ENGELI_HTTP_{yanit.status if yanit else 'YOK'}",
                        "toplama": "ATLANDI",
                    }
                    continue
                metin = page.locator("body").inner_text(timeout=15000)
                yeni = (_carrefour_kayitlari(metin, ad, url, tarih)
                        if "carrefour" in ad.casefold()
                        else _satir_kayitlari(metin, ad, url, tarih))
                kayitlar.extend(yeni)
                durumlar[ad] = {
                    "url": url, "durum": "ERISILDI",
                    "toplanan_kayit": len(yeni),
                    "not": "Fiyatlar web sayfasinda gorunen liste fiyatidir; sube/konum ve kampanya farki olabilir.",
                }
            except Exception as hata:
                durumlar[ad] = {
                    "url": url, "durum": f"ERISIM_HATASI_{type(hata).__name__}",
                    "toplama": "ATLANDI",
                }
            finally:
                page.close()
            time.sleep(2)
    finally:
        context.close()
        browser.close()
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
                "urun": urun, "kaynak_urun": satir["kaynak_urun"],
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
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            canli, durum = canli_topla(p)
        if not canli:
            canli = csv_oku()
            for ad in KAYNAKLAR:
                durum.setdefault(ad, {"durum": "CANLI_VERI_YOK", "toplama": "CSV_FALLBACK"})
        veri = cikti_uret(canli, durum)
        print(f"{len(canli)} fiyat kaydi; mod={veri['veri_modu']}")
    except Exception as hata:
        veri = cikti_uret(csv_oku(), {"canli_toplama": {"durum": f"HATA_{type(hata).__name__}"}})
        print(f"Canli toplama tamamlanamadi; fallback={len(veri['kayitlar'])}")

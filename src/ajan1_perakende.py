"""Ajan 1: izinli market kategori sayfalarindan gunluk fiyat toplama.

Yalnizca sayfada gorunen fiyatlar kullanilir. robots.txt kurallari izlenir;
robots 404 durumu RFC 9309'a gore "unavailable" kabul edilir, 429/5xx ve
ag hatalarinda toplama durur. Agirligi belirsiz adet/demet urunleri TL/kg
karsilastirmasina alinmaz. Canli veri yoksa ornek CSV guncel veri gibi sunulmaz.
"""
from __future__ import annotations

import csv
import json
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CSV_YOLU = DATA / "perakende-ornek.csv"
CIKTI_YOLU = DATA / "ajan1-perakende-cikti.json"
ARSIV = DATA / "perakende-gecmis"
AJAN = "RetailE-Egitim-Ajan1"
TZ = ZoneInfo("Europe/Istanbul")
# Antalya merkez referans koordinati; kaynak teslimat bolgesi/urun bulunurlugunu
# kendi tarafinda dogrulamiyorsa bu deger fiyatlari Antalya'ya ait diye garanti etmez.
ANTALYA_GEO = {"latitude": 36.8969, "longitude": 30.7133}

URUN_ESLESTIRME = {
    "Biber (Sivri)": ("sivri biber", "biber sivri"),
    "Biber (Dolma)": ("dolma biber", "biber dolma", "dolmalik biber"),
    "Biber (Kapya)": ("kapya biber", "biber kapya"),
    "Biber (Çarliston)": ("çarliston biber", "carliston biber", "biber çarliston"),
    "Brokoli": ("brokoli",),
    "Çilek": ("çilek", "cilek"),
    "Domates": ("domates", "domates kg", "domates yerli"),
    "Havuç": ("havuç", "havuc"),
    "Ispanak": ("ıspanak", "ispanak"),
    "Kabak (Bal)": ("kabak bal", "bal kabak", "bal kabağı"),
    "Kabak (Sakız)": ("sakız kabak", "sakiz kabak", "kabak sakız", "kabak sakiz"),
    "Karnabahar": ("karnabahar",),
    "Lahana (Beyaz)": ("beyaz lahana", "lahana beyaz"),
    "Limon": ("limon", "limon lamas"),
    "Mandalina": ("mandalina", "mandalina satsuma"),
    "Muz (Yerli)": ("yerli muz", "muz yerli"),
    "Patates": ("patates",),
    "Salatalık": ("salatalık", "hıyar", "hiyar", "çengelköy salatalık"),
    "Soğan (Kuru)": ("soğan", "kuru soğan", "sogan", "kuru sogan"),
}

# Yalnizca bu iki acik kategori sayfasi taranir. API/private endpoint kullanilmaz.
# A101 ve CarrefourSA, kullanım şartlarında içerik kopyalama/işleme yasağı
# bulunduğundan yazılı izin olmadan kaynak listesine alınmaz.
# ŞOK için yalnızca herkese açık kategori sayfası kullanılır; robots/HTTP
# kontrolü başarısızsa sayfa kesinlikle taranmaz.
KAYNAKLAR = {
    "Cepte ŞOK": "https://www.sokmarket.com.tr/meyve-ve-sebze-c-20",
}

def _norm(metin: str) -> str:
    metin = unicodedata.normalize("NFKD", str(metin or "").casefold())
    metin = "".join(c for c in metin if not unicodedata.combining(c))
    return (metin.replace("ı", "i").replace("ş", "s").replace("ğ", "g")
                .replace("ç", "c").replace("ö", "o").replace("ü", "u"))

def _baslik_temizle(metin: str) -> str:
    ad = _norm(metin)
    ad = re.sub(r"\b\d+(?:[.,]\d+)?\s*(?:kg|kilogram|g|gr|gram|adet)\b", " ", ad)
    ad = re.sub(r"\b(paket|file|tabak|kg|kilogram|gram|gr|g|adet)\b", " ", ad)
    return re.sub(r"\s+", " ", ad).strip(" -")

def urun_eslestir(kaynak_adi: str) -> str | None:
    ad = _baslik_temizle(kaynak_adi)
    # Cesit/menşe farki olan urunleri genel urune zorla eslestirme.
    if any(k in ad for k in ("ceri", "cherry", "salkim", "kokteyl", "pembe", "seker domates")):
        return None
    if "muz" in ad and ("ithal" in ad or "import" in ad):
        return None
    if "muz" in ad and "yerli" not in ad:
        return None
    if "patlican" in ad and not any(k in ad for k in ("kemer", "kemer pazar")):
        return None
    if "kabak" in ad and not any(k in ad for k in ("bal", "sakiz")):
        return None
    if "sogan" in ad and any(k in ad for k in ("arpacik", "mor", "yesil", "taze")):
        return None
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
        if yanit.status == 404:
            return "ROBOTS_YOK_404_RFC9309_UNAVAILABLE"
        if yanit.status != 200:
            return f"ROBOTS_DOGRULANAMADI_HTTP_{yanit.status}"
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(yanit.text().splitlines())
        return "ROBOTS_UYGUN" if parser.can_fetch(AJAN, url) else "ROBOTS_ENGELLI"
    except Exception as hata:
        return f"ROBOTS_DOGRULANAMADI_{type(hata).__name__}"

def _fiyat_sayi(metin: str) -> float:
    s = str(metin).replace("₺", "").replace("TL", "").replace(" ", "").strip()
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif "." in s and len(s.rsplit(".", 1)[1]) == 3:
        s = s.replace(".", "")
    return float(s)

def _kayit(urun, kaynak_adi, fiyat, miktar, birim, kaynak, url, tarih):
    tlkg = tl_kg_hesapla(fiyat, miktar, birim)
    return {
        "urun": urun,
        "kaynak_urun": kaynak_adi,
        "perakende_fiyat_tl_kg": tlkg,
        "paket_fiyati_tl": round(fiyat, 4),
        "paket_miktari": miktar,
        "paket_birimi": birim.lower(),
        "veri_tarihi": tarih,
        "kaynak": url,
        "market": kaynak,
        "kaynak_durum": "canli_web",
    }

def _satir_kayitlari(metin: str, kaynak: str, url: str, tarih: str) -> list[dict]:
    """A101 kart metninden urun, gramaj ve guncel fiyati ayiklar."""
    bulunan = []
    desen = re.compile(
        r"(?P<ad>[A-Za-zÇĞİÖŞÜçğıöşü()'’ -]{2,}?)\s+"
        r"(?:(?:paket|file|tabak)\s*)?"
        r"(?:(?P<miktar>\d+(?:[.,]\d+)?)\s*)?"
        r"(?P<birim>kilogram|kg|gram|gr|g|adet)\b"
        r"[^₺]{0,35}₺\s*(?P<fiyat>\d[\d.,]*)",
        re.IGNORECASE,
    )
    for es in desen.finditer(metin):
        ad = es.group("ad").strip(" -")
        urun = urun_eslestir(ad)
        if not urun:
            continue
        birim = es.group("birim").lower()
        miktar = float((es.group("miktar") or "1").replace(",", "."))
        try:
            bulunan.append(_kayit(
                urun, ad, _fiyat_sayi(es.group("fiyat")), miktar,
                birim, kaynak, url, tarih
            ))
        except (ValueError, TypeError):
            continue
    return bulunan

def _carrefour_kayitlari(metin: str, kaynak: str, url: str, tarih: str) -> list[dict]:
    """CarrefourSA kartlarini hem satirli hem tek satirli gorunumde ayiklar."""
    satirlar = [s.strip() for s in metin.splitlines() if s.strip()]
    sonuc = []
    urun_deseni = re.compile(
        r"^(?P<ad>.+?)\s+(?:(?P<miktar>\d+(?:[.,]\d+)?)\s*(?P<birim>gram|gr|g)|(?P<kg>kg))$",
        re.IGNORECASE,
    )
    inline_deseni = re.compile(
        r"^(?P<ad>.+?)\s+(?:(?P<miktar>\d+(?:[.,]\d+)?)\s*(?P<birim>gram|gr|g)|(?P<kg>kg))"
        r"\s+(?P<fiyat_metni>.+)$",
        re.IGNORECASE,
    )
    fiyat_deseni = re.compile(r"([0-9][0-9.,]*)\s*TL", re.IGNORECASE)
    for i, satir in enumerate(satirlar):
        es = inline_deseni.match(satir)
        if es:
            ad = es.group("ad").strip()
            urun = urun_eslestir(ad)
            if not urun:
                continue
            birim = (es.group("birim") or "kg").lower()
            miktar = float((es.group("miktar") or "1").replace(",", "."))
            fiyatlar = fiyat_deseni.findall(es.group("fiyat_metni"))
            if not fiyatlar:
                continue
            # Kartta sadakat indirimi iki fiyatla verildiyse son fiyat indirimli fiyattir.
            fiyat = _fiyat_sayi(fiyatlar[-1] if len(fiyatlar) > 1 else fiyatlar[0])
            try:
                sonuc.append(_kayit(urun, ad, fiyat, miktar, birim, kaynak, url, tarih))
            except (ValueError, TypeError):
                continue
            continue

        es = urun_deseni.match(satir)
        if not es:
            continue
        ad = es.group("ad").strip()
        urun = urun_eslestir(ad)
        if not urun:
            continue
        birim = (es.group("birim") or "kg").lower()
        miktar = float((es.group("miktar") or "1").replace(",", "."))
        fiyat_satiri = next(
            (satirlar[j] for j in range(i + 1, min(i + 4, len(satirlar)))
             if fiyat_deseni.search(satirlar[j])),
            None,
        )
        if not fiyat_satiri:
            continue
        fiyatlar = fiyat_deseni.findall(fiyat_satiri)
        if not fiyatlar:
            continue
        # CarrefourSA Kart fiyati onceki fiyatla birlikte verilebilir.
        fiyat = _fiyat_sayi(fiyatlar[-1] if len(fiyatlar) > 1 else fiyatlar[0])
        try:
            sonuc.append(_kayit(urun, ad, fiyat, miktar, birim, kaynak, url, tarih))
        except (ValueError, TypeError):
            continue
    return sonuc

def _sok_kayitlari(metin: str, kaynak: str, url: str, tarih: str) -> list[dict]:
    """Cepte ŞOK kategori metninden satir ici veya cok satirli agirlikli fiyatlari okur."""
    sonuc = []
    satirlar = [s.strip() for s in metin.splitlines() if s.strip()]
    satir_deseni = re.compile(
        r"^(?P<ad>.+?)\s+(?P<miktar>\d+(?:[.,]\d+)?)?\s*"
        r"(?P<birim>kilogram|kg|gram|gr|g)\s+"
        r"(?P<fiyatlar>\d[\d.,]*\s*₺(?:\s*\d[\d.,]*\s*₺)*)$",
        re.IGNORECASE,
    )
    # Kategori kartlari bazen ürün adini/birimini ve fiyatini ayri DOM satirlarinda verir.
    baslik_deseni = re.compile(
        r"^(?P<ad>.+?)\s+(?:(?P<miktar>\d+(?:[.,]\d+)?)\s*)?"
        r"(?P<birim>kilogram|kg|gram|gr|g)$",
        re.IGNORECASE,
    )
    fiyat_deseni = re.compile(r"(?:₺\s*)?(\d[\d.,]*)\s*₺?", re.IGNORECASE)

    def kaydi_ekle(ad: str, miktar_metni: str | None, birim: str, fiyat_metni: str):
        urun = urun_eslestir(ad)
        if not urun:
            return
        miktar = float((miktar_metni or "1").replace(",", "."))
        fiyatlar = fiyat_deseni.findall(fiyat_metni)
        if not fiyatlar:
            return
        try:
            # Fiyat etiketi birden fazlaysa sonuncusu sayfadaki güncel/indirimli fiyattır.
            sonuc.append(_kayit(
                urun, ad, _fiyat_sayi(fiyatlar[-1]), miktar,
                birim.lower(), kaynak, url, tarih
            ))
        except (ValueError, TypeError):
            return

    for i, satir in enumerate(satirlar):
        es = satir_deseni.match(satir)
        if es:
            kaydi_ekle(es.group("ad"), es.group("miktar"), es.group("birim"), es.group("fiyatlar"))
            continue
        es = baslik_deseni.match(satir)
        if not es:
            continue
        ad = es.group("ad").strip()
        if not urun_eslestir(ad):
            continue
        # Ayni kartta once normal, sonra indirimli fiyat ayri satirlarda olabilir.
        # Bir sonraki urun basligina kadar fiyat satirlarini topla ve sonuncuyu sec.
        kart_fiyat_satirlari = []
        for fiyat_satiri in satirlar[i + 1:min(i + 8, len(satirlar))]:
            if satir_deseni.match(fiyat_satiri) or baslik_deseni.match(fiyat_satiri):
                break
            if "₺" in fiyat_satiri and fiyat_deseni.search(fiyat_satiri):
                kart_fiyat_satirlari.append(fiyat_satiri)
        if kart_fiyat_satirlari:
            kaydi_ekle(
                ad, es.group("miktar"), es.group("birim"),
                kart_fiyat_satirlari[-1]
            )
    return sonuc

def csv_oku(yol: Path = CSV_YOLU) -> list[dict]:
    """Yalnizca ornek/veri hazirlama icin; canli ciktiya otomatik karistirilmaz."""
    kayitlar = []
    if not yol.exists():
        return kayitlar
    with yol.open(encoding="utf-8-sig", newline="") as dosya:
        for satir in csv.DictReader(dosya):
            urun = urun_eslestir(satir.get("kaynak_urun", ""))
            if not urun:
                continue
            try:
                fiyat = _fiyat_sayi(satir.get("fiyat_tl", ""))
                miktar = _fiyat_sayi(satir.get("miktar", ""))
                birim = satir.get("birim", "")
                kayitlar.append({
                    "urun": urun,
                    "kaynak_urun": satir.get("kaynak_urun", ""),
                    "perakende_fiyat_tl_kg": tl_kg_hesapla(fiyat, miktar, birim),
                    "veri_tarihi": satir.get("veri_tarihi", ""),
                    "kaynak": satir.get("kaynak_url", ""),
                    "market": satir.get("market", "CSV örnek"),
                    "kaynak_durum": "ornek_csv",
                })
            except (ValueError, TypeError):
                continue
    return kayitlar

def canli_topla(playwright, kaynaklar: dict | None = None) -> tuple[list[dict], dict]:
    kaynaklar = kaynaklar or KAYNAKLAR
    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent=AJAN,
        locale="tr-TR",
        geolocation=ANTALYA_GEO,
        permissions=["geolocation"],
    )
    kayitlar, durumlar = [], {}
    tarih = datetime.now(TZ).date().isoformat()
    try:
        for ad, url in kaynaklar.items():
            durum = robots_kontrolu(context.request, url)
            if durum not in {"ROBOTS_UYGUN", "ROBOTS_YOK_404_RFC9309_UNAVAILABLE"}:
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
                # SPA kategori kartlari DOMContentLoaded sonrasinda gec gelebilir.
                # Kategori kartlari istemci tarafinda geç çizilebildiği için kısa bekleme.
                page.wait_for_timeout(4000)
                metin = page.locator("body").inner_text(timeout=20000)
                baslik = page.title()
                son_url = page.url
                kart_adaylari = page.locator(
                    "[class*='product'], [data-testid*='product'], [data-product]"
                ).count()
                if "carrefour" in ad.casefold():
                    yeni = _carrefour_kayitlari(metin, ad, url, tarih)
                elif "şok" in ad.casefold() or "sokmarket" in url.casefold():
                    yeni = _sok_kayitlari(metin, ad, url, tarih)
                else:
                    yeni = _satir_kayitlari(metin, ad, url, tarih)
                kayitlar.extend(yeni)
                durumlar[ad] = {
                    "url": url,
                    "http_durumu": yanit.status,
                    "sayfa_metin_karakter": len(metin),
                    "sayfa_basligi": baslik[:160],
                    "son_url": son_url,
                    "urun_karti_aday_sayisi": kart_adaylari,
                    "sayfa_onizleme": " ".join(metin.split())[:500],
                    "durum": "ERISILDI",
                    "toplanan_kayit": len(yeni),
                    "urun_sayisi": len({k["urun"] for k in yeni}),
                }
                print(
                    f"KAYNAK {ad}: HTTP {yanit.status}, "
                    f"metin={len(metin)} karakter, fiyat={len(yeni)}"
                )
            except Exception as hata:
                durumlar[ad] = {
                    "url": url,
                    "durum": f"ERISIM_HATASI_{type(hata).__name__}: {hata}",
                    "toplama": "ATLANDI",
                }
                print(f"KAYNAK {ad}: HATA {type(hata).__name__}: {hata}")
            finally:
                page.close()
            time.sleep(2)
    finally:
        context.close()
        browser.close()
    # Aynı market/ürün/gramaj kaydını iki kere yazma.
    tekil, gorulen = [], set()
    for kayit in kayitlar:
        anahtar = (kayit["urun"], kayit["market"], kayit["kaynak_urun"],
                   kayit["paket_fiyati_tl"], kayit["paket_miktari"], kayit["paket_birimi"])
        if anahtar not in gorulen:
            gorulen.add(anahtar)
            tekil.append(kayit)
    return tekil, durumlar

def cikti_uret(kayitlar: list[dict], kaynak_durumlari: dict, cikti: Path = CIKTI_YOLU):
    tarih = datetime.now(TZ).date().isoformat()
    urunler = sorted({k["urun"] for k in kayitlar})
    beklenen = sorted(URUN_ESLESTIRME)
    veri = {
        "mesaj_tipi": "perakende_piyasa_verisi",
        "ureten_ajan": "ajan-1",
        "uretim_zamani": datetime.now(TZ).isoformat(timespec="seconds"),
        "veri_tarihi": tarih,
        "referans_konum": {
            "il": "Antalya",
            "referans": "Antalya merkez",
            "geolocation": ANTALYA_GEO,
            "konum_dogrulamasi": "Kaynak sayfalar il/teslimat bolgesini dogrulamiyor; bu fiyatlar Antalya subesine ait olarak yorumlanamaz.",
        },
        "veri_modu": "canli_web" if kayitlar else "canli_veri_yok",
        "kayit_sayisi": len(kayitlar),
        "urun_sayisi": len(urunler),
        "eksik_urunler": sorted(set(beklenen) - set(urunler)),
        "kaynak_durumlari": kaynak_durumlari,
        "kayitlar": kayitlar,
        "not": "Canli kayit yoksa eski/ornek CSV guncel fiyat olarak kullanilmaz. Adet/demet agirligi belirsiz urunler TL/kg'ye donusturulmez.",
    }
    cikti.parent.mkdir(parents=True, exist_ok=True)
    icerik = json.dumps(veri, ensure_ascii=False, indent=2)
    cikti.write_text(icerik, encoding="utf-8")
    arsiv_yolu = cikti.parent / "perakende-gecmis"
    arsiv_yolu.mkdir(parents=True, exist_ok=True)
    (arsiv_yolu / f"{tarih}.json").write_text(icerik, encoding="utf-8")
    return veri

if __name__ == "__main__":
    durumlar = {}
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            kayitlar, durumlar = canli_topla(p)
        veri = cikti_uret(kayitlar, durumlar)
        if not kayitlar:
            print("CANLI_VERI_YOK: izinli kaynaklardan fiyat kaydi cikmadi.")
            raise SystemExit(1)
        print(
            f"{veri['kayit_sayisi']} fiyat kaydi / {veri['urun_sayisi']} urun; "
            f"mod={veri['veri_modu']}; tarih={veri['veri_tarihi']}"
        )
    except SystemExit:
        raise
    except Exception as hata:
        # Kaynak bazli hata/robots/HTTP ayrintilarini cikti dosyasinda koru.
        durumlar["canli_toplama_hatasi"] = {
            "durum": f"HATA_{type(hata).__name__}: {hata}"
        }
        cikti_uret([], durumlar)
        print(f"CANLI_VERI_YOK: {hata}")
        raise SystemExit(1)

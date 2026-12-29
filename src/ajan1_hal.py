"""Ajan 1: Antalya Hal PDF fiyatlarini 20 urunluk sepete donusturur."""
import json
import re
import time
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CIKTI = DATA / "ajan1-hal-cikti.json"
KAYNAK_SAYFA = "https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat"
AJAN = "RetailE-Egitim-Ajan1"
MAX_VERI_YASI_GUN = 3

# Aynı çeşidi farklı adla yayımlayan satırlar açıkça eşlenir.
# Farklı çeşitler (ör. sivri/kapya biber) tek üründe birleştirilmez.
URUNLER = {
    "Biber (Sivri)": ("Biber (Sivri)", "Biber(Sivri)"),
    "Biber (Dolma)": ("Biber (Dolma)", "Biber(Dolma)", "Biber (Dolmalık)"),
    "Biber (Kapya)": ("Biber (Kapya)", "Biber Kapya", "Biber(Kapya)"),
    "Biber (Çarliston)": ("Biber (Çarli)", "Biber (Çarliston)", "Biber(Çarli)"),
    "Brokoli": ("Brokoli",),
    "Çilek": ("Çilek",),
    "Domates": ("Domates", "Domates (Sera)"),
    "Havuç": ("Havuç", "Havuç (Beypazarı)"),
    "Ispanak": ("Ispanak",),
    "Kabak (Bal)": ("Kabak(Bal)", "Kabak (Bal)"),
    "Kabak (Sakız)": ("Kabak (Sakız)", "Kabak(Sakız)"),
    "Karnabahar": ("Karnabahar",),
    "Lahana (Beyaz)": ("Lahana (Beyaz)",),
    "Limon": ("Limon", "Limon (Lamas)"),
    "Mandalina": ("Mandalina", "Mandalina (Satsuma)"),
    "Muz (Yerli)": ("Muz (Yerli)",),
    "Patates": ("Patates",),
    "Patlıcan (Kemer)": ("Patlıcan (Kemer)", "Patlican (Kemer)"),
    "Salatalık": ("Hıyar", "Salatalık", "Salatalık (Sera)"),
    "Soğan (Kuru)": ("Soğan (Kuru)", "Soğan(Kuru)"),
}

def fiyat_donustur(deger):
    metin = str(deger).strip().replace(" ", "")
    if not metin:
        raise ValueError("Bos fiyat")
    return float(metin.replace(".", "").replace(",", "."))

def _robots_izin(context, url):
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        yanit = context.request.get(robots_url, timeout=15000)
        # RFC 9309 §2.3.1.3: 4xx unavailable; 404 means no published rules.
        # 5xx/network failures remain fail-closed and the target URL is checked separately.
        if yanit.status == 404:
            return True, "ROBOTS_YOK_404_RFC9309_UNAVAILABLE"
        if yanit.status != 200:
            return False, f"ROBOTS_HTTP_{yanit.status}"
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(yanit.text().splitlines())
        izin = parser.can_fetch(AJAN, url)
        return izin, "ROBOTS_UYGUN" if izin else "ROBOTS_ENGELLI"
    except Exception as hata:
        return False, f"ROBOTS_DOGRULANAMADI_{type(hata).__name__}"

def guncel_pdf_indir():
    """Hal sayfasini ve PDF'yi robots.txt izin verirse indirir; engeli asmaz."""
    from playwright.sync_api import sync_playwright
    DATA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=AJAN, locale="tr-TR")
        try:
            izin, durum = _robots_izin(context, KAYNAK_SAYFA)
            if not izin:
                raise RuntimeError(f"Hal sayfasi robots kontrolu: {durum}")
            page = context.new_page()
            yanit = page.goto(KAYNAK_SAYFA, wait_until="commit", timeout=60000)
            if yanit is None or yanit.status >= 400:
                raise RuntimeError(f"Hal sayfasi HTTP hatasi: {yanit.status if yanit else 'yanit yok'}")
            page.wait_for_timeout(3000)
            pdf_adaylari = []
            for link in page.locator("a[href]").all():
                href = link.get_attribute("href") or ""
                if ".pdf" not in href.lower():
                    continue
                tam_url = urljoin(KAYNAK_SAYFA, href)
                tarih_eslesme = re.search(r"(\d{2})[._-](\d{2})[._-](\d{4})", href)
                if tarih_eslesme:
                    pdf_tarihi = datetime.strptime("-".join(tarih_eslesme.groups()), "%d-%m-%Y").date()
                else:
                    pdf_tarihi = datetime.min.date()
                pdf_adaylari.append((pdf_tarihi, tam_url))
            if not pdf_adaylari:
                raise RuntimeError("Hal sayfasinda PDF baglantisi bulunamadi.")
            pdf_adaylari.sort(reverse=True)
            pdf_tarihi, pdf_url = pdf_adaylari[0]
            if pdf_tarihi == datetime.min.date():
                raise RuntimeError("PDF dosya adindan bulten tarihi dogrulanamadi.")
            izin, durum = _robots_izin(context, pdf_url)
            if not izin:
                raise RuntimeError(f"PDF robots kontrolu: {durum}")
            pdf_yanit = context.request.get(pdf_url, timeout=30000)
            if pdf_yanit.status != 200 or "pdf" not in pdf_yanit.headers.get("content-type", "").lower():
                raise RuntimeError(f"PDF indirilemedi: HTTP {pdf_yanit.status}")
            hedef_tarihi = pdf_tarihi if pdf_tarihi != datetime.min.date() else datetime.now().date()
            hedef = DATA / f"hal-{hedef_tarihi.isoformat()}.pdf"
            hedef.write_bytes(pdf_yanit.body())
            time.sleep(2)
            return hedef, pdf_url
        finally:
            context.close()
            browser.close()

def en_yeni_yerel_pdf():
    adaylar = []
    for yol in DATA.glob("hal-*.pdf"):
        es = re.fullmatch(r"hal-(\d{2})-(\d{2})-(\d{4})", yol.stem)
        if es:
            tarih = datetime.strptime("-".join(es.groups()), "%d-%m-%Y").date()
            adaylar.append((tarih, yol))
        else:
            es = re.fullmatch(r"hal-(\d{4})-(\d{2})-(\d{2})", yol.stem)
            if es:
                tarih = datetime.strptime("-".join(es.groups()), "%Y-%m-%d").date()
                adaylar.append((tarih, yol))
    adaylar = [(t, p) for t, p in adaylar if 0 <= (datetime.now().date() - t).days <= MAX_VERI_YASI_GUN]
    return max(adaylar, default=(None, None), key=lambda x: x[0] or datetime.min.date())

def hal_verisi_oku(pdf_yolu=None, kaynak_url=KAYNAK_SAYFA, canli_erisim_raporu=None):
    if pdf_yolu is None:
        _, pdf_yolu = en_yeni_yerel_pdf()
    if pdf_yolu is None or not Path(pdf_yolu).exists():
        raise FileNotFoundError("Son 3 gun icinde tarihli Hal PDF bulunamadi.")
    pdf_yolu = Path(pdf_yolu)
    kayitlar = {}
    simdi = datetime.now(timezone.utc)
    zaman = simdi.strftime("%Y-%m-%dT%H:%M:%SZ")

    with pdfplumber.open(pdf_yolu) as pdf:
        tum_metin = "\n".join(s.extract_text() or "" for s in pdf.pages)
        tarih_eslesme = re.search(r"\d{2}\.\d{2}\.\d{4}", tum_metin)
        if not tarih_eslesme:
            raise ValueError("PDF tarihi bulunamadi.")
        tarih = datetime.strptime(tarih_eslesme.group(), "%d.%m.%Y").date()
        yas = (simdi.date() - tarih).days
        if not 0 <= yas <= MAX_VERI_YASI_GUN:
            raise ValueError(f"Veri tarihi gecersiz/eski: {tarih} ({yas} gun).")

        ters_eslestirme = {
            varyant.strip().casefold(): standart
            for standart, varyantlar in URUNLER.items()
            for varyant in varyantlar
        }
        for sayfa in pdf.pages:
            for tablo in sayfa.extract_tables():
                for satir in tablo:
                    for i in range(len(satir) - 3):
                        ham_ad = (satir[i] or "").strip()
                        standart = ters_eslestirme.get(ham_ad.casefold())
                        if not standart:
                            continue
                        birim = (satir[i + 1] or "").strip().casefold()
                        if birim not in {"kg", "kilogram"}:
                            continue
                        try:
                            minimum = fiyat_donustur(satir[i + 2])
                            maksimum = fiyat_donustur(satir[i + 3])
                            if not 0 < minimum <= maksimum:
                                continue
                            kayitlar[standart] = {
                                "urun": standart,
                                "kaynak_urun": ham_ad,
                                "kategori": "Gıda",
                                "piyasa_min_fiyat": minimum,
                                "piyasa_max_fiyat": maksimum,
                                "piyasa_ort_fiyat": round((minimum + maksimum) / 2, 4),
                                "birim": "TL/kg",
                                "veri_tarihi": tarih.isoformat(),
                                "kaynak": kaynak_url,
                                "uretim_zamani": zaman,
                            }
                        except (ValueError, TypeError):
                            continue

    sonuc = {
        "mesaj_tipi": "piyasa_verisi",
        "uretim_zamani": zaman,
        "ureten_ajan": "ajan-1",
        "arac_izi": {
            "arac": "pdfplumber",
            "ziyaret_edilen_url": [kaynak_url] if kaynak_url else [],
            "yerel_dosya": pdf_yolu.name,
            "veri_modu": "canli_indirilen_pdf" if kaynak_url else "yerel_pdf",
        },
        "sepet_hedefi": len(URUNLER),
        "bulunan_urun_sayisi": len(kayitlar),
        "eksik_urunler": sorted(set(URUNLER) - set(kayitlar)),
        "kayitlar": list(kayitlar.values()),
        "canli_erisim_raporu": canli_erisim_raporu or {"durum": "BILINMIYOR"},
    }
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    icerik = json.dumps(sonuc, ensure_ascii=False, indent=2)
    CIKTI.write_text(icerik, encoding="utf-8")
    arsiv = DATA / "hal-gecmis" / f"{tarih.isoformat()}.json"
    arsiv.parent.mkdir(parents=True, exist_ok=True)
    arsiv.write_text(icerik, encoding="utf-8")
    if len(kayitlar) < 15:
        raise ValueError(f"Sepette yalnizca {len(kayitlar)} urun bulundu; en az 15 gerekli.")
    print(f"BASARILI: {len(kayitlar)}/{len(URUNLER)} urun okundu.")
    print(f"Veri tarihi: {tarih}; cikti: {CIKTI}")
    return sonuc

if __name__ == "__main__":
    try:
        try:
            pdf, pdf_url = guncel_pdf_indir()
            erisim_raporu = {"durum": "CANLI_PDF_INDIRILDI", "url": pdf_url}
        except Exception as hata:
            canli_hata = f"{type(hata).__name__}: {hata}"
            print(f"CANLI PDF ERISIMI BASARISIZ: {canli_hata}")
            tarih, pdf = en_yeni_yerel_pdf()
            pdf_url = None
            erisim_raporu = {
                "durum": "CANLI_ERISIM_BASARISIZ",
                "aciklama": canli_hata,
                "fallback": "SON_3_GUN_YEREL_PDF" if pdf else "BOS_CIKTI",
            }
            if pdf is None:
                rapor = {
                    "mesaj_tipi": "piyasa_verisi",
                    "ureten_ajan": "ajan-1",
                    "uretim_zamani": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "veri_modu": "fallback_bos",
                    "sepet_hedefi": len(URUNLER),
                    "bulunan_urun_sayisi": 0,
                    "eksik_urunler": sorted(URUNLER),
                    "kayitlar": [],
                    "canli_erisim_raporu": erisim_raporu,
                    "not": "Guncel veri indirilemedi; eski fiyat kullanilmadi ve fiyat uydurulmadi.",
                }
                CIKTI.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
                raise RuntimeError("Guncel PDF indirilemedi ve son 3 gun icinde yerel PDF yok.")
        hal_verisi_oku(pdf, pdf_url, erisim_raporu)
    except Exception as hata:
        if not CIKTI.exists():
            CIKTI.write_text(json.dumps({
                "mesaj_tipi": "piyasa_verisi",
                "ureten_ajan": "ajan-1",
                "uretim_zamani": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "veri_modu": "hata",
                "kayitlar": [],
                "canli_erisim_raporu": {
                    "durum": "VERI_URETILEMEDI",
                    "aciklama": f"{type(hata).__name__}: {hata}",
                },
            }, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(f"HATA: {hata}")


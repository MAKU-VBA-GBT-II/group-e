"""RetailE Ajan 1: robots.txt ön kontrolü; veri toplamaz."""
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
from urllib.error import URLError
import json

AJAN = "RetailE-Egitim-Ajan1"
KAYNAKLAR = {
    "Antalya": "https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat",
    "TCMB": "https://www.tcmb.gov.tr/kurlar/today.xml",
    "Cimri": "https://www.cimri.com/market",
}

def kontrol(url):
    p = urlsplit(url)
    adres = f"{p.scheme}://{p.netloc}/robots.txt"
    try:
        with urlopen(Request(adres, headers={"User-Agent": AJAN}), timeout=20) as r:
            if r.status != 200 or "html" in r.headers.get("Content-Type", "").lower():
                return "DOGRULANAMADI"
            metin = r.read(512000).decode("utf-8-sig", errors="replace")
        if not any(s.strip().lower().startswith("user-agent:") for s in metin.splitlines()):
            return "DOGRULANAMADI"
        parser = RobotFileParser()
        parser.parse(metin.splitlines())
        return "ROBOTS_UYGUN" if parser.can_fetch(AJAN, url) else "ROBOTS_ENGELLI"
    except (URLError, OSError, ValueError) as hata:
        return f"DOGRULANAMADI: {hata}"

if __name__ == "__main__":
    sonuc = {}
    for ad, url in KAYNAKLAR.items():
        sonuc[ad] = {"url": url, "robots": kontrol(url),
                     "canli_toplama": False,
                     "not": "Kullanim kosullari ayrica dogrulanmali" if ad != "Cimri"
                     else "Kullanim kisitlari nedeniyle devre disi"}
    print(json.dumps(sonuc, ensure_ascii=False, indent=2))

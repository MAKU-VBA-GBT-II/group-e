
import json
import time
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin, urlparse

from playwright.sync_api import sync_playwright

import ajan1_hal
import ajan1_dogrulama

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

URL = "https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat"


def canli_veri_al():

    with sync_playwright() as p:

        browser = p.chromium.launch(headless=False)

        try:
            page = browser.new_page()

            page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=30000
            )

            # Yalnızca bugünün tarihi aranır.
            tarih = datetime.now().date()

            print("Aranan tarih:", tarih)

            page.locator('input[type="date"]').fill(
                tarih.isoformat()
            )

            with page.expect_response(
                lambda r: "GetGunlukHalFiyatPdf" in r.url,
                timeout=15000
            ) as cevap:

                page.get_by_text(
                    "Filtrele", exact=True
                ).click()

            response = cevap.value

            if response.status != 200:
                raise RuntimeError("Web erisim hatasi")

            sonuc = response.json().get("d") or {}

            pdf_yolu = sonuc.get("PdfUrl")
            pdf_tarihi = sonuc.get("PdfDate")

            if not pdf_yolu:
                raise RuntimeError(
                    f"{tarih} tarihli fiyat listesi bulunamadi."
                )

            gercek_tarih = datetime.strptime(
                pdf_tarihi, "%d.%m.%Y"
            ).date()

            if gercek_tarih != tarih:
                raise ValueError(
                    "PDF tarihi aranan tarihle uyusmuyor."
                )

            pdf_url = urljoin(URL, pdf_yolu)

            if urlparse(pdf_url).netloc != urlparse(URL).netloc:
                raise ValueError("Beklenmeyen kaynak")

            time.sleep(5)

            pdf = page.request.get(
                pdf_url,
                timeout=30000
            )

            if pdf.status != 200:
                raise RuntimeError("PDF indirilemedi")

            icerik = pdf.body()

            if not icerik.startswith(b"%PDF-"):
                raise ValueError("Gecersiz PDF")

            dosya = DATA / (
                f"hal-{tarih.strftime('%d-%m-%Y')}.pdf"
            )

            dosya.write_bytes(icerik)

            ajan1_hal.PDF = dosya
            ajan1_hal.hal_verisi_oku()

            cikti = DATA / "ajan1-hal-cikti.json"

            veri = json.loads(
                cikti.read_text(encoding="utf-8")
            )

            veri["arac_izi"].update({
                "arac": "Playwright + Chromium + pdfplumber",
                "veri_modu": "canli_web",
                "ziyaret_edilen_url": [URL, pdf_url]
            })

            for kayit in veri["kayitlar"]:

                kayit["kaynak"] = pdf_url

                if kayit["veri_tarihi"] != tarih.isoformat():
                    raise ValueError("Veri tarihi uyusmuyor")

            cikti.write_text(
                json.dumps(
                    veri,
                    ensure_ascii=False,
                    indent=2
                ),
                encoding="utf-8"
            )

            ajan1_dogrulama.dogrula()

            print("BASARILI: CANLI WEB VERISI ALINDI")
            return

        finally:
            browser.close()


if __name__ == "__main__":

    try:
        canli_veri_al()

        print("BASARILI: CANLI VERI TOPLAMA TAMAMLANDI")

    except Exception as hata:

        print("HATA: CANLI VERI TOPLAMA BASARISIZ")
        print("HATA DETAYI:", hata)

        raise SystemExit(1)

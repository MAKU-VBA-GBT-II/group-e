"""Antalya hal bültenini Playwright ile canlı kaynaktan alır."""
import json
import time
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from playwright.sync_api import sync_playwright

import ajan1_hal
import ajan1_dogrulama

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
URL = "https://gezipanel.antalya.bel.tr/hal-gunluk-fiyat"
AJAN = "RetailE-Egitim-Ajan1"


def _aday_tarihler(bugun=None):
    """Bugünden geriye doğru, en fazla üç günlük yaşa izin veren tarihleri üretir."""
    bugun = bugun or datetime.now().date()
    return [bugun - timedelta(days=gun) for gun in range(4)]


def _robots_izin_kontrol(request_context, hedef_url, onbellek):
    """robots.txt dosyasini alan adi basina bir kez indirip her URL icin denetler."""
    ayrinti = urlparse(hedef_url)
    kok = f"{ayrinti.scheme}://{ayrinti.netloc}"
    if kok not in onbellek:
        robots_url = f"{kok}/robots.txt"
        yanit = request_context.get(robots_url, timeout=15000)
        if yanit.status == 404:
            # RFC 9309: 4xx "unavailable" yaniti; robots.txt yoksa
            # crawler kaynaklara erismeye devam edebilir.
            parser = RobotFileParser()
            parser.set_url(robots_url)
            parser.parse([])
        elif yanit.status == 200:
            parser = RobotFileParser()
            parser.set_url(robots_url)
            parser.parse(yanit.text().splitlines())
        else:
            # 5xx / ag hatalari ve beklenmeyen yanitlarda fail-closed.
            raise RuntimeError(
                f"robots.txt dogrulanamadi (HTTP {yanit.status}); "
                "fail-closed geregi islem durduruldu."
            )
        onbellek[kok] = (parser, yanit.status)

    parser, robots_status = onbellek[kok]
    if not parser.can_fetch(AJAN, hedef_url):
        raise PermissionError(f"robots.txt erisimi engelliyor: {hedef_url}")
    return "ROBOTS_404_YOK_ERISIM_IZINLI" if robots_status == 404 else "ROBOTS_UYGUN"


def canli_veri_al():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context()
            page = context.new_page()
            robots_cache = {}
            robots_durumlari = {}

            robots_durumlari["hal_sayfasi"] = _robots_izin_kontrol(
                context.request, URL, robots_cache
            )
            page.goto(URL, wait_until="domcontentloaded", timeout=30000)

            bulunan = None
            for tarih in _aday_tarihler():
                print("Kontrol edilen bülten tarihi:", tarih)
                page.locator('input[type="date"]').fill(tarih.isoformat())

                with page.expect_response(
                    lambda r: "GetGunlukHalFiyatPdf" in r.url,
                    timeout=15000
                ) as cevap:
                    page.get_by_text("Filtrele", exact=True).click()

                response = cevap.value
                if response.status != 200:
                    raise RuntimeError(
                        f"Hal bülteni sorgusu başarısız (HTTP {response.status})."
                    )

                sonuc = response.json().get("d") or {}
                pdf_yolu = sonuc.get("PdfUrl")
                pdf_tarihi = sonuc.get("PdfDate")
                if not pdf_yolu or not pdf_tarihi:
                    continue

                gercek_tarih = datetime.strptime(
                    pdf_tarihi, "%d.%m.%Y"
                ).date()
                yas = (datetime.now().date() - gercek_tarih).days
                if gercek_tarih > datetime.now().date() or yas > 3:
                    continue
                if gercek_tarih != tarih:
                    continue

                pdf_url = urljoin(URL, pdf_yolu)
                if urlparse(pdf_url).netloc != urlparse(URL).netloc:
                    raise ValueError("Beklenmeyen PDF kaynak alan adı.")

                robots_durumlari["pdf"] = _robots_izin_kontrol(
                    context.request, pdf_url, robots_cache
                )
                bulunan = (gercek_tarih, pdf_url)
                break

            if bulunan is None:
                raise RuntimeError(
                    "Son üç günün (en fazla 3 günlük yaş) hiçbirinde "
                    "yayımlanmış geçerli hal bülteni bulunamadı."
                )

            tarih, pdf_url = bulunan
            time.sleep(5)  # Kaynağa istekler arasında bekleme uygula.
            pdf = context.request.get(pdf_url, timeout=30000)
            if pdf.status != 200:
                raise RuntimeError(f"PDF indirilemedi (HTTP {pdf.status}).")

            icerik = pdf.body()
            if not icerik.startswith(b"%PDF-"):
                raise ValueError("Kaynak geçerli bir PDF döndürmedi.")

            dosya = DATA / f"hal-{tarih.strftime('%d-%m-%Y')}.pdf"
            dosya.write_bytes(icerik)

            ajan1_hal.hal_verisi_oku(
                dosya,
                pdf_url,
                {"durum": "CANLI_PDF_INDIRILDI", "url": pdf_url}
            )

            cikti = DATA / "ajan1-hal-cikti.json"
            veri = json.loads(cikti.read_text(encoding="utf-8"))
            veri["arac_izi"].update({
                "arac": "Playwright + Chromium + pdfplumber",
                "veri_modu": "canli_web",
                "ziyaret_edilen_url": [URL, pdf_url],
                "robots_txt": robots_durumlari
            })

            for kayit in veri["kayitlar"]:
                kayit["kaynak"] = pdf_url
                if kayit["veri_tarihi"] != tarih.isoformat():
                    raise ValueError("PDF içindeki veri tarihi doğrulanamadı.")

            cikti.write_text(
                json.dumps(veri, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            ajan1_dogrulama.dogrula()
            print(f"BASARILI: {tarih} tarihli canlı bülten alındı.")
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

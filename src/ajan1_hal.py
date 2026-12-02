
import json
import re
import pdfplumber
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "data/hal-01-12-2026.pdf"
CIKTI = ROOT / "data/ajan1-hal-cikti.json"

KAYNAK = (
    "https://gezipanel.antalya.bel.tr/"
    "hal-gunluk-fiyat"
)

URUNLER = {
    "Domates": "Domates",
    "Hıyar": "Salatalık",
    "Biber (Sivri)": "Biber",
    "Elma (Golden)": "Elma"
}


def fiyat_donustur(deger):
    return float(
        deger.replace(".", "").replace(",", ".")
    )


def hal_verisi_oku():
    kayitlar = {}
    simdi = datetime.now(timezone.utc)
    zaman = simdi.strftime("%Y-%m-%dT%H:%M:%SZ")

    with pdfplumber.open(PDF) as pdf:

        metin = pdf.pages[0].extract_text() or ""
        tarih_eslesme = re.search(
            r"\d{2}\.\d{2}\.\d{4}", metin
        )

        if not tarih_eslesme:
            raise ValueError("PDF tarihi bulunamadı.")

        tarih = datetime.strptime(
            tarih_eslesme.group(), "%d.%m.%Y"
        ).date()

        yas = (simdi.date() - tarih).days

        if not 0 <= yas <= 3:
            raise ValueError("Veri tarihi geçersiz veya eski.")

        for sayfa in pdf.pages:
            for tablo in sayfa.extract_tables():
                for satir in tablo:

                    for i in range(len(satir) - 3):

                        urun = (satir[i] or "").strip()

                        if urun not in URUNLER:
                            continue

                        birim = (satir[i + 1] or "").strip()

                        if birim.lower() != "kg":
                            continue

                        try:
                            minimum = fiyat_donustur(
                                satir[i + 2] or ""
                            )
                            maksimum = fiyat_donustur(
                                satir[i + 3] or ""
                            )

                            if not 0 < minimum <= maksimum:
                                continue

                            ad = URUNLER[urun]

                            kayitlar[ad] = {
                                "urun": ad,
                                "kategori": "Gıda",
                                "piyasa_min_fiyat": minimum,
                                "piyasa_max_fiyat": maksimum,
                                "birim": "TL/kg",
                                "veri_tarihi": tarih.isoformat(),
                                "kaynak": KAYNAK,
                                "uretim_zamani": zaman
                            }

                        except (ValueError, TypeError):
                            continue

    eksik = set(URUNLER.values()) - set(kayitlar)

    if eksik:
        raise ValueError(
            f"Eksik ürünler: {sorted(eksik)}"
        )

    sonuc = {
        "mesaj_tipi": "piyasa_verisi",
        "uretim_zamani": zaman,
        "ureten_ajan": "ajan-1",
        "arac_izi": {
            "arac": "pdfplumber",
            "ziyaret_edilen_url": [],
            "yerel_dosya": PDF.name,
            "veri_modu": "yerel_pdf"
        },
        "kayitlar": list(kayitlar.values())
    }

    with open(CIKTI, "w", encoding="utf-8") as dosya:
        json.dump(
            sonuc, dosya,
            ensure_ascii=False, indent=2
        )

    print(f"BASARILI: {len(kayitlar)} urun okundu.")
    print(f"Veri tarihi: {tarih}")
    print(f"Cikti: {CIKTI}")


if __name__ == "__main__":
    try:
        hal_verisi_oku()
    except Exception as hata:
        raise SystemExit(f"HATA: {hata}")

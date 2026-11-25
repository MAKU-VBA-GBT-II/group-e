"""
RetailE - Çok Ajanlı Şirket Programı (Duyuru 10) Perakende Satış ve Stok Simülasyon Betiği
Web kaynaklarıyla (Hal, Cimri Market, TCMB) eşleşen alanlar üretir ve
dışarıdan ürün listesi, il listesi ve fiyat aralığı parametreleri alabilir.
"""

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import random
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_FILE = DATA_DIR / "perakende-satislari-cok-ajanli.csv"

SUTUNLAR = [
    "satis_id",
    "tarih",
    "urun",
    "kategori",
    "adet",
    "birim_fiyat",
    "piyasa_min_fiyat",
    "piyasa_max_fiyat",
    "toplam_tutar",
    "magaza",
    "kaynak_url",
]

VARSAYILAN_MAGAZALAR = ["Burdur", "Antalya", "Isparta", "Konya Merkez"]

# Web kaynaklarıyla eşleşen ürün kataloğu: (urun, kategori, min_fiyat, max_fiyat, kaynak_url)
WEB_URUN_KATALOGU = [
    ("Domates", "Gıda", 22.00, 38.50, "https://www.antalya.bel.tr/hal-fiyatlari"),
    ("Salatalık", "Gıda", 18.00, 32.00, "https://www.antalya.bel.tr/hal-fiyatlari"),
    ("Biber", "Gıda", 28.00, 46.00, "https://www.antalya.bel.tr/hal-fiyatlari"),
    ("Elma", "Gıda", 24.00, 39.00, "https://www.antalya.bel.tr/hal-fiyatlari"),
    ("Zeytinyağı", "Gıda", 390.00, 520.00, "https://www.cimri.com/market"),
    ("Kahve", "Gıda", 110.00, 165.00, "https://www.cimri.com/market"),
    ("Çay", "Gıda", 105.00, 155.00, "https://www.cimri.com/market"),
    ("Şampuan", "Kozmetik", 145.00, 230.00, "https://www.cimri.com/market"),
    ("Yüz Kremi", "Kozmetik", 480.00, 720.00, "https://www.cimri.com/market"),
    ("Diş Macunu", "Kozmetik", 75.00, 130.00, "https://www.cimri.com/market"),
    ("Termos", "Ev ve Yaşam", 450.00, 680.00, "https://www.cimri.com/market"),
    ("Tava", "Ev ve Yaşam", 620.00, 950.00, "https://www.cimri.com/market"),
    ("Kulaklık", "Elektronik", 380.00, 590.00, "https://www.cimri.com/market"),
    ("Powerbank", "Elektronik", 720.00, 1050.00, "https://www.cimri.com/market"),
]


def veri_uret(
    kayit_sayisi: int = 150,
    baslangic_tarihi: str = "2026-11-18",
    bitis_tarihi: str = "2026-11-25",
    seed: int = 42,
    urun_listesi: list[str] | None = None,
    il_listesi: list[str] | None = None,
    min_fiyat: float | None = None,
    max_fiyat: float | None = None,
) -> pd.DataFrame:
    baslangic = datetime.strptime(baslangic_tarihi, "%Y-%m-%d")
    bitis = datetime.strptime(bitis_tarihi, "%Y-%m-%d")
    if baslangic > bitis:
        raise ValueError(
            f"Geçersiz tarih aralığı: Başlangıç tarihi ({baslangic_tarihi}) bitiş tarihinden ({bitis_tarihi}) sonra olamaz."
        )

    if min_fiyat is not None and max_fiyat is not None and min_fiyat > max_fiyat:
        raise ValueError(
            f"Geçersiz fiyat aralığı: min_fiyat ({min_fiyat}) max_fiyat ({max_fiyat}) değerinden büyük olamaz."
        )

    random.seed(seed)
    toplam_gun = (bitis - baslangic).days
    magazalar = il_listesi if il_listesi else VARSAYILAN_MAGAZALAR

    aktif_katalog = []
    if urun_listesi:
        katalog_sozluk = {u[0].lower(): u for u in WEB_URUN_KATALOGU}
        for u_adi in urun_listesi:
            temiz_ad = u_adi.strip()
            if not temiz_ad:
                continue
            if temiz_ad.lower() in katalog_sozluk:
                urun, kat, p_min, p_max, url = katalog_sozluk[temiz_ad.lower()]
            else:
                urun, kat, p_min, p_max, url = (
                    temiz_ad,
                    "Genel Perakende",
                    min_fiyat if min_fiyat is not None else 50.00,
                    max_fiyat if max_fiyat is not None else 500.00,
                    "https://www.cimri.com/market",
                )
            if min_fiyat is not None:
                p_min = min_fiyat
            if max_fiyat is not None:
                p_max = max_fiyat
            aktif_katalog.append((urun, kat, p_min, p_max, url))
    else:
        for urun, kat, p_min, p_max, url in WEB_URUN_KATALOGU:
            eff_min = min_fiyat if min_fiyat is not None else p_min
            eff_max = max_fiyat if max_fiyat is not None else p_max
            if eff_min <= eff_max:
                aktif_katalog.append((urun, kat, eff_min, eff_max, url))

    if not aktif_katalog:
        raise ValueError("Verilen filtrelere uygun ürün kataloğu oluşturulamadı.")

    kayitlar = []
    for i in range(kayit_sayisi):
        satis_id = f"SAT-{i+1:04d}"
        gun_ofset = int(round(i * toplam_gun / max(1, kayit_sayisi - 1)))
        tarih = (baslangic + timedelta(days=gun_ofset)).strftime("%Y-%m-%d")

        urun, kategori, p_min, p_max, kaynak_url = random.choice(aktif_katalog)
        birim_fiyat = round(random.uniform(p_min, p_max), 2)
        adet = random.randint(1, 10)
        toplam_tutar = round(adet * birim_fiyat, 2)
        magaza = random.choice(magazalar)

        kayitlar.append(
            {
                "satis_id": satis_id,
                "tarih": tarih,
                "urun": urun,
                "kategori": kategori,
                "adet": adet,
                "birim_fiyat": f"{birim_fiyat:.2f}",
                "piyasa_min_fiyat": f"{p_min:.2f}",
                "piyasa_max_fiyat": f"{p_max:.2f}",
                "toplam_tutar": f"{toplam_tutar:.2f}",
                "magaza": magaza,
                "kaynak_url": kaynak_url,
            }
        )

    return pd.DataFrame(kayitlar, columns=SUTUNLAR)


def main():
    parser = argparse.ArgumentParser(
        description="RetailE Çok Ajanlı Şirket Programı Perakende Satış Simülasyonu"
    )
    parser.add_argument("--kayit-sayisi", type=int, default=150, help="Üretilecek kayıt sayısı")
    parser.add_argument("--baslangic-tarihi", type=str, default="2026-11-18", help="Başlangıç tarihi (YYYY-MM-DD)")
    parser.add_argument("--bitis-tarihi", type=str, default="2026-11-25", help="Bitiş tarihi (YYYY-MM-DD)")
    parser.add_argument("--seed", type=int, default=42, help="Rastgelelik için seed değeri")
    parser.add_argument(
        "--urunler",
        type=str,
        default=None,
        help="Virgülle ayrılmış ürün listesi (örn: 'Domates,Zeytinyağı,Kahve')",
    )
    parser.add_argument(
        "--iller",
        type=str,
        default=None,
        help="Virgülle ayrılmış mağaza il listesi (örn: 'Antalya,Burdur')",
    )
    parser.add_argument("--min-fiyat", type=float, default=None, help="Dışarıdan alt birim fiyat sınırı (TL)")
    parser.add_argument("--max-fiyat", type=float, default=None, help="Dışarıdan üst birim fiyat sınırı (TL)")
    parser.add_argument("--cikti", type=str, default=str(OUTPUT_FILE), help="Çıktı dosya yolu")

    args = parser.parse_args()

    urun_listesi = args.urunler.split(",") if args.urunler else None
    il_listesi = [x.strip() for x in args.iller.split(",") if x.strip()] if args.iller else None

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df = veri_uret(
        kayit_sayisi=args.kayit_sayisi,
        baslangic_tarihi=args.baslangic_tarihi,
        bitis_tarihi=args.bitis_tarihi,
        seed=args.seed,
        urun_listesi=urun_listesi,
        il_listesi=il_listesi,
        min_fiyat=args.min_fiyat,
        max_fiyat=args.max_fiyat,
    )

    cikti_yolu = Path(args.cikti)
    df.to_csv(cikti_yolu, index=False, lineterminator="\n")
    print(f"Başarılı: {len(df)} kayıt üretildi -> {cikti_yolu}")


if __name__ == "__main__":
    main()
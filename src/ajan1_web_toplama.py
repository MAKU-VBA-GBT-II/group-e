from pathlib import Path
from datetime import datetime
import ajan1_hal

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def tarih_al(dosya):
    return datetime.strptime(
        dosya.stem, "hal-%d-%m-%Y"
    ).date()


def veri_topla():
    bugun = datetime.now().date()
    dosyalar = []

    for dosya in DATA.glob("hal-*.pdf"):
        try:
            tarih = tarih_al(dosya)
            fark = (bugun - tarih).days

            if 0 <= fark <= 3:
                dosyalar.append((tarih, dosya))

        except ValueError:
            continue

    dosyalar.sort(reverse=True)

    for tarih, dosya in dosyalar:
        try:
            print("Kontrol edilen dosya:", dosya.name)

            ajan1_hal.PDF = dosya
            ajan1_hal.hal_verisi_oku()

            print("BASARILI: Veri hazir.")
            return

        except Exception as hata:
            print("HATA:", hata)
            print("Yedek dosya deneniyor...")

    raise SystemExit("HATA: Gecerli fiyat verisi bulunamadi.")


if __name__ == "__main__":
    veri_topla()
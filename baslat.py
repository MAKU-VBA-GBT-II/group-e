#!/usr/bin/env python3
"""RetailE (Grup E) — Tek Komutlu Capraz-OS Baslatici (Windows / macOS / Linux).

Kullanim:
  python baslat.py               # Ilk calismada .venv + bagimlilik + Chromium kurar, web arayuzunu acar
  python baslat.py --sadece-kur  # Arayuzu acmadan yalniz kurulum ve ortam dogrulamasi yapar
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

KOK_DIZIN = Path(__file__).resolve().parent
VENV_DIZIN = KOK_DIZIN / ".venv"
ISARET_DOSYASI = VENV_DIZIN / ".kurulum_tamam"


def venv_python_yolu() -> Path:
    if os.name == "nt":
        return VENV_DIZIN / "Scripts" / "python.exe"
    return VENV_DIZIN / "bin" / "python"


def komut_calistir(komut: list[str], env: dict[str, str]):
    print(f"[CALISTIRILIYOR] {' '.join(str(k) for k in komut)}")
    subprocess.run(komut, cwd=str(KOK_DIZIN), env=env, check=True)


def ortami_hazirla(zorla_kur: bool = False) -> Path:
    py_yol = venv_python_yolu()
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"

    if not py_yol.exists():
        print("[1/3] Izole sanal ortam (.venv) olusturuluyor...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIZIN)], cwd=str(KOK_DIZIN), check=True)

    if zorla_kur or not ISARET_DOSYASI.exists():
        req_dosyasi = KOK_DIZIN / "requirements.txt"
        if req_dosyasi.exists():
            print("[2/3] Python bagimliliklari (requirements.txt) kuruluyor...")
            komut_calistir([str(py_yol), "-m", "pip", "install", "--upgrade", "pip"], env)
            komut_calistir([str(py_yol), "-m", "pip", "install", "-r", str(req_dosyasi)], env)

        print("[3/3] Playwright Chromium tarayici bileseni kontrol ediliyor...")
        try:
            komut_calistir([str(py_yol), "-m", "playwright", "install", "chromium"], env)
        except subprocess.CalledProcessError as exc:
            print(f"[UYARI] Playwright Chromium kurulumu uyari verdi (cevrimdisi ortam olabilir): {exc}")

        ISARET_DOSYASI.write_text("ok\n", encoding="utf-8")
        print("[TAMAM] Kurulum ve ortam dogrulamasi basariyla tamamlandi.")
    else:
        print("[HAZIR] Mevcut .venv kurulumu bulundu, kurulum adimi atlandi.")

    return py_yol


def main():
    parser = argparse.ArgumentParser(description="RetailE Capraz-OS Baslatici")
    parser.add_argument(
        "--sadece-kur",
        "--setup-only",
        dest="sadece_kur",
        action="store_true",
        help="Arayuzu acmadan yalnizca .venv ve bagimlilik kurulumunu tamamlar.",
    )
    parser.add_argument(
        "--yeniden-kur",
        action="store_true",
        help="Kurulum isaretini yoksayarak paketleri yeniden kurar.",
    )
    args, kalan_argumanlar = parser.parse_known_args()

    py_yol = ortami_hazirla(zorla_kur=args.yeniden_kur)

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    venv_bin = str(py_yol.parent)
    env["PATH"] = venv_bin + os.pathsep + env.get("PATH", "")

    komut_calistir(
        [str(py_yol), "-c", "import sys; print('Python:', sys.version.split()[0], '| UTF8:', sys.flags.utf8_mode)"],
        env,
    )

    if args.sadece_kur:
        print("[CIKIS] --sadece-kur tamamlandi.")
        return

    hedef_betik = KOK_DIZIN / "src" / "arayuz_web.py"
    if not hedef_betik.exists():
        raise FileNotFoundError(f"Web arayuzu bulunamadi: {hedef_betik}")

    print(f"[BASLATILIYOR] {hedef_betik.name} aciliyor...")
    sonuc = subprocess.run([str(py_yol), str(hedef_betik), *kalan_argumanlar], cwd=str(KOK_DIZIN), env=env)
    sys.exit(sonuc.returncode)


if __name__ == "__main__":
    main()
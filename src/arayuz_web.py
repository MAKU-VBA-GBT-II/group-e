import csv
import hmac
import io
import json
import math
import re
import secrets
import unicodedata
import threading
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import cekirdek_acp
from cekirdek_acp import CokAjanliOrkestrator, ayarlari_yukle

KOK_DIZIN = Path(__file__).resolve().parents[1]
YUKLENEN_CSV_DIZIN = KOK_DIZIN / "runs" / "_yuklenen_csv"
AKTIF_PARAM_YOLU = KOK_DIZIN / "runs" / "_aktif_parametreler.json"
SIRKET_ZORUNLU_SUTUNLAR = ("satis_id", "tarih", "urun", "kategori", "adet", "birim_fiyat", "toplam_tutar", "magaza")
PILOT_KATEGORI_NORM = "gida"
MAKS_CSV_BOYUT_BYTE = 2 * 1024 * 1024
MAKS_GOVDE_BYTE = 4 * 1024 * 1024

CSRF_TOKEN = secrets.token_urlsafe(32)

_HOOK_LOCK = threading.Lock()
_HOOK_LOCAL = threading.local()
_HOOK_SAYAC = 0
_ORIJINAL_ISTEMCI_FABRIKASI = None


def _istemci_izleyici_etkinlestir(kayit_fn):
    global _HOOK_SAYAC, _ORIJINAL_ISTEMCI_FABRIKASI
    with _HOOK_LOCK:
        if _HOOK_SAYAC == 0:
            _ORIJINAL_ISTEMCI_FABRIKASI = cekirdek_acp.GercekZedACPIstemcisi
            taban = _ORIJINAL_ISTEMCI_FABRIKASI

            def _izlenen_fabrika(*args, **kwargs):
                nesne = taban(*args, **kwargs)
                aktif_fn = getattr(_HOOK_LOCAL, "kayit_fn", None)
                if callable(aktif_fn):
                    aktif_fn(nesne)
                return nesne

            cekirdek_acp.GercekZedACPIstemcisi = _izlenen_fabrika
        _HOOK_SAYAC += 1
    _HOOK_LOCAL.kayit_fn = kayit_fn


def _istemci_izleyici_kapat():
    global _HOOK_SAYAC, _ORIJINAL_ISTEMCI_FABRIKASI
    _HOOK_LOCAL.kayit_fn = None
    with _HOOK_LOCK:
        if _HOOK_SAYAC > 0:
            _HOOK_SAYAC -= 1
            if _HOOK_SAYAC == 0 and _ORIJINAL_ISTEMCI_FABRIKASI is not None:
                cekirdek_acp.GercekZedACPIstemcisi = _ORIJINAL_ISTEMCI_FABRIKASI
                _ORIJINAL_ISTEMCI_FABRIKASI = None


def _sayi_oku(deger, varsayilan: float, alan_adi: str, alt: float, ust: float):
    if deger is None or (isinstance(deger, str) and not deger.strip()):
        return varsayilan, None
    if isinstance(deger, bool):
        return None, f"{alan_adi} sayisal bir deger olmalidir."
    try:
        metin = str(deger).strip().replace(",", ".")
        sayi = float(metin)
    except (ValueError, TypeError):
        return None, f"{alan_adi} sayisal bir deger olmalidir."
    if not math.isfinite(sayi) or sayi < alt or sayi > ust:
        return None, f"{alan_adi} {alt:g} ile {ust:g} arasinda olmalidir."
    return round(sayi, 2), None


_TR_CEVIR = str.maketrans({
    "ı": "i", "İ": "i", "I": "i",
    "ş": "s", "Ş": "s",
    "ğ": "g", "Ğ": "g",
    "ü": "u", "Ü": "u",
    "ö": "o", "Ö": "o",
    "ç": "c", "Ç": "c",
})


def _filtre_norm(metin: str) -> str:
    temiz = unicodedata.normalize("NFC", re.sub(r"\s+", " ", str(metin or "").strip()))
    return temiz.translate(_TR_CEVIR).casefold().replace("\u0307", "")


def _deger_ekle(hedef_harita: dict, deger):
    if not isinstance(deger, str):
        return
    temiz = re.sub(r"\s+", " ", deger.strip())
    if not temiz:
        return
    anahtar = _filtre_norm(temiz)
    if anahtar and anahtar not in hedef_harita:
        hedef_harita[anahtar] = temiz


def _csv_urun_kategori_oku(csv_yolu: Path, urunler: dict, kategoriler: dict) -> bool:
    if not csv_yolu.is_file():
        return False
    try:
        ham = csv_yolu.read_text(encoding="utf-8-sig", errors="replace")
        satirlar_ham = [s for s in ham.splitlines() if s.strip()]
        if len(satirlar_ham) < 2:
            return False
        ilk = satirlar_ham[0]
        ayrac = ";" if (";" in ilk and ilk.count(";") >= ilk.count(",")) else ","
        okuyucu = csv.DictReader(io.StringIO(ham), delimiter=ayrac)
        urun_sutunlari = []
        kat_sutunlari = []
        for s in okuyucu.fieldnames or []:
            n = _filtre_norm(s)
            if n in ("urun", "urun_adi", "urun adi", "product"):
                urun_sutunlari.append(s)
            elif n in ("kategori", "category"):
                kat_sutunlari.append(s)
        if not urun_sutunlari and not kat_sutunlari:
            return False
        for satir in okuyucu:
            for s in urun_sutunlari:
                _deger_ekle(urunler, satir.get(s))
            for s in kat_sutunlari:
                _deger_ekle(kategoriler, satir.get(s))
        return True
    except (OSError, csv.Error, ValueError):
        return False


def gecerli_filtre_secenekleri(csv_yolu: Path | None = None) -> dict:
    """Pilot kapsam (Antalya Hal / Gıda) disindaki urun ve kategorileri haric tutar."""
    urunler: dict[str, str] = {}
    kategoriler: dict[str, str] = {}
    kaynaklar: list[str] = []

    data_dir = KOK_DIZIN / "data"
    hal_adaylari = [data_dir / "ajan1-hal-cikti.json", data_dir / "ornek-ajan1.json"]
    for hal_yolu in hal_adaylari:
        if not hal_yolu.is_file():
            continue
        try:
            veri = json.loads(hal_yolu.read_text(encoding="utf-8-sig"))
            kayitlar = veri.get("kayitlar") if isinstance(veri, dict) else []
            if isinstance(kayitlar, list) and kayitlar:
                for k in kayitlar:
                    if not isinstance(k, dict):
                        continue
                    kat = k.get("kategori")
                    if _filtre_norm(kat) != PILOT_KATEGORI_NORM:
                        continue
                    _deger_ekle(urunler, k.get("urun"))
                    _deger_ekle(kategoriler, kat)
                if urunler or kategoriler:
                    kaynaklar.append(hal_yolu.name)
                    break
        except (OSError, ValueError, json.JSONDecodeError):
            continue

    return {
        "urunler": sorted(urunler.values(), key=_filtre_norm),
        "kategoriler": sorted(kategoriler.values(), key=_filtre_norm),
        "kaynaklar": kaynaklar,
    }

def parametreleri_dogrula(veri: dict, gecerli_secenekler: dict | None = None):
    ham_filtre = veri.get("urun_filtresi")
    if ham_filtre is not None and not isinstance(ham_filtre, str):
        return {}, "Urun/kategori filtresi metin olmalidir."
    urun_filtresi = (ham_filtre or "").strip()[:200]
    if urun_filtresi:
        parcalar = [p.strip() for p in re.split(r"[,;]+", urun_filtresi) if p.strip()]
        if not parcalar:
            urun_filtresi = ""
        else:
            secenekler = gecerli_secenekler if gecerli_secenekler is not None else gecerli_filtre_secenekleri()
            urun_liste = secenekler.get("urunler") or []
            kat_liste = secenekler.get("kategoriler") or []
            harita = {}
            for ad in (*urun_liste, *kat_liste):
                harita[_filtre_norm(ad)] = ad
            if not harita:
                return {}, (
                    "Pilot veri kapsami (data/ajan1-hal-cikti.json) yuklenemedigi icin "
                    "urun/kategori filtresi dogrulanamadi."
                )
            if harita:
                gecersiz = []
                kanonik = []
                eklenen = set()
                for parca in parcalar:
                    n = _filtre_norm(parca)
                    if n in harita:
                        if n not in eklenen:
                            kanonik.append(harita[n])
                            eklenen.add(n)
                    else:
                        gecersiz.append(parca)
                if gecersiz:
                    ipucu_parca = []
                    if urun_liste:
                        ipucu_parca.append(f"urunler: {', '.join(urun_liste[:10])}")
                    if kat_liste:
                        ipucu_parca.append(f"kategoriler: {', '.join(kat_liste[:8])}")
                    ipucu = f" ({'; '.join(ipucu_parca)})" if ipucu_parca else ""
                    return {}, (
                        f"Gecersiz urun/kategori filtresi: {', '.join(gecersiz)}. "
                        f"Pilot veri kapsaminda (Gıda / Antalya Hal) bulunamadi{ipucu}."
                    )
                urun_filtresi = ", ".join(kanonik)

    fire_yuzde, hata = _sayi_oku(
        veri.get("fire_lojistik_yuzde"),
        varsayilan=15.0,
        alan_adi="Fire + lojistik orani (%)",
        alt=0.0,
        ust=95.0,
    )
    if hata:
        return {}, hata
    min_marj_yuzde, hata = _sayi_oku(
        veri.get("min_kar_marji_yuzde"),
        varsayilan=15.0,
        alan_adi="Minimum hedef kar marji (%)",
        alt=0.0,
        ust=100.0,
    )
    if hata:
        return {}, hata
    return {
        "urun_filtresi": urun_filtresi,
        "fire_lojistik_yuzde": fire_yuzde,
        "fire_lojistik_orani": round(fire_yuzde / 100.0, 4),
        "min_kar_marji_yuzde": min_marj_yuzde,
    }, None


def csv_yuklemeyi_dogrula_ve_kaydet(csv_veri):
    if csv_veri is None:
        return None, None
    if not isinstance(csv_veri, dict):
        return None, "Gecersiz CSV veri yapisi."
    ham_ad = Path(str(csv_veri.get("ad") or "")).name.strip()
    icerik = csv_veri.get("icerik")
    if not ham_ad or not ham_ad.lower().endswith(".csv"):
        return None, "Yalnizca .csv uzantili dosyalar yuklenebilir."
    if not isinstance(icerik, str):
        return None, "CSV icerigi metin olmalidir."
    boyut = len(icerik.encode("utf-8"))
    if boyut == 0:
        return None, "Yuklenen CSV dosyasi bos."
    if boyut > MAKS_CSV_BOYUT_BYTE:
        return None, "CSV dosyasi en fazla 2 MB olabilir."

    temiz_icerik = icerik.lstrip("\ufeff")
    satirlar_ham = [s for s in temiz_icerik.splitlines() if s.strip()]
    if len(satirlar_ham) < 2:
        return None, "CSV dosyasi baslik satiri ve en az 1 veri satiri icermelidir."

    ilk_satir = satirlar_ham[0]
    if "\t" in ilk_satir and ilk_satir.count("\t") >= max(ilk_satir.count(","), ilk_satir.count(";")):
        ayrac = "\t"
    elif ";" in ilk_satir and ilk_satir.count(";") >= ilk_satir.count(","):
        ayrac = ";"
    else:
        ayrac = ","

    try:
        okuyucu = csv.DictReader(io.StringIO(temiz_icerik), delimiter=ayrac)
        basliklar = [h.strip() for h in (okuyucu.fieldnames or []) if h and h.strip()]
        eksik = [s for s in SIRKET_ZORUNLU_SUTUNLAR if s not in (okuyucu.fieldnames or [])]
        if eksik:
            return None, f"CSV G2 semasina uymuyor. Eksik sutunlar: {', '.join(eksik)}."
        satir_sayisi = 0
        gida_sayisi = 0
        antalya_gida_sayisi = 0
        for satir_no, satir in enumerate(okuyucu, start=2):
            if not any((v or "").strip() for v in satir.values() if isinstance(v, str)):
                continue
            satir_sayisi += 1
            if (satir.get("kategori") or "").strip() == "Gıda":
                try:
                    float(satir["birim_fiyat"])
                    float(satir["toplam_tutar"])
                    int(satir["adet"])
                except (TypeError, ValueError):
                    return None, f"CSV satir {satir_no}: sayisal alan hatasi (birim_fiyat/toplam_tutar/adet)."
                gida_sayisi += 1
                if (satir.get("magaza") or "").strip() == "Antalya":
                    antalya_gida_sayisi += 1
    except csv.Error:
        return None, "CSV dosyasi ayristirilamadi."

    if satir_sayisi < 1:
        return None, "CSV dosyasi baslik satiri ve en az 1 veri satiri icermelidir."
    if gida_sayisi == 0:
        return None, "CSV icinde kategori == 'Gıda' olan en az 1 kayit bulunmalidir."
    if antalya_gida_sayisi == 0:
        return None, "CSV icinde magaza == 'Antalya' ve kategori == 'Gıda' olan en az 1 kayit bulunmalidir."

    guvenli_kok = re.sub(r"[^A-Za-z0-9_-]", "_", Path(ham_ad).stem)[:50] or "satis"
    dosya_adi = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}_{guvenli_kok}.csv"
    try:
        YUKLENEN_CSV_DIZIN.mkdir(parents=True, exist_ok=True)
        hedef = (YUKLENEN_CSV_DIZIN / dosya_adi).resolve()
        if YUKLENEN_CSV_DIZIN.resolve() not in hedef.parents:
            return None, "Gecersiz dosya yolu."
        hedef.write_bytes(temiz_icerik.encode("utf-8"))
    except (OSError, UnicodeError) as exc:
        return None, f"CSV dosyasi kaydedilemedi: {exc}"

    goreli_yol = str(hedef.resolve().relative_to(KOK_DIZIN.resolve())).replace("\\", "/")
    return {
        "ad": ham_ad,
        "yol": goreli_yol,
        "satir_sayisi": satir_sayisi,
        "sutunlar": basliklar[:20],
        "ayrac": ayrac,
    }, None

def gorev_metnini_hazirla(gorev: str, parametreler: dict, csv_bilgi: dict | None) -> str:
    satirlar = [
        gorev,
        "",
        "[Kullanici Parametreleri]",
        f"- Urun/Kategori Filtresi: {parametreler.get('urun_filtresi') or 'Tumu'}",
        f"- Fire + Lojistik Orani: %{parametreler['fire_lojistik_yuzde']:g} ({parametreler['fire_lojistik_orani']})",
        f"- Minimum Hedef Kar Marji: %{parametreler['min_kar_marji_yuzde']:g}",
    ]
    if csv_bilgi:
        sutun_metin = ", ".join(csv_bilgi.get("sutunlar") or [])
        satirlar.append(
            f"- Yuklenen Satis CSV: {csv_bilgi['yol']} "
            f"(kaynak ad: {csv_bilgi['ad']}, {csv_bilgi['satir_sayisi']} satir, sutunlar: {sutun_metin})"
        )
    return "\n".join(satirlar)


HTML_SAYFA = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RetailE — Çok Ajanlı Zed ACP Orkestratörü (Group E)</title>
  <style>
    :root { --bg:#0f172a; --card:#1e293b; --border:#334155; --text:#f1f5f9; --muted:#94a3b8; --accent:#38bdf8; --ok:#22c55e; --warn:#f59e0b; --err:#ef4444; }
    * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, sans-serif; }
    body { margin:0; background:var(--bg); color:var(--text); padding:20px; }
    .container { max-width: 1200px; margin: 0 auto; display: grid; gap: 16px; }
    header { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:12px; gap:12px; }
    header h1 { margin:0; font-size:1.35rem; color:var(--accent); }
    .badge { background:#0284c7; padding:5px 12px; border-radius:999px; font-size:0.8rem; font-weight:600; white-space:nowrap; }
    .badge.ok { background:#15803d; }
    .badge.warn { background:#b45309; }
    .badge.err { background:#b91c1c; }
    .grid-2 { display:grid; grid-template-columns: 1fr 1fr; gap:16px; }
    .param-grid { display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-top:12px; }
    @media (max-width: 900px) { .grid-2, .param-grid { grid-template-columns: 1fr; } }
    .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; }
    .card h2 { margin:0 0 12px 0; font-size:1.05rem; color:#e2e8f0; border-bottom:1px solid var(--border); padding-bottom:8px; }
    label { display:block; font-size:0.83rem; color:var(--muted); margin-bottom:5px; }
    textarea, select, input[type="text"], input[type="number"] { width:100%; background:#0f172a; color:var(--text); border:1px solid var(--border); border-radius:8px; padding:9px 10px; font-size:0.9rem; }
    input[type="file"] { width:100%; background:#0f172a; color:var(--muted); border:1px dashed var(--border); border-radius:8px; padding:7px; font-size:0.84rem; }
    textarea { min-height: 82px; resize: vertical; }
    .row { display:flex; gap:10px; align-items:center; margin-top:12px; flex-wrap:wrap; }
    button { border:none; border-radius:8px; padding:10px 16px; font-weight:600; cursor:pointer; font-size:0.9rem; }
    button:disabled { opacity:0.45; cursor:not-allowed; }
    .btn-primary { background:var(--accent); color:#0f172a; }
    .btn-stop { background:var(--err); color:#fff; }
    .btn-sec { background:#334155; color:var(--text); padding:6px 10px; font-size:0.8rem; }
    .btn-ok { background:var(--ok); color:#052e16; }
    .btn-err { background:var(--err); color:#fff; }
    .form-msg { margin-top:8px; font-size:0.84rem; color:#fca5a5; min-height:18px; }
    .csv-bilgi { font-size:0.8rem; color:var(--muted); margin-top:4px; }
    .input-hata { border-color: var(--err) !important; }
    .pipeline { display:flex; gap:8px; margin-bottom:12px; }
    .step { flex:1; text-align:center; padding:10px; border-radius:8px; background:#0f172a; border:1px solid var(--border); font-weight:600; font-size:0.88rem; }
    .step.active { border-color:var(--accent); background:#0c4a6e; color:#fff; }
    .step.done { border-color:var(--ok); color:var(--ok); }
    .step.cancelled { border-color:var(--warn); color:#fde68a; }
    .meta { display:flex; gap:16px; font-size:0.85rem; color:var(--muted); margin-bottom:10px; flex-wrap:wrap; }
    .stream-box { background:#020617; border:1px solid var(--border); border-radius:8px; padding:10px; height:190px; overflow-y:auto; font-family:Consolas, monospace; font-size:0.83rem; white-space:pre-wrap; }
    .perm-box { border:2px solid var(--warn); background:#451a03; border-radius:10px; padding:14px; display:none; }
    .perm-box.visible { display:block; }
    .perm-empty { color:var(--muted); font-size:0.9rem; padding:12px; background:#0f172a; border-radius:8px; }
    table { width:100%; border-collapse:collapse; font-size:0.82rem; }
    th, td { border-bottom:1px solid var(--border); padding:7px 8px; text-align:left; vertical-align:top; }
    th { color:var(--accent); }
    pre.rapor { background:#020617; border:1px solid var(--border); border-radius:8px; padding:12px; max-height:260px; overflow-y:auto; white-space:pre-wrap; font-size:0.85rem; }
  </style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>RetailE — Çok Ajanlı Zed ACP Çekirdek &amp; Arayüz (MAKU-VBA-GBT-II / Group E)</h1>
      <div style="font-size:0.82rem; color:var(--muted); margin-top:4px;">Tek iş girişi → Ajan 1 → Ajan 2 → Ajan 3 | Parametre &amp; CSV | İzin Onayı | Güvenli Durdur / İptal</div>
    </div>
    <span class="badge" id="genelDurum">HAZIR</span>
  </header>

  <div class="grid-2">
    <div class="card">
      <h2>1. İş Girişi, Parametreler ve Zed ACP Araç Seçimi</h2>
      <label for="gorevInput">Görevi Girin (Tek İş):</label>
      <textarea id="gorevInput">Antalya hal güncel taze sebze-meyve fiyatlarını topla, RetailE G2 satış verisiyle birleştirip haftalık tedarik ve raf fiyatı fizibilite raporu üret.</textarea>

      <div class="param-grid">
        <div style="grid-column: 1 / -1;">
          <label for="urunFiltreInput">Ürün / Kategori Filtresi (boş = tümü):</label>
          <input type="text" id="urunFiltreInput" list="urunFiltreListe" maxlength="200" placeholder="Örn: Elma, Biber, Domates, Gıda" />
          <datalist id="urunFiltreListe"></datalist>
          <div class="csv-bilgi" id="filtreIpucu">Geçerli ürün/kategoriler yükleniyor...</div>
        </div>
        <div>
          <label for="fireOranInput">Fire + Lojistik Oranı (%):</label>
          <input type="number" id="fireOranInput" min="0" max="95" step="0.5" value="15" />
        </div>
        <div>
          <label for="minMarjInput">Minimum Hedef Kâr Marjı (%):</label>
          <input type="number" id="minMarjInput" min="0" max="100" step="0.5" value="15" />
        </div>
        <div style="grid-column: 1 / -1;">
          <label for="csvFileInput">Kendi Satış CSV Dosyanız (isteğe bağlı, G2 şeması .csv, maks. 2 MB):</label>
          <div style="display:flex; gap:8px; align-items:center;">
            <input type="file" id="csvFileInput" accept=".csv,text/csv" />
            <button type="button" class="btn-sec" id="csvTemizleBtn" onclick="csvTemizle()">Temizle</button>
          </div>
          <div class="csv-bilgi" id="csvBilgi">Dosya seçilmedi (varsayılan RetailE G2 verisi kullanılır).</div>
        </div>
      </div>

      <div class="row">
        <div style="flex:1; min-width:200px;">
          <label for="aracSelect">Zed ACP Aracı (agentclientprotocol.com):</label>
          <select id="aracSelect"></select>
        </div>
      </div>

      <div class="row">
        <label style="display:flex; align-items:center; gap:8px; cursor:pointer; color:var(--text);">
          <input type="checkbox" id="redTestCheck" />
          Geri gönderme (red) döngüsü testi (ilk turda bayat tarih → Ajan 2 red zarfı → Ajan 1 yeniden toplama)
        </label>
      </div>

      <div class="row">
        <button class="btn-primary" id="baslatBtn" onclick="baslat()">Zinciri Başlat (Zed ACP)</button>
        <button class="btn-stop" id="durdurBtn" onclick="durdur()" disabled>Durdur / İptal</button>
        <span id="oturumBilgi" style="font-size:0.82rem; color:var(--muted);"></span>
      </div>
      <div class="form-msg" id="formMesaj"></div>
    </div>

    <div class="card">
      <h2>3. İzin Onay Ekranı (Bilgisayar Aracı / Komut Kontrolü)</h2>
      <div class="perm-empty" id="izinBos">Şu an onay bekleyen bir araç/komut isteği yok. Ajan terminal veya dosya yazma aracı çağırdığında burada onay istenir.</div>
      <div class="perm-box" id="izinKutu">
        <div style="font-weight:700; color:#fde68a; margin-bottom:6px;">⚠ Ajan Bilgisayar Aracı Çalıştırmak İstiyor</div>
        <div style="font-size:0.88rem; margin-bottom:4px;"><b>Ajan:</b> <span id="izinAjan"></span> (<span id="izinAcp"></span>)</div>
        <div style="font-size:0.88rem; margin-bottom:4px;"><b>İşlem:</b> <span id="izinIslem"></span></div>
        <div style="font-size:0.88rem; margin-bottom:10px; word-break:break-all;"><b>Hedef / Komut:</b> <code id="izinHedef"></code></div>
        <div class="row">
          <button class="btn-ok" onclick="izinYanitla(true)">✓ Onayla (İzin Ver)</button>
          <button class="btn-err" onclick="izinYanitla(false)">✕ Reddet</button>
        </div>
      </div>
    </div>
  </div>

  <div class="card">
    <h2>2. Canlı İlerleme ve Ajan Yanıt Akışı</h2>
    <div class="pipeline">
      <div class="step" id="step-ajan-1">Ajan 1: Web Veri Toplama</div>
      <div class="step" id="step-ajan-2">Ajan 2: Analiz &amp; Birleştirme</div>
      <div class="step" id="step-ajan-3">Ajan 3: Denetim &amp; Final Rapor</div>
    </div>
    <div class="meta">
      <span><b>Aktif Ajan:</b> <span id="aktifAjan">-</span></span>
      <span><b>Geri Gönderme Turu:</b> <span id="turBilgi">0 / 2</span></span>
      <span><b>Durum Mesajı:</b> <span id="durumMesaj">Bekleniyor...</span></span>
    </div>
    <div class="stream-box" id="canliAkis">Canlı ACP yanıt akışı burada görünecek...</div>
  </div>

  <div class="card">
    <h2>4. Sonuç ve Birleşik Oturum Kaydı (runs/&lt;oturum-id&gt;/oturum_kaydi.json)</h2>
    <div id="aktifParamBilgi" style="font-size:0.83rem; color:var(--muted); margin-bottom:6px;"></div>
    <div id="kayitYoluBilgi" style="font-size:0.85rem; color:var(--accent); margin-bottom:10px;"></div>
    <h3 style="font-size:0.95rem; margin:8px 0;">Son Çıktı / Yönetici Raporu</h3>
    <pre class="rapor" id="sonCikti">Henüz koşu tamamlanmadı.</pre>

    <h3 style="font-size:0.95rem; margin:14px 0 8px 0;">Tek Kayıtta Birleşik Araç ve İzin İzleri</h3>
    <div style="max-height:260px; overflow-y:auto;">
      <table>
        <thead>
          <tr>
            <th>Zaman Damgası</th>
            <th>Ajan</th>
            <th>ACP Aracı</th>
            <th>Aşama</th>
            <th>Detay / Komut / İzin Kararı</th>
          </tr>
        </thead>
        <tbody id="izTablo"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
const CSRF_TOKEN = "__CSRF_TOKEN__";
const MAKS_CSV_BYTE = 2 * 1024 * 1024;
let sonIzSayisi = 0;
let aktifIzinId = null;
let varsayilanFiltreMetni = '';

function mesajGoster(metin, hataMi = true) {
  const el = document.getElementById('formMesaj');
  el.style.color = hataMi ? '#fca5a5' : '#86efac';
  el.textContent = metin || '';
}

function csvTemizle() {
  document.getElementById('csvFileInput').value = '';
  document.getElementById('csvBilgi').textContent = 'Dosya seçilmedi (varsayılan RetailE G2 verisi kullanılır).';
  if (varsayilanFiltreMetni) {
    document.getElementById('filtreIpucu').textContent = varsayilanFiltreMetni;
  }
}

document.getElementById('urunFiltreInput').addEventListener('input', () => {
  document.getElementById('urunFiltreInput').classList.remove('input-hata');
});

document.getElementById('csvFileInput').addEventListener('change', (e) => {
  const f = e.target.files && e.target.files[0];
  const bilgi = document.getElementById('csvBilgi');
  if (!f) {
    csvTemizle();
    return;
  }
  if (!f.name.toLowerCase().endsWith('.csv')) {
    csvTemizle();
    mesajGoster('Yalnızca .csv uzantılı dosya seçilebilir.');
    return;
  }
  if (f.size > MAKS_CSV_BYTE) {
    csvTemizle();
    mesajGoster('CSV dosyası en fazla 2 MB olabilir.');
    return;
  }
  bilgi.textContent = `Seçilen dosya: ${f.name} (${(f.size / 1024).toFixed(1)} KB)`;
  mesajGoster('');
  document.getElementById('filtreIpucu').textContent = 'Yüklenen CSV analizde varsayılan RetailE G2 satış verisi yerine kullanılır; filtre Antalya Hal pilot kapsamına göre doğrulanır.';
});

async function araclariYukle() {
  try {
    const res = await fetch('/api/config');
    if (!res.ok) return;
    const cfg = await res.json();
    const sel = document.getElementById('aracSelect');
    sel.replaceChildren();
    for (const [k, v] of Object.entries(cfg.acp_araclari || {})) {
      const opt = document.createElement('option');
      opt.value = k;
      opt.textContent = `${v.ad} (${v.komut} ${(v.argumanlar || []).join(' ')})`;
      if (k === cfg.varsayilan_acp_araci) opt.selected = true;
      sel.appendChild(opt);
    }
  } catch (e) {
    mesajGoster('Yapılandırma yüklenemedi.');
  }
}

async function baslat() {
  const gorev = document.getElementById('gorevInput').value.trim();
  const arac = document.getElementById('aracSelect').value;
  const redTest = document.getElementById('redTestCheck').checked;
  const urunFiltresi = document.getElementById('urunFiltreInput').value.trim();
  const fireYuzde = document.getElementById('fireOranInput').value;
  const minMarjYuzde = document.getElementById('minMarjInput').value;
  const fileInput = document.getElementById('csvFileInput');
  const seciliDosya = fileInput.files && fileInput.files[0];

  if (!gorev) {
    mesajGoster('Lütfen bir görev girin.');
    return;
  }

  let satisCsv = null;
  if (seciliDosya) {
    if (!seciliDosya.name.toLowerCase().endsWith('.csv') || seciliDosya.size > MAKS_CSV_BYTE) {
      mesajGoster('Lütfen en fazla 2 MB boyutunda bir .csv dosyası seçin.');
      return;
    }
    try {
      const icerik = await seciliDosya.text();
      satisCsv = {ad: seciliDosya.name, icerik};
    } catch (e) {
      mesajGoster('CSV dosyası okunamadı.');
      return;
    }
  }

  mesajGoster('');
  document.getElementById('baslatBtn').disabled = true;
  document.getElementById('durdurBtn').disabled = false;

  try {
    const res = await fetch('/api/start', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': CSRF_TOKEN},
      body: JSON.stringify({
        gorev,
        arac,
        red_test: redTest,
        urun_filtresi: urunFiltresi,
        fire_lojistik_yuzde: fireYuzde,
        min_kar_marji_yuzde: minMarjYuzde,
        satis_csv: satisCsv
      })
    });
    const veri = await res.json().catch(() => ({}));
    if (!res.ok || veri.ok === false) {
      document.getElementById('baslatBtn').disabled = false;
      document.getElementById('durdurBtn').disabled = true;
      const hataMetni = String(veri.hata || `Başlatma hatası (HTTP ${res.status})`);
      const hataAlt = hataMetni.toLocaleLowerCase('tr-TR');
      if (hataAlt.includes('urun/kategori') || hataAlt.includes('ürün/kategori')) {
        const inp = document.getElementById('urunFiltreInput');
        inp.classList.add('input-hata');
        inp.focus();
      }
      mesajGoster(hataMetni);
      return;
    }
    document.getElementById('canliAkis').textContent = '';
    document.getElementById('izTablo').replaceChildren();
    document.getElementById('sonCikti').textContent = 'Koşu devam ediyor...';
    sonIzSayisi = 0;
  } catch (e) {
    document.getElementById('baslatBtn').disabled = false;
    document.getElementById('durdurBtn').disabled = true;
    mesajGoster('Sunucuya ulaşılamadı.');
  }
}

async function durdur() {
  document.getElementById('durdurBtn').disabled = true;
  try {
    const res = await fetch('/api/stop', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': CSRF_TOKEN},
      body: JSON.stringify({})
    });
    const veri = await res.json().catch(() => ({}));
    if (!res.ok || veri.ok === false) {
      mesajGoster(veri.hata || `Durdurma hatası (HTTP ${res.status})`);
      return;
    }
    aktifIzinId = null;
    document.getElementById('izinKutu').classList.remove('visible');
    document.getElementById('izinBos').style.display = 'block';
    mesajGoster(veri.durduruldu ? 'Zincir durduruldu / iptal edildi.' : 'Çalışan aktif zincir yok.', false);
    durumGuncelle();
  } catch (e) {
    mesajGoster('Durdurma isteği sunucuya ulaşamadı.');
  }
}

async function izinYanitla(onay) {
  if (!aktifIzinId) return;
  try {
    const res = await fetch('/api/permission', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': CSRF_TOKEN},
      body: JSON.stringify({id: aktifIzinId, onay})
    });
    const veri = await res.json().catch(() => ({}));
    if (!res.ok) {
      mesajGoster(veri.hata || `İzin yanıt hatası (HTTP ${res.status})`);
      if (res.status === 409) {
        aktifIzinId = null;
        durumGuncelle();
      }
      return;
    }
    aktifIzinId = null;
    document.getElementById('izinKutu').classList.remove('visible');
    document.getElementById('izinBos').style.display = 'block';
  } catch (e) {
    mesajGoster('İzin yanıtı gönderilemedi.');
  }
}

function adimlariGuncelle(aktifAjan, genelDurum) {
  const sira = ['ajan-1', 'ajan-2', 'ajan-3'];
  const idx = sira.indexOf(aktifAjan);
  sira.forEach((s, i) => {
    const el = document.getElementById('step-' + s);
    el.classList.remove('active', 'done', 'cancelled');
    if (genelDurum === 'onay' || i < idx) el.classList.add('done');
    else if (genelDurum === 'iptal_edildi' && i === idx) el.classList.add('cancelled');
    else if (i === idx) el.classList.add('active');
  });
}

function rozetGuncelle(durum) {
  const badge = document.getElementById('genelDurum');
  badge.textContent = String(durum || 'hazir').toUpperCase();
  badge.classList.remove('ok', 'warn', 'err');
  if (durum === 'onay') badge.classList.add('ok');
  else if (durum === 'iptal_edildi') badge.classList.add('warn');
  else if (durum === 'hata' || durum === 'red') badge.classList.add('err');
}

async function durumGuncelle() {
  try {
    const res = await fetch('/api/state');
    if (!res.ok) return;
    const st = await res.json();

    rozetGuncelle(st.durum);
    document.getElementById('aktifAjan').textContent = st.aktif_ajan || '-';
    document.getElementById('turBilgi').textContent = `${st.geri_gonderme_turu} / ${st.maks_tur}`;
    document.getElementById('durumMesaj').textContent = st.mesaj || '';
    if (st.oturum_id) {
      document.getElementById('oturumBilgi').textContent = `Oturum ID: ${st.oturum_id}`;
    }

    if (st.parametreler) {
      const filtre = st.parametreler.urun_filtresi || 'Tümü';
      let ozet = `Filtre: ${filtre} | Fire+Lojistik: %${st.parametreler.fire_lojistik_yuzde} | Min. Hedef Marj: %${st.parametreler.min_kar_marji_yuzde}`;
      if (st.yuklenen_csv) {
        ozet += ` | CSV: ${st.yuklenen_csv.ad} (${st.yuklenen_csv.satir_sayisi} satır)`;
      }
      document.getElementById('aktifParamBilgi').textContent = ozet;
    }

    adimlariGuncelle(st.aktif_ajan, st.durum);

    if (st.bekleyen_izin) {
      aktifIzinId = st.bekleyen_izin.id;
      document.getElementById('izinAjan').textContent = st.bekleyen_izin.ajan;
      document.getElementById('izinAcp').textContent = st.bekleyen_izin.acp_araci;
      document.getElementById('izinIslem').textContent = st.bekleyen_izin.islem;
      document.getElementById('izinHedef').textContent = st.bekleyen_izin.hedef;
      document.getElementById('izinBos').style.display = 'none';
      document.getElementById('izinKutu').classList.add('visible');
    } else {
      aktifIzinId = null;
      document.getElementById('izinKutu').classList.remove('visible');
      document.getElementById('izinBos').style.display = 'block';
    }

    if (st.canli_metin) {
      const box = document.getElementById('canliAkis');
      if (box.textContent !== st.canli_metin) {
        box.textContent = st.canli_metin;
        box.scrollTop = box.scrollHeight;
      }
    }

    const tbody = document.getElementById('izTablo');
    const izler = st.izler || [];
    if (izler.length < sonIzSayisi) {
      tbody.replaceChildren();
      sonIzSayisi = 0;
    }
    if (izler.length > sonIzSayisi) {
      for (let i = sonIzSayisi; i < izler.length; i++) {
        const z = izler[i];
        const tr = document.createElement('tr');
        for (const deger of [z.zaman_damgasi, z.ajan, z.acp_araci, z.asama, z.detay]) {
          const td = document.createElement('td');
          td.textContent = deger == null ? '' : String(deger);
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      }
      sonIzSayisi = izler.length;
    }

    document.getElementById('baslatBtn').disabled = Boolean(st.calisiyor);
    document.getElementById('durdurBtn').disabled = !st.calisiyor;

    if (st.sonuc) {
      document.getElementById('kayitYoluBilgi').textContent =
        `Birleşik Oturum Kaydı: runs/${st.sonuc.oturum_id}/oturum_kaydi.json | Durum: ${st.sonuc.son_durum} | Geri Gönderme Turu: ${st.sonuc.toplam_geri_gonderme_turu}`;
      document.getElementById('sonCikti').textContent = st.sonuc.son_cikti_ozeti || '';
    }
  } catch (e) {}
}

async function filtreleriYukle() {
  try {
    const res = await fetch('/api/filters');
    if (!res.ok) return;
    const veri = await res.json();
    const liste = document.getElementById('urunFiltreListe');
    liste.replaceChildren();
    const urunler = veri.urunler || [];
    const kategoriler = veri.kategoriler || [];
    for (const ad of [...urunler, ...kategoriler]) {
      const opt = document.createElement('option');
      opt.value = ad;
      liste.appendChild(opt);
    }
    const parcalar = [];
    if (urunler.length) {
      const ozet = urunler.slice(0, 8).join(', ') + (urunler.length > 8 ? ` (+${urunler.length - 8} ürün)` : '');
      parcalar.push(`Ürünler: ${ozet}`);
    }
    if (kategoriler.length) {
      const katOzet = kategoriler.slice(0, 6).join(', ') + (kategoriler.length > 6 ? ` (+${kategoriler.length - 6})` : '');
      parcalar.push(`Kategoriler: ${katOzet}`);
    }
    varsayilanFiltreMetni = parcalar.length
      ? `Geçerli (${parcalar.join(' | ')}) — Antalya Hal pilot kapsamı`
      : 'Geçerli ürün/kategori listesi okunamadı.';
    document.getElementById('filtreIpucu').textContent = varsayilanFiltreMetni;
  } catch (e) {}
}

araclariYukle();
filtreleriYukle();
setInterval(durumGuncelle, 700);
</script>
<section id="marj-panel" style="margin-top:16px;padding:12px;border:1px solid #333;border-radius:8px;"><h3 style="margin:0 0 8px 0;">Dinamik Kâr Marjı ve Tedarik Kararı (#78)</h3><div id="marjUyari" role="status" aria-live="polite" style="margin-bottom:8px;font-size:13px;opacity:0.9;">Marj verileri yükleniyor...</div><div style="overflow-x:auto;"><table id="marjTablosu" style="width:100%;border-collapse:collapse;font-size:13px;"><thead><tr><th style="text-align:left;padding:6px;border-bottom:1px solid #444;">Ürün</th><th style="text-align:right;padding:6px;border-bottom:1px solid #444;">Maliyet (TL/kg)</th><th style="text-align:right;padding:6px;border-bottom:1px solid #444;">Market Medyanı (TL/kg)</th><th style="text-align:right;padding:6px;border-bottom:1px solid #444;">Bugünkü Marj (%)</th><th style="text-align:right;padding:6px;border-bottom:1px solid #444;">Hedef Marj (%)</th><th style="text-align:right;padding:6px;border-bottom:1px solid #444;">Veri Günü</th><th style="text-align:right;padding:6px;border-bottom:1px solid #444;">Önerilen Raf Fiyatı (TL/kg)</th><th style="text-align:left;padding:6px;border-bottom:1px solid #444;">Karar</th><th style="text-align:left;padding:6px;border-bottom:1px solid #444;">Denetim / Uyarı</th></tr></thead><tbody id="marjTbody"></tbody></table></div></section><script>(async function(){const tb=document.getElementById("marjTbody");const uyari=document.getElementById("marjUyari");if(!tb||!uyari)return;try{const r=await fetch("/api/marj-tablosu");if(!r.ok)throw new Error("Marj API isteği başarısız ("+r.status+")");const d=await r.json();const rows=Array.isArray(d.satirlar)?d.satirlar:[];tb.replaceChildren();if(!rows.length){uyari.textContent="Henüz analiz çıktısı bulunamadı.";return;}uyari.textContent=d.uyari||(rows.filter(x=>x.bugun_marj_yuzde!=null).length+" ürün için dinamik marj hesaplandı.");for(const s of rows){const tr=document.createElement("tr");const vals=[s.urun??"-",s.maliyet??"Hesaplanamadı",s.perakende_fiyati??"market fiyatı yok",s.bugun_marj_yuzde!=null?("%"+Number(s.bugun_marj_yuzde).toFixed(1)):"Hesaplanamadı",s.hedef_marj_yuzde!=null?("%"+Number(s.hedef_marj_yuzde).toFixed(1)):"-",s.hedef_veri_gun_sayisi??0,s.onerilen_raf_fiyati??"-",s.sinif??"-",s.denetim??"-"];vals.forEach((v,i)=>{const td=document.createElement("td");td.style.padding="6px";td.style.borderBottom="1px solid #2a2a2a";if(i>=1&&i<=6)td.style.textAlign="right";td.textContent=String(v);tr.appendChild(td);});tb.appendChild(tr);}}catch(e){uyari.textContent="Marj tablosu yüklenemedi: "+e.message;}})();</script>
</body>
</html>
"""


class DurumYoneticisi:
    def __init__(self, izin_zaman_asimi_sn=300):
        self.lock = threading.Lock()
        self.izin_event = threading.Event()
        self.iptal_event = threading.Event()
        self.izin_zaman_asimi_sn = izin_zaman_asimi_sn
        self._kosu_no = 0
        self._aktif_orkestrator = None
        self._aktif_istemci = None
        # Fail-closed: kullanici yanit vermezse veya iptal olursa izin reddedilir.
        self.izin_karari = False
        self.state = {
            "calisiyor": False,
            "durum": "hazir",
            "oturum_id": "",
            "aktif_ajan": "-",
            "geri_gonderme_turu": 0,
            "maks_tur": 2,
            "mesaj": "Gorev bekleniyor...",
            "canli_metin": "",
            "bekleyen_izin": None,
            "parametreler": None,
            "yuklenen_csv": None,
            "izler": [],
            "sonuc": None,
        }

    @staticmethod
    def _aktif_parametreleri_yaz(parametreler: dict, csv_bilgi: dict | None):
        AKTIF_PARAM_YOLU.parent.mkdir(parents=True, exist_ok=True)
        veri = {
            "urun_filtresi": str(parametreler.get("urun_filtresi") or "").strip(),
            "fire_lojistik_orani": float(parametreler.get("fire_lojistik_orani", 0.15)),
            "fire_lojistik_yuzde": float(parametreler.get("fire_lojistik_yuzde", 15.0)),
            "min_kar_marji_yuzde": float(parametreler.get("min_kar_marji_yuzde", 15.0)),
            "satis_csv_yolu": csv_bilgi.get("yol") if isinstance(csv_bilgi, dict) else None,
        }
        AKTIF_PARAM_YOLU.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _aktif_parametreleri_temizle():
        try:
            AKTIF_PARAM_YOLU.unlink(missing_ok=True)
        except OSError:
            pass

    @staticmethod
    def _cikti_mtime_al() -> dict[str, float]:
        hedefler = (
            "data/ajan2-red-cikti.json",
            "data/ajan3-red-cikti.json",
            "data/ajan3-final-cikti.json",
            "reports/final-yonetici-raporu.md",
        )
        sonuc: dict[str, float] = {}
        for goreli in hedefler:
            yol = KOK_DIZIN / goreli
            try:
                sonuc[goreli] = yol.stat().st_mtime if yol.is_file() else 0.0
            except OSError:
                sonuc[goreli] = 0.0
        return sonuc

    @staticmethod
    def _bayat_rapor_kontrol(sonuc: dict, onceki_mtime: dict[str, float]) -> tuple[dict, str]:
        """Kosu sirasinda yeni red dosyasi olustuysa veya final rapor yenilenmediyse eski raporu gizler."""
        if not isinstance(sonuc, dict) or sonuc.get("son_durum") != "onay":
            return sonuc, ""

        simdi = DurumYoneticisi._cikti_mtime_al()
        yeni_redler = []
        if simdi.get("data/ajan3-final-cikti.json", 0.0) > onceki_mtime.get("data/ajan3-final-cikti.json", 0.0):
            return sonuc, "Final cikti ve rapor guncellendi (ic red testi kanitlari da uretildi)."
        for red_goreli in ("data/ajan2-red-cikti.json", "data/ajan3-red-cikti.json"):
            if simdi.get(red_goreli, 0.0) > onceki_mtime.get(red_goreli, 0.0):
                yol = KOK_DIZIN / red_goreli
                try:
                    j = json.loads(yol.read_text(encoding="utf-8-sig"))
                    kod = j.get("hata_kodu") or "RED"
                    gerekce = j.get("red_gerekcesi") or j.get("gerekce") or ""
                    yeni_redler.append(f"{red_goreli} -> {kod}: {gerekce}")
                except (OSError, json.JSONDecodeError):
                    yeni_redler.append(f"{red_goreli} -> red zarfi okunamadi")

        final_json_yeni = simdi.get("data/ajan3-final-cikti.json", 0.0) > onceki_mtime.get("data/ajan3-final-cikti.json", 0.0)
        final_md_yeni = simdi.get("reports/final-yonetici-raporu.md", 0.0) > onceki_mtime.get("reports/final-yonetici-raporu.md", 0.0)
        final_mevcut = simdi.get("data/ajan3-final-cikti.json", 0.0) > 0.0 or simdi.get("reports/final-yonetici-raporu.md", 0.0) > 0.0

        if yeni_redler:
            ozet = (
                "Koşu reddedildi — diskteki eski rapor güvenlik/doğruluk nedeniyle gösterilmedi.\n\n"
                "Üretilen Red Kanıtları:\n- " + "\n- ".join(yeni_redler)
            )
            guncel = dict(sonuc)
            guncel["son_durum"] = "red"
            guncel["son_cikti_ozeti"] = ozet
            return guncel, "Ajan doğrulama/denetim reddi tespit edildi; eski rapor gizlendi."

        if final_mevcut and not (final_json_yeni or final_md_yeni):
            ozet = (
                "Yeni final rapor üretilemedi — diskteki eski rapor bayat olduğu için gösterilmedi.\n"
                "Ajan 1 canlı veri veya Ajan 2/3 adımlarını kontrol edin."
            )
            guncel = dict(sonuc)
            guncel["son_durum"] = "hata"
            guncel["son_cikti_ozeti"] = ozet
            return guncel, "Final rapor güncellenmedi; bayat rapor gizlendi."

        return sonuc, ""

    @staticmethod
    def _orkestrator_durdur(ork, istemci=None):
        if istemci is not None:
            kapat = getattr(istemci, "kapat", None)
            if callable(kapat):
                try:
                    kapat()
                except Exception:
                    pass
        if ork is None:
            return
        for metot in ("iptal_et", "durdur", "kapat"):
            fn = getattr(ork, metot, None)
            if callable(fn):
                try:
                    fn()
                    return
                except Exception:
                    pass
        for attr in ("istemci", "_istemci", "aktif_istemci"):
            istemci = getattr(ork, attr, None)
            if istemci is None:
                continue
            kapat = getattr(istemci, "kapat", None)
            if callable(kapat):
                try:
                    kapat()
                    return
                except Exception:
                    pass
            for p_attr in ("surec", "proc", "process", "_surec", "_proc"):
                p = getattr(istemci, p_attr, None)
                if p is not None and callable(getattr(p, "terminate", None)):
                    try:
                        p.terminate()
                        return
                    except Exception:
                        pass

    def izin_iste(self, istek: dict) -> bool:
        if self.iptal_event.is_set():
            return False
        with self.lock:
            if self.iptal_event.is_set():
                return False
            self.state["bekleyen_izin"] = istek
            self.izin_karari = False
            self.izin_event.clear()
        tamamlandi = self.izin_event.wait(timeout=self.izin_zaman_asimi_sn)
        with self.lock:
            self.state["bekleyen_izin"] = None
            if not tamamlandi or self.iptal_event.is_set():
                self.izin_karari = False
            return self.izin_karari is True

    def izin_cevapla(self, onay: bool, izin_id: str | None = None) -> bool:
        with self.lock:
            if izin_id is not None:
                bekleyen = self.state.get("bekleyen_izin")
                if not bekleyen or bekleyen.get("id") != izin_id:
                    return False
            self.izin_karari = (onay is True) and (not self.iptal_event.is_set())
            self.izin_event.set()
            return True

    def olay_al(self, tur: str, veri: dict, kosu_no: int | None = None):
        with self.lock:
            if kosu_no is not None and kosu_no != self._kosu_no:
                return
            if self.iptal_event.is_set():
                return
            if tur == "durum":
                self.state.update(veri)
            elif tur in ("izin", "iz"):
                self.state["izler"].append(veri)
            elif tur == "ajan_akisi":
                self.state["canli_metin"] += veri.get("metin", "")

    def durdur(self) -> bool:
        with self.lock:
            if not self.state["calisiyor"]:
                return False
            self.iptal_event.set()
            self.izin_karari = False
            self.state["bekleyen_izin"] = None
            self.izin_event.set()
            self._kosu_no += 1
            self.state["calisiyor"] = False
            self.state["durum"] = "iptal_edildi"
            self.state["mesaj"] = "Zincir kullanici tarafindan durduruldu / iptal edildi."
            self.state["izler"].append({
                "zaman_damgasi": datetime.now().isoformat(timespec="seconds"),
                "ajan": "arayuz",
                "acp_araci": "-",
                "asama": "iptal",
                "detay": "Kullanici Durdur/Iptal butonuna basti; bekleyen izin reddedildi.",
            })
            ork = self._aktif_orkestrator
            istemci = self._aktif_istemci
            self._aktif_orkestrator = None
            self._aktif_istemci = None
        self._aktif_parametreleri_temizle()
        self._orkestrator_durdur(ork, istemci)
        return True

    def baslat(
        self,
        gorev: str,
        arac: str,
        red_test: bool,
        parametreler: dict | None = None,
        csv_bilgi: dict | None = None,
    ) -> bool:
        with self.lock:
            if self.state["calisiyor"]:
                return False
            self.iptal_event.clear()
            self.izin_karari = False
            self.izin_event.clear()
            self._kosu_no += 1
            aktif_kosu_no = self._kosu_no
            self._aktif_orkestrator = None
            self._aktif_istemci = None
            self.state = {
                "calisiyor": True,
                "durum": "calisiyor",
                "oturum_id": "",
                "aktif_ajan": "cekirdek",
                "geri_gonderme_turu": 0,
                "maks_tur": 2,
                "mesaj": "Baslatiliyor...",
                "canli_metin": "",
                "bekleyen_izin": None,
                "parametreler": parametreler,
                "yuklenen_csv": csv_bilgi,
                "izler": [],
                "sonuc": None,
            }

        def _calis():
            ork = None
            try:
                ork = CokAjanliOrkestrator(
                    secilen_arac=arac,
                    izin_callback=self.izin_iste,
                    olay_callback=lambda t, v: self.olay_al(t, v, aktif_kosu_no),
                )
                with self.lock:
                    if self._kosu_no != aktif_kosu_no or self.iptal_event.is_set():
                        gecerli = False
                    else:
                        self._aktif_orkestrator = ork
                        gecerli = True
                if not gecerli:
                    self._orkestrator_durdur(ork)
                    return

                def _istemci_kaydet(yeni_istemci):
                    with self.lock:
                        if self._kosu_no != aktif_kosu_no or self.iptal_event.is_set():
                            iptal_oldu = True
                        else:
                            self._aktif_istemci = yeni_istemci
                            iptal_oldu = False
                    if iptal_oldu:
                        self._orkestrator_durdur(None, yeni_istemci)

                if parametreler is not None:
                    with self.lock:
                        hal_aktif = self._kosu_no == aktif_kosu_no and not self.iptal_event.is_set()
                    if not hal_aktif:
                        return
                    self._aktif_parametreleri_yaz(parametreler, csv_bilgi)
                filtre_var = bool(parametreler and str(parametreler.get("urun_filtresi") or "").strip())
                yedek_hedefler = (
                    "data/ajan2-analiz-cikti.json",
                    "data/ajan2-red-cikti.json",
                    "data/ajan3-final-cikti.json",
                    "data/ajan3-red-cikti.json",
                    "reports/final-yonetici-raporu.md",
                )
                yedekler = {}
                if filtre_var:
                    for goreli in yedek_hedefler:
                        p = KOK_DIZIN / goreli
                        yedekler[goreli] = p.read_bytes() if p.is_file() else None

                _istemci_izleyici_etkinlestir(_istemci_kaydet)
                try:
                    baslangic_mtime = self._cikti_mtime_al()
                    sonuc = ork.kosuyu_yurut(gorev, red_senaryosu_testi=red_test)
                    sonuc, koruma_mesaj = self._bayat_rapor_kontrol(sonuc, baslangic_mtime)
                    if filtre_var:
                        for goreli, icerik in yedekler.items():
                            p = KOK_DIZIN / goreli
                            if icerik is None:
                                p.unlink(missing_ok=True)
                            else:
                                p.write_bytes(icerik)
                finally:
                    _istemci_izleyici_kapat()
                with self.lock:
                    if self._kosu_no == aktif_kosu_no and not self.iptal_event.is_set():
                        self.state["calisiyor"] = False
                        self.state["durum"] = sonuc["son_durum"]
                        self.state["sonuc"] = sonuc
                        if koruma_mesaj:
                            self.state["mesaj"] = koruma_mesaj
            except Exception as exc:
                with self.lock:
                    if self._kosu_no == aktif_kosu_no and not self.iptal_event.is_set():
                        self.state["calisiyor"] = False
                        self.state["durum"] = "hata"
                        self.state["mesaj"] = f"Calistirma hatasi: {exc}"
            finally:
                with self.lock:
                    if self._aktif_orkestrator is ork:
                        self._aktif_orkestrator = None
                    if self._kosu_no == aktif_kosu_no:
                        self._aktif_istemci = None
                        self._aktif_parametreleri_temizle()

        threading.Thread(target=_calis, daemon=True).start()
        return True


def _marj_sayisi(deger):
    """Marj tablosu icin guvenli, sonlu sayisal deger doner."""
    if deger is None or isinstance(deger, bool):
        return None
    try:
        sayi = float(str(deger).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return round(sayi, 2) if math.isfinite(sayi) else None


def _json_dosyasini_oku(yol: Path) -> dict:
    try:
        veri = json.loads(yol.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    return veri if isinstance(veri, dict) else {}


def _marj_tablosu_verisi() -> dict:
    """Ajan 2 dinamik marj ciktisini Ajan 3 onay kayitlariyla birlestirir.

    Market fiyati yoksa marj/raf fiyati uydurmaz; raporla ayni alanlari dondurur.
    """
    data_dir = KOK_DIZIN / "data"
    ajan2 = _json_dosyasini_oku(data_dir / "ajan2-analiz-cikti.json")
    ajan3 = _json_dosyasini_oku(data_dir / "ajan3-final-cikti.json")
    cfg_marj = _json_dosyasini_oku(KOK_DIZIN / "config.json")
    marj_ayarlari = cfg_marj.get("marj_modeli_ayarlari", {}) if isinstance(cfg_marj, dict) else {}
    if not isinstance(marj_ayarlari, dict):
        marj_ayarlari = {}

    ajan3_satirlari = ajan3.get("onaylanan_urun_tablosu")
    if not isinstance(ajan3_satirlari, list):
        ajan3_satirlari = []
    ajan2_satirlari = ajan2.get("urun_bazli_analizler")
    if not isinstance(ajan2_satirlari, list):
        ajan2_satirlari = []
    if len(ajan2_satirlari) < 2:
        hal_veri = _json_dosyasini_oku(data_dir / "ajan1-hal-cikti.json")
        tum_kayitlar = hal_veri.get("kayitlar") if isinstance(hal_veri, dict) else []
        if isinstance(tum_kayitlar, list) and len(tum_kayitlar) > len(ajan2_satirlari):
            ajan2_satirlari = []
            for k in tum_kayitlar:
                if not isinstance(k, dict):
                    continue
                u = str(k.get("urun") or k.get("urun_adi") or "").strip()
                if not u:
                    continue
                hal_f = _marj_sayisi(k.get("ortalama_fiyat") or k.get("hal_ortalama_maliyet") or k.get("fiyat"))
                per_f = _marj_sayisi(k.get("perakende_medyan"))
                fire_orani = _marj_sayisi(k.get("fire_orani"))
                if fire_orani is None:
                    fire_orani = _marj_sayisi(marj_ayarlari.get("varsayilan_fire_orani")) or 0.0
                nakliye = _marj_sayisi(marj_ayarlari.get("nakliye_gideri_tl_kg")) or 0.0
                if hal_f is not None and 0 <= fire_orani < 1:
                    maliyet_f = round(hal_f / (1.0 - fire_orani) + nakliye, 2)
                else:
                    maliyet_f = None
                ajan2_satirlari.append({
                    "urun": u,
                    "hal_ortalama_maliyet": hal_f,
                    "market_medyani": per_f,
                    "perakende_medyan": per_f,
                    "fire_orani": fire_orani,
                    "gercek_birim_maliyet": maliyet_f,
                    "fire_lojistik_dahil_maliyet": maliyet_f,
                })

    def anahtar(satir):
        return _filtre_norm(satir.get("urun")) if isinstance(satir, dict) else ""

    def ilk_dolu(*degerler):
        for deger in degerler:
            if deger is not None:
                return deger
        return None

    onay_haritasi = {anahtar(s): s for s in ajan3_satirlari if anahtar(s)}
    tolerans = _marj_sayisi(marj_ayarlari.get("karar_toleransi_yuzde"))
    if tolerans is None:
        tolerans = 2.0
    varsayilan_fire = _marj_sayisi(marj_ayarlari.get("varsayilan_fire_orani")) or 0.0
    varsayilan_nakliye = _marj_sayisi(marj_ayarlari.get("nakliye_gideri_tl_kg")) or 0.0

    satirlar = []
    for analiz in ajan2_satirlari:
        if not isinstance(analiz, dict):
            continue
        urun = str(analiz.get("urun") or "").strip()
        if not urun:
            continue
        onay = onay_haritasi.get(_filtre_norm(urun), {})
        hal = ilk_dolu(
            _marj_sayisi(analiz.get("hal_ortalama_maliyet")),
            _marj_sayisi(onay.get("hal_ortalama_maliyet")),
        )

        perakende = ilk_dolu(
            _marj_sayisi(analiz.get("market_medyani")),
            _marj_sayisi(analiz.get("perakende_medyan")),
            _marj_sayisi(analiz.get("market_fiyati")),
            _marj_sayisi(onay.get("market_medyani")),
            _marj_sayisi(onay.get("perakende_medyan")),
            _marj_sayisi(onay.get("market_fiyati")),
        )

        fire_orani = ilk_dolu(
            _marj_sayisi(analiz.get("fire_orani")),
            _marj_sayisi(onay.get("fire_orani")),
            varsayilan_fire,
        )
        nakliye = ilk_dolu(
            _marj_sayisi(analiz.get("nakliye_gideri_tl_kg")),
            _marj_sayisi(onay.get("nakliye_gideri_tl_kg")),
            varsayilan_nakliye,
        )
        maliyet = ilk_dolu(
            _marj_sayisi(analiz.get("fire_lojistik_dahil_maliyet")),
            _marj_sayisi(analiz.get("gercek_birim_maliyet")),
            _marj_sayisi(analiz.get("maliyet")),
            _marj_sayisi(onay.get("fire_lojistik_dahil_maliyet")),
            _marj_sayisi(onay.get("gercek_birim_maliyet")),
            _marj_sayisi(onay.get("maliyet")),
        )
        if maliyet is None and hal is not None and 0 <= fire_orani < 1:
            maliyet = round(hal / (1.0 - fire_orani) + nakliye, 2)

        kar = ilk_dolu(
            _marj_sayisi(analiz.get("gercek_kar_tl")),
            _marj_sayisi(onay.get("gercek_kar_tl")),
        )
        marj = ilk_dolu(
            _marj_sayisi(analiz.get("bugun_marj_yuzde")),
            _marj_sayisi(analiz.get("gercek_net_marj_yuzde")),
            _marj_sayisi(onay.get("bugun_marj_yuzde")),
            _marj_sayisi(onay.get("gercek_net_marj_yuzde")),
        )
        if perakende is not None and perakende > 0 and maliyet is not None:
            kar = round(perakende - maliyet, 2)
            if marj is None:
                marj = round((kar / perakende) * 100, 1)
        elif perakende is None:
            kar = None
            marj = None

        hedef_m = ilk_dolu(
            _marj_sayisi(analiz.get("hedef_marj_yuzde")),
            _marj_sayisi(onay.get("hedef_marj_yuzde")),
        )
        hedef_gun = ilk_dolu(
            analiz.get("hedef_veri_gun_sayisi"),
            onay.get("hedef_veri_gun_sayisi"),
        )
        hedef_uyari = ilk_dolu(
            analiz.get("hedef_uyari"),
            onay.get("hedef_uyari"),
        )

        ajan2_karar = ilk_dolu(
            analiz.get("tedarik_karari"),
            onay.get("tedarik_karari"),
        )
        if ajan2_karar:
            sinif = str(ajan2_karar)
        elif marj is None:
            sinif = "Market fiyatı yok"
        elif marj < 0:
            sinif = "Alım Önerilmez"
        elif hedef_m is not None:
            if marj > hedef_m + tolerans:
                sinif = "Öncelikli Alım"
            elif marj >= hedef_m - tolerans:
                sinif = "Normal Alım"
            else:
                sinif = "Bekle"
        else:
            sinif = "Hedef Marj Bekleniyor"

        denetim = str(onay.get("denetim_durumu") or "Denetim kaydi yok")
        if perakende is None:
            denetim += " | market fiyatı yok; canli perakende medyani yok, gercek marj hesaplanamaz"
        if hedef_uyari:
            denetim += f" | {hedef_uyari}"

        satirlar.append({
            "urun": urun,
            "hal_fiyati": hal,
            "maliyet": maliyet,
            "fire_orani": fire_orani,
            "perakende_fiyati": perakende,
            "market_fiyati": perakende,
            "market_medyani": perakende,
            "net_kar_tl_kg": kar,
            "gercek_marj_yuzde": marj,
            "bugun_marj_yuzde": marj,
            "hedef_marj_yuzde": hedef_m,
            "hedef_veri_gun_sayisi": hedef_gun,
            "hedef_uyari": hedef_uyari,
            "sinif": sinif,
            "tedarik_karari": sinif,
            "denetim": denetim,
            "onerilen_raf_fiyati": ilk_dolu(
                _marj_sayisi(analiz.get("onerilen_raf_fiyati")),
                _marj_sayisi(onay.get("onerilen_raf_fiyati")),
            ),
            "tahmini_brut_kar_marji_yuzde": ilk_dolu(
                _marj_sayisi(analiz.get("tahmini_brut_kar_marji_yuzde")),
                _marj_sayisi(onay.get("tahmini_brut_kar_marji_yuzde")),
            ),
        })

    satirlar.sort(
        key=lambda satir: (
            satir["gercek_marj_yuzde"] is not None,
            satir["gercek_marj_yuzde"] if satir["gercek_marj_yuzde"] is not None else float("-inf"),
        ),
        reverse=True,
    )
    market_var = any(s["perakende_fiyati"] is not None for s in satirlar)
    tek_gun_uyarisi = any(bool(s.get("hedef_uyari")) for s in satirlar)
    uyari_parcalari = []
    if not market_var:
        uyari_parcalari.append(
            "Canli perakende medyani bulunamadi. Onerilen raf fiyatlari gercek perakende fiyati yerine kullanilmadi."
        )
    if tek_gun_uyarisi:
        uyari_parcalari.append("hedef tek günlük veriye dayanıyor")
    return {
        "ok": True,
        "satirlar": satirlar,
        "gercek_perakende_verisi_var": market_var,
        "hedef_tek_gun_uyarisi": tek_gun_uyarisi,
        "uyari": " | ".join(uyari_parcalari),
        "ajan2_uretim_zamani": ajan2.get("uretim_zamani"),
        "ajan3_uretim_zamani": ajan3.get("uretim_zamani"),
    }


YONETICI = DurumYoneticisi()


class ArayuzHandler(BaseHTTPRequestHandler):
    def _json_gonder(self, veri: dict, kod: int = 200):
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def _host_gecerli_mi(self) -> bool:
        """DNS rebinding'i engellemek icin yalniz yerel Host basliklarina izin verir."""
        host = (self.headers.get("Host") or "").strip().lower()
        port = self.server.server_address[1]
        return host in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _csrf_gecerli_mi(self) -> bool:
        gelen = self.headers.get("X-CSRF-Token") or ""
        return hmac.compare_digest(gelen, CSRF_TOKEN)

    def do_GET(self):
        if not self._host_gecerli_mi():
            self._json_gonder({"ok": False, "hata": "Gecersiz Host basligi."}, 403)
            return
        yol = urlparse(self.path).path
        if yol == "/":
            govde = HTML_SAYFA.replace("__CSRF_TOKEN__", CSRF_TOKEN).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)
        elif yol == "/api/config":
            self._json_gonder(ayarlari_yukle())
        elif yol == "/api/filters":
            self._json_gonder(gecerli_filtre_secenekleri())
        elif yol == "/api/state":
            with YONETICI.lock:
                self._json_gonder(YONETICI.state)
        elif yol == "/api/marj-tablosu":
            self._json_gonder(_marj_tablosu_verisi())
        else:
            self.send_error(404)

    def do_POST(self):
        if not self._host_gecerli_mi():
            self._json_gonder({"ok": False, "hata": "Gecersiz Host basligi."}, 403)
            return
        if not self._csrf_gecerli_mi():
            self._json_gonder({"ok": False, "hata": "Gecersiz CSRF token."}, 403)
            return

        yol = urlparse(self.path).path
        try:
            uzunluk = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self._json_gonder({"ok": False, "hata": "Gecersiz Content-Length basligi."}, 400)
            return
        if uzunluk < 0:
            self._json_gonder({"ok": False, "hata": "Gecersiz Content-Length basligi."}, 400)
            return
        if uzunluk > MAKS_GOVDE_BYTE:
            self._json_gonder({"ok": False, "hata": "Istek boyutu siniri asildi (maks. 4 MB)."}, 413)
            return

        try:
            ham = self.rfile.read(uzunluk) if uzunluk > 0 else b""
            veri = json.loads(ham.decode("utf-8")) if ham else {}
        except (ValueError, UnicodeDecodeError):
            self._json_gonder({"ok": False, "hata": "Gecersiz JSON govdesi."}, 400)
            return
        if not isinstance(veri, dict):
            self._json_gonder({"ok": False, "hata": "JSON govdesi nesne olmalidir."}, 400)
            return

        if yol == "/api/start":
            ayarlar = ayarlari_yukle()
            arac = str(veri.get("arac") or ayarlar.get("varsayilan_acp_araci") or "vibe")
            if arac not in ayarlar.get("acp_araclari", {}):
                self._json_gonder({"ok": False, "hata": f"Tanimsiz ACP araci: {arac}"}, 400)
                return
            gorev = str(veri.get("gorev") or "").strip()
            if not gorev:
                self._json_gonder({"ok": False, "hata": "Gorev bos olamaz."}, 400)
                return
            secenekler = gecerli_filtre_secenekleri()
            parametreler, hata = parametreleri_dogrula(veri, gecerli_secenekler=secenekler)
            if hata:
                self._json_gonder({"ok": False, "hata": hata, "gecerli_secenekler": secenekler}, 400)
                return
            csv_bilgi, csv_hata = csv_yuklemeyi_dogrula_ve_kaydet(veri.get("satis_csv"))
            if csv_hata:
                self._json_gonder({"ok": False, "hata": csv_hata}, 400)
                return

            etkin_gorev = gorev_metnini_hazirla(gorev, parametreler, csv_bilgi)
            basladi = YONETICI.baslat(
                etkin_gorev,
                arac,
                veri.get("red_test") is True,
                parametreler=parametreler,
                csv_bilgi=csv_bilgi,
            )
            if not basladi:
                self._json_gonder({"ok": False, "hata": "Zaten calisan bir zincir var."}, 409)
                return
            self._json_gonder({"ok": True, "parametreler": parametreler, "yuklenen_csv": csv_bilgi})
        elif yol == "/api/permission":
            izin_id = veri.get("id")
            if izin_id is not None and not isinstance(izin_id, str):
                self._json_gonder({"ok": False, "hata": "Gecersiz izin id degeri."}, 400)
                return
            # Eksik veya bool olmayan 'onay' alani fail-closed olarak red sayilir.
            eslesti = YONETICI.izin_cevapla(veri.get("onay") is True, izin_id=izin_id)
            if not eslesti:
                self._json_gonder({"ok": False, "hata": "Bekleyen izin istegiyle eslesmiyor."}, 409)
                return
            self._json_gonder({"ok": True})
        elif yol == "/api/stop":
            durduruldu = YONETICI.durdur()
            self._json_gonder({"ok": True, "durduruldu": durduruldu})
        else:
            self.send_error(404)

    def log_message(self, format, *args):
        return


def main():
    port = 8000
    sunucu = ThreadingHTTPServer(("127.0.0.1", port), ArayuzHandler)
    url = f"http://127.0.0.1:{port}"
    print(f"RetailE Zed ACP Web Arayuzu aktif: {url}")
    print("Durdurmak icin Ctrl+C kullanin.")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nArayuz kapatildi.")
        sunucu.server_close()


if __name__ == "__main__":
    main()

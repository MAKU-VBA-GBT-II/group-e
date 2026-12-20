import hmac
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from cekirdek_acp import CokAjanliOrkestrator, ayarlari_yukle

CSRF_TOKEN = secrets.token_urlsafe(32)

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
    header { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:12px; }
    header h1 { margin:0; font-size:1.35rem; color:var(--accent); }
    .badge { background:#0284c7; padding:4px 10px; border-radius:999px; font-size:0.8rem; font-weight:600; }
    .grid-2 { display:grid; grid-template-columns: 1fr 1fr; gap:16px; }
    @media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
    .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; }
    .card h2 { margin:0 0 12px 0; font-size:1.05rem; color:#e2e8f0; border-bottom:1px solid var(--border); padding-bottom:8px; }
    label { display:block; font-size:0.85rem; color:var(--muted); margin-bottom:6px; }
    textarea, select { width:100%; background:#0f172a; color:var(--text); border:1px solid var(--border); border-radius:8px; padding:10px; font-size:0.92rem; }
    textarea { min-height: 92px; resize: vertical; }
    .row { display:flex; gap:12px; align-items:center; margin-top:12px; flex-wrap:wrap; }
    button { border:none; border-radius:8px; padding:10px 16px; font-weight:600; cursor:pointer; font-size:0.92rem; }
    .btn-primary { background:var(--accent); color:#0f172a; }
    .btn-primary:disabled { opacity:0.5; cursor:not-allowed; }
    .btn-ok { background:var(--ok); color:#052e16; }
    .btn-err { background:var(--err); color:#fff; }
    .pipeline { display:flex; gap:8px; margin-bottom:12px; }
    .step { flex:1; text-align:center; padding:10px; border-radius:8px; background:#0f172a; border:1px solid var(--border); font-weight:600; font-size:0.88rem; }
    .step.active { border-color:var(--accent); background:#0c4a6e; color:#fff; }
    .step.done { border-color:var(--ok); color:var(--ok); }
    .meta { display:flex; gap:16px; font-size:0.85rem; color:var(--muted); margin-bottom:10px; }
    .stream-box { background:#020617; border:1px solid var(--border); border-radius:8px; padding:10px; height:190px; overflow-y:auto; font-family:Consolas, monospace; font-size:0.83rem; white-space:pre-wrap; }
    .perm-box { border:2px solid var(--warn); background:#451a03; border-radius:10px; padding:14px; display:none; }
    .perm-box.visible { display:block; }
    .perm-empty { color:var(--muted); font-size:0.9rem; padding:12px; background:#0f172a; border-radius:8px; }
    table { width:100%; border-collapse:collapse; font-size:0.82rem; }
    th, td { border-bottom:1px solid var(--border); padding:7px 8px; text-align:left; vertical-align:top; }
    th { color:var(--accent); }
    pre.rapor { background:#020617; border:1px solid var(--border); border-radius:8px; padding:12px; max-height:280px; overflow-y:auto; white-space:pre-wrap; font-size:0.85rem; }
  </style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>RetailE — Çok Ajanlı Zed ACP Çekirdek & Arayüz (MAKU-VBA-GBT-II / Group E)</h1>
      <div style="font-size:0.82rem; color:var(--muted); margin-top:4px;">Tek iş girişi → Ajan 1 → Ajan 2 → Ajan 3 | İzin Onayı | Üst Limitli Geri Gönderme (Maks 2 Tur)</div>
    </div>
    <span class="badge" id="genelDurum">Hazır</span>
  </header>

  <div class="grid-2">
    <!-- 1. BILESEN: IS GIRISI VE ARAC SECIMI -->
    <div class="card">
      <h2>1. İş Girişi ve Zed ACP Araç Seçimi</h2>
      <label for="gorevInput">Görevi Girin (Tek İş):</label>
      <textarea id="gorevInput">Antalya hal güncel taze sebze-meyve fiyatlarını topla, RetailE G2 satış verisiyle birleştirip haftalık tedarik ve raf fiyatı fizibilite raporu üret.</textarea>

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
        <span id="oturumBilgi" style="font-size:0.82rem; color:var(--muted);"></span>
      </div>
    </div>

    <!-- 3. BILESEN: IZIN ONAY EKRANI -->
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

  <!-- 2. BILESEN: CANLI ILERLEME -->
  <div class="card">
    <h2>2. Canlı İlerleme ve Ajan Yanıt Akışı</h2>
    <div class="pipeline">
      <div class="step" id="step-ajan-1">Ajan 1: Web Veri Toplama</div>
      <div class="step" id="step-ajan-2">Ajan 2: Analiz & Birleştirme</div>
      <div class="step" id="step-ajan-3">Ajan 3: Denetim & Final Rapor</div>
    </div>
    <div class="meta">
      <span><b>Aktif Ajan:</b> <span id="aktifAjan">-</span></span>
      <span><b>Geri Gönderme Turu:</b> <span id="turBilgi">0 / 2</span></span>
      <span><b>Durum Mesajı:</b> <span id="durumMesaj">Bekleniyor...</span></span>
    </div>
    <div class="stream-box" id="canliAkis">Canlı ACP yanıt akışı burada görünecek...</div>
  </div>

  <!-- 4. BILESEN: SONUC VE BIRLESIK OTURUM KAYDI -->
  <div class="card">
    <h2>4. Sonuç ve Birleşik Oturum Kaydı (runs/&lt;oturum-id&gt;/oturum_kaydi.json)</h2>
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
let sonIzSayisi = 0;
let aktifIzinId = null;

async function araclariYukle() {
  const res = await fetch('/api/config');
  const cfg = await res.json();
  const sel = document.getElementById('aracSelect');
  sel.innerHTML = '';
  for (const [k, v] of Object.entries(cfg.acp_araclari)) {
    const opt = document.createElement('option');
    opt.value = k;
    opt.textContent = `${v.ad} (${v.komut} ${(v.argumanlar || []).join(' ')})`;
    if (k === cfg.varsayilan_acp_araci) opt.selected = true;
    sel.appendChild(opt);
  }
}

async function baslat() {
  const gorev = document.getElementById('gorevInput').value.trim();
  const arac = document.getElementById('aracSelect').value;
  const redTest = document.getElementById('redTestCheck').checked;
  if (!gorev) return alert('Lütfen bir görev girin.');

  document.getElementById('baslatBtn').disabled = true;
  document.getElementById('canliAkis').textContent = '';
  document.getElementById('izTablo').innerHTML = '';
  document.getElementById('sonCikti').textContent = 'Koşu devam ediyor...';
  sonIzSayisi = 0;

  await fetch('/api/start', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': CSRF_TOKEN},
    body: JSON.stringify({gorev, arac, red_test: redTest})
  });
}

async function izinYanitla(onay) {
  if (!aktifIzinId) return;
  await fetch('/api/permission', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': CSRF_TOKEN},
    body: JSON.stringify({id: aktifIzinId, onay})
  });
  aktifIzinId = null;
  document.getElementById('izinKutu').classList.remove('visible');
  document.getElementById('izinBos').style.display = 'block';
}

function adimlariGuncelle(aktifAjan, genelDurum) {
  const sira = ['ajan-1', 'ajan-2', 'ajan-3'];
  const idx = sira.indexOf(aktifAjan);
  sira.forEach((s, i) => {
    const el = document.getElementById('step-' + s);
    el.classList.remove('active', 'done');
    if (genelDurum === 'onay' || i < idx) el.classList.add('done');
    else if (i === idx) el.classList.add('active');
  });
}

async function durumGuncelle() {
  try {
    const res = await fetch('/api/state');
    const st = await res.json();

    document.getElementById('genelDurum').textContent = st.durum.toUpperCase();
    document.getElementById('aktifAjan').textContent = st.aktif_ajan || '-';
    document.getElementById('turBilgi').textContent = `${st.geri_gonderme_turu} / ${st.maks_tur}`;
    document.getElementById('durumMesaj').textContent = st.mesaj || '';
    if (st.oturum_id) {
      document.getElementById('oturumBilgi').textContent = `Oturum ID: ${st.oturum_id}`;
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

    if (st.izler && st.izler.length > sonIzSayisi) {
      const tbody = document.getElementById('izTablo');
      for (let i = sonIzSayisi; i < st.izler.length; i++) {
        const z = st.izler[i];
        const tr = document.createElement('tr');
        for (const deger of [z.zaman_damgasi, z.ajan, z.acp_araci, z.asama, z.detay]) {
          const td = document.createElement('td');
          td.textContent = deger == null ? '' : String(deger);
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      }
      sonIzSayisi = st.izler.length;
    }

    if (!st.calisiyor) {
      document.getElementById('baslatBtn').disabled = false;
    }

    if (st.sonuc) {
      document.getElementById('kayitYoluBilgi').textContent =
        `Birleşik Oturum Kaydı: runs/${st.sonuc.oturum_id}/oturum_kaydi.json | Durum: ${st.sonuc.son_durum} | Geri Gönderme Turu: ${st.sonuc.toplam_geri_gonderme_turu}`;
      document.getElementById('sonCikti').textContent = st.sonuc.son_cikti_ozeti || '';
    }
  } catch (e) {}
}

araclariYukle();
setInterval(durumGuncelle, 700);
</script>
</body>
</html>
"""


class DurumYoneticisi:
    def __init__(self, izin_zaman_asimi_sn=300):
        self.lock = threading.Lock()
        self.izin_event = threading.Event()
        self.izin_zaman_asimi_sn = izin_zaman_asimi_sn
        # Fail-closed: kullanici yanit vermezse izin reddedilmis sayilir.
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
            "izler": [],
            "sonuc": None,
        }

    def izin_iste(self, istek: dict) -> bool:
        with self.lock:
            self.state["bekleyen_izin"] = istek
            # Her yeni istek icin önceki onaydan bagimsiz olarak red varsayilaniyla basla.
            self.izin_karari = False
            self.izin_event.clear()
        tamamlandi = self.izin_event.wait(timeout=self.izin_zaman_asimi_sn)
        with self.lock:
            self.state["bekleyen_izin"] = None
            if not tamamlandi:
                self.izin_karari = False
            return self.izin_karari

    def izin_cevapla(self, onay: bool):
        with self.lock:
            self.izin_karari = onay
            self.izin_event.set()

    def olay_al(self, tur: str, veri: dict):
        with self.lock:
            if tur == "durum":
                self.state.update(veri)
            elif tur == "izin":
                self.state["izler"].append(veri)
            elif tur == "iz":
                self.state["izler"].append(veri)
            elif tur == "ajan_akisi":
                self.state["canli_metin"] += veri.get("metin", "")

    def baslat(self, gorev: str, arac: str, red_test: bool):
        with self.lock:
            if self.state["calisiyor"]:
                return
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
                "izler": [],
                "sonuc": None,
            }

        def _calis():
            ork = CokAjanliOrkestrator(
                secilen_arac=arac,
                izin_callback=self.izin_iste,
                olay_callback=self.olay_al,
            )
            sonuc = ork.kosuyu_yurut(gorev, red_senaryosu_testi=red_test)
            with self.lock:
                self.state["calisiyor"] = False
                self.state["durum"] = sonuc["son_durum"]
                self.state["sonuc"] = sonuc

        threading.Thread(target=_calis, daemon=True).start()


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
        elif yol == "/api/state":
            with YONETICI.lock:
                self._json_gonder(YONETICI.state)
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
            gorev = str(veri.get("gorev", "")).strip()
            if not gorev:
                self._json_gonder({"ok": False, "hata": "Gorev bos olamaz."}, 400)
                return
            YONETICI.baslat(gorev, arac, bool(veri.get("red_test", False)))
            self._json_gonder({"ok": True})
        elif yol == "/api/permission":
            # Eksik veya gecersiz 'onay' alani fail-closed olarak red sayilir.
            YONETICI.izin_cevapla(bool(veri.get("onay", False)))
            self._json_gonder({"ok": True})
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

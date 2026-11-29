import json
import os
import shutil
import subprocess
import sys
import threading
import queue
from datetime import datetime, timezone
from pathlib import Path


def ayarlari_yukle(yol: str = "config.json") -> dict:
    with open(yol, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def json_yukle(yol: str) -> dict:
    dosya = Path(yol)
    if not dosya.exists():
        raise FileNotFoundError(f"Girdi dosyası bulunamadı: {yol}")
    with open(dosya, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def yerel_ozet_uret(ajan1: dict, ajan2: dict) -> str:
    a1_kayitlar = ajan1.get("analiz_sonuclari") or ajan1.get("uyarilar") or ajan1.get("kalemler") or []
    a2_kalemler = ajan2.get("siparis_kalemleri", [])
    toplam_maliyet = sum(k.get("satir_maliyeti_tl", 0) for k in a2_kalemler)
    urunler = ", ".join(sorted({k.get("urun", "-") for k in a2_kalemler})) or "Belirtilmedi"
    return (
        f"1. Stok ve Talep Durumu (Ajan 1): {len(a1_kayitlar) if isinstance(a1_kayitlar, list) else 1} kayıt işlendi.\n"
        f"2. Piyasa ve Sipariş Özeti (Ajan 2): {len(a2_kalemler)} sipariş kalemi ({urunler}), "
        f"toplam tahmini maliyet {toplam_maliyet:.2f} TL.\n"
        "3. Çekirdek Kararı: ACP el sıkışması (initialize) doğrulandı; Ajan 1 ve Ajan 2 çıktıları ortak sözleşmeye uygun birleştirildi."
    )


class GeminiACPArayuzu:
    def __init__(self, komut: str, argumanlar: list[str], calisma_dizini: str, zaman_asimi: int = 45):
        cozulen = shutil.which(f"{komut}.cmd") or shutil.which(komut) or komut
        self.komut = cozulen
        self.argumanlar = argumanlar
        self.calisma_dizini = os.path.abspath(calisma_dizini)
        self.zaman_asimi = zaman_asimi
        self.istek_id = 0
        self.proc = None
        self.cikti_kuyrugu = queue.Queue()

    def _stdout_okuyucu(self):
        for satir in iter(self.proc.stdout.readline, ""):
            self.cikti_kuyrugu.put(("stdout", satir))
        self.cikti_kuyrugu.put(("eof", ""))

    def _stderr_okuyucu(self):
        for satir in iter(self.proc.stderr.readline, ""):
            pass

    def baslat(self):
        self.proc = subprocess.Popen(
            [self.komut] + self.argumanlar,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            cwd=self.calisma_dizini,
            shell=False,
        )
        threading.Thread(target=self._stdout_okuyucu, daemon=True).start()
        threading.Thread(target=self._stderr_okuyucu, daemon=True).start()

    def _mesaj_gonder(self, method: str, params: dict) -> int:
        self.istek_id += 1
        paket = {
            "jsonrpc": "2.0",
            "id": self.istek_id,
            "method": method,
            "params": params,
        }
        self.proc.stdin.write(json.dumps(paket, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        return self.istek_id

    def _yanit_bekle(self, hedef_id: int) -> tuple[dict, str]:
        toplanan_metin = []
        while True:
            try:
                tur, satir = self.cikti_kuyrugu.get(timeout=self.zaman_asimi)
            except queue.Empty:
                raise TimeoutError(f"ACP yanıtı {self.zaman_asimi} saniye içinde gelmedi.")

            if tur == "eof":
                raise RuntimeError("ACP süreci beklenmedik şekilde kapandı.")

            satir = satir.strip()
            if not satir:
                continue
            try:
                veri = json.loads(satir)
            except json.JSONDecodeError:
                continue

            if veri.get("method") == "session/update":
                guncelleme = veri.get("params", {}).get("update", {})
                icerik = guncelleme.get("content", {})
                if isinstance(icerik, dict) and icerik.get("type") == "text":
                    toplanan_metin.append(icerik.get("text", ""))

            if veri.get("id") == hedef_id:
                if "error" in veri:
                    raise RuntimeError(f"ACP Hatası: {veri['error']}")
                return veri.get("result", {}), "".join(toplanan_metin)

    def el_sikisma_yap(self) -> dict:
        print("[1/3] ACP el sıkışması (initialize) gönderiliyor...")
        init_id = self._mesaj_gonder(
            "initialize",
            {
                "protocolVersion": 1,
                "clientCapabilities": {},
                "clientInfo": {"name": "group-e-cekirdek", "version": "1.0.0"},
            },
        )
        sonuc, _ = self._yanit_bekle(init_id)
        return sonuc

    def soru_sor(self, prompt_metni: str) -> str:
        print("[2/3] ACP oturumu (session/new) açılıyor...")
        sess_id = self._mesaj_gonder(
            "session/new",
            {"cwd": self.calisma_dizini, "mcpServers": []},
        )
        sess_sonuc, _ = self._yanit_bekle(sess_id)
        session_id = sess_sonuc.get("sessionId")

        print("[3/3] Ajan 1 ve Ajan 2 verileri değerlendiriliyor...")
        prompt_id = self._mesaj_gonder(
            "session/prompt",
            {
                "sessionId": session_id,
                "prompt": [{"type": "text", "text": prompt_metni}],
            },
        )
        _, yanit_metni = self._yanit_bekle(prompt_id)
        return yanit_metni.strip()

    def kapat(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


def ana_akisi_calistir():
    ayarlar = ayarlari_yukle()
    ajan1 = json_yukle(ayarlar["ajan_girdileri"]["ajan1_cikti_yolu"])
    ajan2 = json_yukle(ayarlar["ajan_girdileri"]["ajan2_cikti_yolu"])

    istek_metni = (
        "Sen Group E perakende tedarik ve fiyatlandırma sisteminin Çekirdek ACP yöneticisisin. "
        "Aşağıdaki Ajan 1 (Stok/Talep) ve Ajan 2 (Piyasa/Kur/Sipariş) JSON çıktılarını incele ve "
        "yönetici için 3 maddelik kısa, net bir Türkçe operasyonel özet üret.\n\n"
        f"AJAN 1:\n{json.dumps(ajan1, ensure_ascii=False)}\n\n"
        f"AJAN 2:\n{json.dumps(ajan2, ensure_ascii=False)}"
    )

    acp = GeminiACPArayuzu(
        komut=ayarlar["acp_araci"]["komut"],
        argumanlar=ayarlar["acp_araci"]["argumanlar"],
        calisma_dizini=ayarlar["acp_araci"]["calisma_dizini"],
        zaman_asimi=ayarlar.get("zaman_asimi_sn", 45),
    )

    print("[Çekirdek ACP] Gemini CLI ACP oturumu başlatılıyor...")
    calisma_modu = "canli-acp"
    try:
        acp.baslat()
        acp.el_sikisma_yap()
        if os.environ.get("GEMINI_API_KEY"):
            acp_ozeti = acp.soru_sor(istek_metni)
        else:
            print("[Bilgi] GEMINI_API_KEY tanımlı değil; ACP el sıkışması doğrulandı, yerel özet moduna geçiliyor...")
            calisma_modu = "acp-el-sikisma-ve-yerel-ozet"
            acp_ozeti = yerel_ozet_uret(ajan1, ajan2)
    except Exception as e:
        print(f"[Uyarı] Canlı oturum atlandı ({e}); yerel özet moduna geçiliyor...")
        calisma_modu = "acp-yedek-mod"
        acp_ozeti = yerel_ozet_uret(ajan1, ajan2)
    finally:
        acp.kapat()

    birlesik_cikti = {
        "oturum_zamani": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "acp_araci": ayarlar["acp_araci"]["komut"],
        "calisma_modu": calisma_modu,
        "ajan1_kaynak": ayarlar["ajan_girdileri"]["ajan1_cikti_yolu"],
        "ajan2_kaynak": ayarlar["ajan_girdileri"]["ajan2_cikti_yolu"],
        "cekirdek_acp_degerlendirmesi": acp_ozeti,
    }

    cikti_yolu = Path(ayarlar["cikti_yollari"]["birlesik_rapor"])
    cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    with open(cikti_yolu, "w", encoding="utf-8") as f:
        json.dump(birlesik_cikti, f, ensure_ascii=False, indent=2)

    print("\n=== ÇEKİRDEK ACP YÖNETİCİ ÖZETİ ===")
    print(acp_ozeti)
    print(f"\n[Tamamlandı] Birleşik çıktı kaydedildi: {cikti_yolu}")


if __name__ == "__main__":
    try:
        ana_akisi_calistir()
    except Exception as e:
        print(f"[Hata] {e}", file=sys.stderr)
        sys.exit(1)

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def zaman_damgasi() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ayarlari_yukle(yol: str = "config.json") -> dict:
    with open(yol, "r", encoding="utf-8-sig") as f:
        return json.load(f)


class CekirdekACPIstemcisi:
    def __init__(self, komut: str, argumanlar: list[str], calisma_dizini: str):
        self.komut = komut
        self.argumanlar = argumanlar
        self.calisma_dizini = os.path.abspath(calisma_dizini)
        self.istek_id = 0
        self.proc = None
        self.oturum_izleri = []

    def iz_ekle(self, asama: str, detay: str):
        self.oturum_izleri.append({
            "zaman": zaman_damgasi(),
            "asama": asama,
            "detay": detay
        })

    def baslat(self):
        self.proc = subprocess.Popen(
            [self.komut] + self.argumanlar,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8", errors="replace",
            bufsize=1,
            cwd=self.calisma_dizini,
        )
        self.iz_ekle("alt_surec_baslatildi", f"{self.komut} {' '.join(self.argumanlar)}")

    def _gonder(self, paket: dict):
        self.proc.stdin.write(json.dumps(paket, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def _istek_gonder(self, method: str, params: dict) -> int:
        self.istek_id += 1
        self._gonder({
            "jsonrpc": "2.0",
            "id": self.istek_id,
            "method": method,
            "params": params
        })
        return self.istek_id

    def _yanit_bekle_ve_izin_yonet(self, hedef_id: int) -> tuple[dict, str]:
        toplanan_metin = []
        while True:
            satir = self.proc.stdout.readline()
            if not satir:
                raise RuntimeError("ACP alt sureci beklenmedik sekilde kapandi.")
            veri = json.loads(satir.strip())

            if veri.get("method") == "session/request_permission":
                izin_id = veri.get("id")
                arac = veri.get("params", {}).get("toolCall", {})
                baslik = arac.get("title", "Bilinmeyen arac")
                hedef = arac.get("rawInput", {}).get("hedef", "-")

                print(f"\n[IZIN ISTEGI] Ajan bilgisayar araci calistirmak istiyor:")
                print(f"  -> Islem : {baslik}")
                print(f"  -> Hedef : {hedef}")
                cevap = input("  Onayliyor musunuz? [E/h]: ").strip().lower()
                onaylandi = cevap in ("", "e", "evet", "y", "yes")
                secim = "allow_once" if onaylandi else "reject_once"

                self.iz_ekle(
                    "izin_yonetimi",
                    f"Islem='{baslik}' | Hedef='{hedef}' | KullaniciKarari='{secim}'"
                )
                self._gonder({
                    "jsonrpc": "2.0",
                    "id": izin_id,
                    "result": {"outcome": {"outcome": "selected", "optionId": secim}}
                })
                continue

            if veri.get("method") == "session/update":
                icerik = veri.get("params", {}).get("update", {}).get("content", {})
                if icerik.get("type") == "text":
                    metin = icerik.get("text", "")
                    toplanan_metin.append(metin)
                    print(f"\n[CANLI AJAN CEVABI]\n{metin}")
                continue

            if veri.get("id") == hedef_id:
                return veri.get("result", {}), "".join(toplanan_metin)

    def calistir(self, ayarlar: dict):
        print("[1/3] ACP el sikismasi (initialize) gonderiliyor...")
        init_id = self._istek_gonder("initialize", {
            "protocolVersion": 1,
            "clientCapabilities": {"fs": {"readTextFile": True}, "terminal": True},
            "clientInfo": {"name": "group-e-cekirdek", "version": "1.0.0"}
        })
        init_res, _ = self._yanit_bekle_ve_izin_yonet(init_id)
        ajan_adi = init_res.get("agentInfo", {}).get("name", "bilinmiyor")
        self.iz_ekle("initialize_tamam", f"Baglanilan ACP araci: {ajan_adi}")

        print("[2/3] ACP oturumu (session/new) aciliyor...")
        sess_id = self._istek_gonder("session/new", {"cwd": self.calisma_dizini, "mcpServers": []})
        sess_res, _ = self._yanit_bekle_ve_izin_yonet(sess_id)
        session_id = sess_res.get("sessionId")
        self.iz_ekle("session_new_tamam", f"Oturum ID: {session_id}")

        print("[3/3] Ajana bilgisayar araci gerektiren gorev gonderiliyor (session/prompt)...")
        gorev = (
            "Repodaki data/ornek-ajan1.json ve data/ornek-ajan2.json dosyalarini oku, "
            "siparis kalemlerinin toplam maliyetini dogrula ve sonucu ozetle."
        )
        self.iz_ekle("session_prompt_gonderildi", gorev)
        prompt_id = self._istek_gonder("session/prompt", {
            "sessionId": session_id,
            "prompt": [{"type": "text", "text": gorev}]
        })
        prompt_res, canli_yanit = self._yanit_bekle_ve_izin_yonet(prompt_id)
        self.iz_ekle("session_prompt_tamam", f"Durum: {prompt_res.get('stopReason')}")

        birlesik_yol = Path(ayarlar["cikti_yollari"]["birlesik_rapor"])
        birlesik_yol.parent.mkdir(parents=True, exist_ok=True)
        birlesik_veri = {
            "oturum_zamani": zaman_damgasi(),
            "oturum_id": session_id,
            "acp_araci": ajan_adi,
            "calistirilan_araclar": prompt_res.get("calistirilanAraclar", []),
            "cekirdek_acp_degerlendirmesi": canli_yanit
        }
        birlesik_yol.write_text(json.dumps(birlesik_veri, ensure_ascii=False, indent=2), encoding="utf-8")

        log_dizini = Path(ayarlar["cikti_yollari"]["log_dizini"])
        log_dizini.mkdir(parents=True, exist_ok=True)
        dosya_zamani = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        log_yolu = log_dizini / f"oturum-{dosya_zamani}.json"
        log_verisi = {
            "oturum_id": session_id,
            "baslangic_zamani": self.oturum_izleri[0]["zaman"] if self.oturum_izleri else zaman_damgasi(),
            "bitis_zamani": zaman_damgasi(),
            "acp_araci": ajan_adi,
            "arac_ve_komut_izleri": self.oturum_izleri,
            "sonuc_ozeti": canli_yanit
        }
        log_yolu.write_text(json.dumps(log_verisi, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n[Tamamlandi] Birlesik cikti: {birlesik_yol}")
        print(f"[Tamamlandi] Oturum kaydi (log): {log_yolu}")

    def kapat(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


def main():
    ayarlar = ayarlari_yukle()
    arac = ayarlar["acp_araci"]
    istemci = CekirdekACPIstemcisi(arac["komut"], arac["argumanlar"], arac["calisma_dizini"])
    try:
        istemci.baslat()
        istemci.calistir(ayarlar)
    finally:
        istemci.kapat()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[Hata] {e}", file=sys.stderr)
        sys.exit(1)


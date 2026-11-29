import json
import subprocess
import sys
import uuid
from pathlib import Path


def mesaj_gonder(veri: dict):
    sys.stdout.write(json.dumps(veri, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def izin_iste(session_id: str, arac_adi: str, hedef: str, aciklama: str, istek_id: int) -> bool:
    mesaj_gonder({
        "jsonrpc": "2.0",
        "id": istek_id,
        "method": "session/request_permission",
        "params": {
            "sessionId": session_id,
            "toolCall": {
                "toolCallId": f"call-{istek_id}",
                "title": aciklama,
                "kind": arac_adi,
                "rawInput": {"hedef": hedef}
            },
            "options": [
                {"optionId": "allow_once", "name": "Bir kez izin ver", "kind": "allow_once"},
                {"optionId": "reject_once", "name": "Reddet", "kind": "reject_once"}
            ]
        }
    })
    yanit_satiri = sys.stdin.readline()
    if not yanit_satiri:
        return False
    yanit = json.loads(yanit_satiri)
    secilen = yanit.get("result", {}).get("outcome", {}).get("optionId", "")
    return secilen == "allow_once"


def main():
    oturum_id = f"sess-{uuid.uuid4().hex[:8]}"
    for satir in sys.stdin:
        satir = satir.strip()
        if not satir:
            continue
        istek = json.loads(satir)
        req_id = istek.get("id")
        method = istek.get("method")
        params = istek.get("params", {})

        if method == "initialize":
            mesaj_gonder({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": 1,
                    "agentCapabilities": {"loadSession": False},
                    "agentInfo": {"name": "group-e-yerel-acp-ajani", "version": "1.0.0"}
                }
            })

        elif method == "session/new":
            mesaj_gonder({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"sessionId": oturum_id}
            })

        elif method == "session/prompt":
            sess_id = params.get("sessionId", oturum_id)
            calistirilan_araclar = []

            if izin_iste(sess_id, "read", "data/ornek-ajan1.json & data/ornek-ajan2.json",
                         "Ajan 1 ve Ajan 2 JSON veri dosyalarini okuma (fs/read_text_file)", 9001):
                a1 = json.loads(Path("data/ornek-ajan1.json").read_text(encoding="utf-8-sig"))
                a2 = json.loads(Path("data/ornek-ajan2.json").read_text(encoding="utf-8-sig"))
                calistirilan_araclar.append("fs/read_text_file: data/ornek-ajan1.json, data/ornek-ajan2.json -> ONAYLANDI")
            else:
                mesaj_gonder({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"stopReason": "cancelled"}
                })
                continue

            komut_metni = "python -c \"import json; d=json.load(open('data/ornek-ajan2.json', encoding='utf-8-sig')); print(sum(x['satir_maliyeti_tl'] for x in d['siparis_kalemleri']))\""
            if izin_iste(sess_id, "execute", komut_metni,
                         "Siparis kalemleri toplam maliyetini dogrulama komutu calistirma (terminal/create)", 9002):
                proc = subprocess.run(komut_metni, shell=True, capture_output=True, text=True)
                hesaplanan_toplam = float(proc.stdout.strip())
                calistirilan_araclar.append(f"terminal/create: maliyet dogrulama ({hesaplanan_toplam:.2f} TL) -> ONAYLANDI")
            else:
                hesaplanan_toplam = sum(x.get("satir_maliyeti_tl", 0) for x in a2.get("siparis_kalemleri", []))
                calistirilan_araclar.append("terminal/create -> REDDEDILDI")

            kalemler = a2.get("siparis_kalemleri", [])
            urunler = ", ".join(sorted({k.get("urun", "-") for k in kalemler}))
            ozet_metni = (
                f"1. Veri Okuma (fs/read_text_file): Ajan 1 ve Ajan 2 ciktilari basariyla okundu.\n"
                f"2. Siparis & Maliyet Analizi (terminal/create): {len(kalemler)} kalem ({urunler}), "
                f"dogrulanmis toplam maliyet {hesaplanan_toplam:.2f} TL.\n"
                f"3. Calistirilan Arac Izi: {' | '.join(calistirilan_araclar)}"
            )

            mesaj_gonder({
                "jsonrpc": "2.0",
                "method": "session/update",
                "params": {
                    "sessionId": sess_id,
                    "update": {
                        "sessionUpdate": "agent_message_chunk",
                        "content": {"type": "text", "text": ozet_metni}
                    }
                }
            })

            mesaj_gonder({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "stopReason": "end_turn",
                    "calistirilanAraclar": calistirilan_araclar
                }
            })


if __name__ == "__main__":
    main()

import subprocess
import json
import shutil
import os

p = subprocess.Popen(
    [shutil.which("vibe-acp")],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
    encoding="utf-8"
)

def gonder(mesaj):
    p.stdin.write(json.dumps(mesaj) + "\n")
    p.stdin.flush()

def istek(no, method, params):
    gonder({
        "jsonrpc": "2.0",
        "id": no,
        "method": method,
        "params": params
    })

    while True:
        satir = p.stdout.readline()

        if not satir:
            raise RuntimeError("ACP baglantisi kapandi")

        yanit = json.loads(satir)

        if "method" in yanit and "id" in yanit:
            if yanit["method"] == "session/request_permission":
                params = yanit["params"]

                print("\nIZIN ISTEGI:")
                print(json.dumps(params, indent=2))

                secenekler = params.get("options", [])

                izin = next(
                    (s for s in secenekler
                     if s.get("kind") == "allow_once"),
                    None
                )

                if izin and input("Onayliyor musun? (e/h): ").lower() == "e":
                    sonuc = {
                        "outcome": "selected",
                        "optionId": izin["optionId"]
                    }
                else:
                    sonuc = {"outcome": "cancelled"}

                gonder({
                    "jsonrpc": "2.0",
                    "id": yanit["id"],
                    "result": {"outcome": sonuc}
                })
            else:
                print("Desteklenmeyen istek:", yanit["method"])

                gonder({
                    "jsonrpc": "2.0",
                    "id": yanit["id"],
                    "error": {
                        "code": -32601,
                        "message": "Unsupported method"
                    }
                })

            continue

        if yanit.get("method") == "session/update":
            print(json.dumps(yanit, ensure_ascii=False), flush=True)

        if yanit.get("id") == no:
            if "error" in yanit:
                raise RuntimeError(yanit["error"])
            return yanit["result"]

try:
    istek(1, "initialize", {
        "protocolVersion": 1,
        "clientCapabilities": {}
    })

    oturum = istek(2, "session/new", {
        "cwd": os.getcwd(),
        "mcpServers": []
    })

    print("ACP OTURUMU BASARILI", flush=True)

    sonuc = istek(3, "session/prompt", {
        "sessionId": oturum["sessionId"],
        "prompt": [{
            "type": "text",
            "text": (
                "AGENTS.md ve uc ajan1 SKILL.md dosyasini oku. "
                "Kaynak kosullari izin veriyorsa "
                "python src/ajan1_canli.py calistir. "
                "Ardindan python src/ajan1_dogrulama.py calistir. "
                "Veri tarihini, kaynagini, urun sayisini "
                "ve test sonuclarini raporla. "
                "Kaynak kodlarini degistirme. "
                "Git commit veya push yapma."
            )
        }]
    })

    print("ACP GOREV SONUCU:", sonuc)

finally:
    p.terminate()
    p.wait()
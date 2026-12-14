#!/usr/bin/env python3
"""GitHub Actions 3-OS CI icin anahtarsiz yerel Zed ACP test sunucusu."""

import json
import subprocess
import sys


def gonder(obj: dict):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for satir in sys.stdin:
        satir = satir.strip()
        if not satir:
            continue
        msg = json.loads(satir)
        mid = msg.get("id")
        method = msg.get("method")
        params = msg.get("params", {})

        if method == "initialize":
            gonder({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "protocolVersion": 1,
                    "agentInfo": {"name": "sahte-acp-ci", "title": "Yerel CI ACP Test Araci", "version": "1.0.0"},
                },
            })
        elif method == "session/new":
            gonder({"jsonrpc": "2.0", "id": mid, "result": {"sessionId": "ses_ci_3os_dogrulama"}})
        elif method == "session/prompt":
            prompt_list = params.get("prompt", [])
            metin = prompt_list[0].get("text", "") if prompt_list else ""

            betik = None
            for aday in ("src/ajan1_canli.py", "src/ajan2_analiz.py", "src/ajan3_denetim.py"):
                if aday in metin:
                    betik = aday
                    break

            if betik:
                res = subprocess.run(
                    [sys.executable, betik],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                gonder({
                    "jsonrpc": "2.0",
                    "method": "session/update",
                    "params": {
                        "update": {
                            "sessionUpdate": "agent_message_chunk",
                            "content": {"type": "text", "text": f"{betik} cikis={res.returncode}"},
                        }
                    },
                })

            gonder({"jsonrpc": "2.0", "id": mid, "result": {"stopReason": "end_turn"}})


if __name__ == "__main__":
    main()
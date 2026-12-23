import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

TEMIZLENECEK_API_ANAHTARLARI = frozenset(
    {
        "OPENAI_API_KEY",
        "CODEX_API_KEY",
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "MISTRAL_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GOOGLE_GENAI_API_KEY",
        "AZURE_OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "COHERE_API_KEY",
        "GROQ_API_KEY",
        "DEEPSEEK_API_KEY",
    }
)


def zaman_damgasi() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ayarlari_yukle(yol: str = "config.json") -> dict:
    hedef = Path(yol)
    if not hedef.exists() and Path("config.example.json").exists():
        hedef = Path("config.example.json")
    with open(hedef, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def izole_ortam_olustur(calisma_dizini: str | Path = ".") -> dict[str, str]:
    """ACP alt surecine .venv/bin (veya .venv\\Scripts) PATH'i ve PYTHONUTF8=1 aktarir; API anahtarlarini temizler."""
    env = os.environ.copy()
    for anahtar in list(env.keys()):
        if anahtar.upper() in TEMIZLENECEK_API_ANAHTARLARI:
            env.pop(anahtar, None)
    env["PYTHONUTF8"] = "1"
    kok = Path(calisma_dizini).resolve()
    venv_bin = kok / ".venv" / ("Scripts" if os.name == "nt" else "bin")
    if venv_bin.exists():
        mevcut_path = env.get("PATH", "")
        env["PATH"] = str(venv_bin) + os.pathsep + mevcut_path
    return env


def acp_komutunu_coz(arac_ayari: dict, env: dict[str, str] | None = None) -> tuple[str, list[str]]:
    """Yerel ikili varsa onu, yoksa tanimli komutu (Windows .cmd/.exe dahil) shutil.which ile cozer."""
    arama_path = (env or os.environ).get("PATH")
    alternatifler = arac_ayari.get("alternatif_komutlar", [])
    for alt in alternatifler:
        bulunan_alt = shutil.which(alt, path=arama_path)
        if bulunan_alt and alt != arac_ayari.get("komut"):
            return bulunan_alt, []

    komut = arac_ayari["komut"]
    argumanlar = list(arac_ayari.get("argumanlar", []))
    bulunan = shutil.which(komut, path=arama_path)
    if not bulunan:
        raise FileNotFoundError(
            f"Secilen Zed ACP araci sistem PATH icinde bulunamadi: '{komut}'. "
            f"Lutfen aracin kurulu oldugunu kontrol edin veya arayuzden farkli bir ACP araci secin."
        )
    return bulunan, argumanlar


class GercekZedACPIstemcisi:
    """Zed ACP (JSON-RPC 2.0 / stdio) uzerinden gercek CLI ajanini calistirir."""

    def __init__(
        self,
        arac_anahtari: str,
        arac_ayari: dict,
        calisma_dizini: str,
        izin_callback=None,
        olay_callback=None,
        zaman_asimi_sn: int | None = None,
    ):
        self.arac_anahtari = arac_anahtari
        self.arac_ayari = arac_ayari
        self.calisma_dizini = str(Path(calisma_dizini).resolve())
        self.alt_ortam = izole_ortam_olustur(self.calisma_dizini)
        self.izin_callback = izin_callback
        self.olay_callback = olay_callback
        self.zaman_asimi_sn = int(zaman_asimi_sn) if zaman_asimi_sn else None
        self.istek_id = 0
        self.proc = None
        self.cikti_kuyrugu: queue.Queue = queue.Queue()
        self.okuyucu_is_parcacigi = None
        self.acp_ajan_bilgisi = arac_ayari.get("ad", arac_anahtari)
        self.acp_session_id = None
        self.ajan_oturumlari: dict[str, str] = {}
        self.terminaller: dict[str, dict] = {}
        self.izler: list[dict] = []

    def _olay_yayinla(self, tur: str, veri: dict):
        if self.olay_callback:
            self.olay_callback(tur, veri)

    def iz_ekle(self, ajan: str, asama: str, detay: str, ekstra: dict | None = None):
        kayit = {
            "zaman_damgasi": zaman_damgasi(),
            "ajan": ajan,
            "acp_araci": self.acp_ajan_bilgisi,
            "asama": asama,
            "detay": detay,
        }
        if ekstra:
            kayit.update(ekstra)
        self.izler.append(kayit)
        self._olay_yayinla("iz", kayit)

    def baslat(self):
        cozulmus_komut, argumanlar = acp_komutunu_coz(self.arac_ayari, self.alt_ortam)
        self.proc = subprocess.Popen(
            [cozulmus_komut] + argumanlar,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            cwd=self.calisma_dizini,
            env=self.alt_ortam,
        )
        self.iz_ekle(
            "cekirdek",
            "acp_alt_surec_baslatildi",
            f"{Path(cozulmus_komut).name} {' '.join(argumanlar)}".strip(),
        )

        init_id = self._istek_gonder(
            "initialize",
            {
                "protocolVersion": 1,
                "clientCapabilities": {
                    "fs": {"readTextFile": True, "writeTextFile": True},
                    "terminal": True,
                },
                "clientInfo": {"name": "retaile-group-e-cekirdek", "version": "3.0.0"},
            },
        )
        self.okuyucu_is_parcacigi = threading.Thread(target=self._cikti_okuyucu, daemon=True)
        self.okuyucu_is_parcacigi.start()
        try:
            init_res, _ = self._yanit_bekle("cekirdek", init_id)
        except (RuntimeError, TimeoutError) as hata:
            raise RuntimeError(self._baslatma_hatasi_mesaji(hata)) from hata
        agent_info = init_res.get("agentInfo", {})
        if agent_info:
            self.acp_ajan_bilgisi = f"{agent_info.get('title', agent_info.get('name', self.arac_anahtari))} ({agent_info.get('version', '')})".strip()
        self.iz_ekle("cekirdek", "acp_initialize_tamam", f"Baglanilan Zed ACP: {self.acp_ajan_bilgisi}")

    def oturum_al_veya_olustur(self, aktif_ajan: str) -> str:
        """Her ajan rolunu ayri ACP oturumunda izole eder; arac tek oturum destekliyorsa ilk oturuma duser."""
        mevcut = self.ajan_oturumlari.get(aktif_ajan)
        if mevcut:
            return mevcut

        sess_id = self._istek_gonder(
            "session/new",
            {"cwd": self.calisma_dizini, "mcpServers": []},
        )
        try:
            sess_res, _ = self._yanit_bekle(aktif_ajan, sess_id)
        except (RuntimeError, TimeoutError) as hata:
            if (
                self.acp_session_id is not None
                and isinstance(hata, RuntimeError)
                and not self._kimlik_hatasi_mi(hata)
            ):
                self.iz_ekle(
                    aktif_ajan,
                    "acp_session_fallback",
                    f"Ayri oturum acilamadi ({hata}); mevcut oturum kullaniliyor: {self.acp_session_id}",
                )
                self.ajan_oturumlari[aktif_ajan] = self.acp_session_id
                return self.acp_session_id
            raise RuntimeError(self._baslatma_hatasi_mesaji(hata)) from hata

        oturum_id = sess_res.get("sessionId") or f"acp-{aktif_ajan}-{uuid.uuid4().hex[:8]}"
        if self.acp_session_id is None:
            self.acp_session_id = oturum_id
        self.ajan_oturumlari[aktif_ajan] = oturum_id
        self.iz_ekle(
            aktif_ajan,
            "acp_session_new",
            f"ACP Session ID ({aktif_ajan}): {oturum_id}",
            {"session_id": oturum_id},
        )
        return oturum_id

    def _cikti_okuyucu(self):
        """Alt surec stdout'unu arka planda okur; akis kapaninca None isareti koyar."""
        try:
            for satir in self.proc.stdout:
                self.cikti_kuyrugu.put(satir)
        except Exception:
            pass
        finally:
            self.cikti_kuyrugu.put(None)

    @staticmethod
    def _kimlik_hatasi_mi(hata: Exception) -> bool:
        metin = str(hata).lower()
        return any(k in metin for k in ("authrequired", "auth", "login", "kimlik"))

    def _baslatma_hatasi_mesaji(self, hata: Exception) -> str:
        if self._kimlik_hatasi_mi(hata):
            komut_taban = str(self.arac_ayari.get("komut") or self.arac_anahtari).strip()
            argumanlar = [str(a).strip() for a in (self.arac_ayari.get("argumanlar") or []) if str(a).strip()]
            komut = " ".join([komut_taban, *argumanlar]).strip()
            ad = str(self.arac_ayari.get("ad") or self.arac_anahtari).strip()
            return (
                f"ACP araci ({ad}) kimlik dogrulamasi gerektiriyor. Once terminalde '{komut}' "
                f"komutunu calistirip oturum acin; ardindan zinciri yeniden baslatin. "
                f"Orijinal hata: {hata}"
            )
        return str(hata)

    def _alt_surec_hata_mesaji(self) -> str:
        kod = self.proc.poll() if self.proc else None
        return f"Zed ACP alt sureci kapandi (cikis kodu: {kod})."

    def _gonder(self, paket: dict):
        if not self.proc or self.proc.poll() is not None:
            raise RuntimeError("ACP alt sureci aktif degil.")
        self.proc.stdin.write(json.dumps(paket, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def _yanit_gonder(self, istek_id, result: dict):
        self._gonder({"jsonrpc": "2.0", "id": istek_id, "result": result})

    def _istek_gonder(self, method: str, params: dict) -> int:
        self.istek_id += 1
        self._gonder(
            {
                "jsonrpc": "2.0",
                "id": self.istek_id,
                "method": method,
                "params": params,
            }
        )
        return self.istek_id

    def _guvenli_yol(self, yol_str: str) -> Path:
        hedef = Path(yol_str)
        if not hedef.is_absolute():
            hedef = (Path(self.calisma_dizini) / hedef).resolve()
        else:
            hedef = hedef.resolve()
        kok = Path(self.calisma_dizini).resolve()
        if kok != hedef and kok not in hedef.parents:
            raise PermissionError(f"Proje dizini disina erisim engellendi: {hedef}")
        return hedef

    def _izin_iste(self, aktif_ajan: str, baslik: str, tur: str, hedef: str, detay: str = "") -> bool:
        if self.izin_callback:
            karar = self.izin_callback(
                {
                    "id": uuid.uuid4().hex[:8],
                    "zaman_damgasi": zaman_damgasi(),
                    "ajan": aktif_ajan,
                    "acp_araci": self.acp_ajan_bilgisi,
                    "islem": baslik,
                    "tur": tur,
                    "hedef": hedef,
                    "detay": detay,
                }
            )
        else:
            print(f"\n[IZIN ONAYI] ({aktif_ajan}) {baslik} -> {hedef}")
            cevap = input("Onayliyor musunuz? [E/h]: ").strip().lower()
            karar = cevap in ("", "e", "evet", "y", "yes")

        self.iz_ekle(
            aktif_ajan,
            "izin_karari",
            f"Islem='{baslik}' | Hedef='{hedef}' | Karar={'ONAYLANDI' if karar else 'REDDEDILDI'}",
            {"izin_karari": "onay" if karar else "red", "hedef": hedef},
        )
        return karar

    @staticmethod
    def _izin_seceneni_bul(options: list, izinli: bool):
        """ACP izin secenegini kind, yoksa optionId metninden secer."""
        hedef_kindler = ("allow_once", "allow_always") if izinli else ("reject_once", "reject_always")
        anahtar = "allow" if izinli else "reject"
        for kind in hedef_kindler:
            for secenek in options:
                if secenek.get("kind") == kind and secenek.get("optionId"):
                    return secenek["optionId"]
        for secenek in options:
            option_id = str(secenek.get("optionId", "")).lower()
            if anahtar in option_id:
                return secenek.get("optionId")
        return None

    def _istemci_istegini_isle(self, aktif_ajan: str, mesaj: dict):
        istek_id = mesaj.get("id")
        method = mesaj.get("method")
        params = mesaj.get("params", {})

        if method == "session/request_permission":
            tool_call = params.get("toolCall", {})
            baslik = tool_call.get("title") or tool_call.get("kind") or "Bilgisayar araci calistirma"
            raw_input = tool_call.get("rawInput") or {}
            hedef = (
                raw_input.get("command")
                or raw_input.get("path")
                or raw_input.get("url")
                or raw_input.get("hedef")
                or json.dumps(raw_input, ensure_ascii=False)[:140]
            )
            onay = self._izin_iste(aktif_ajan, baslik, tool_call.get("kind", "tool"), str(hedef))
            options = params.get("options", [])
            secilen = self._izin_seceneni_bul(options, onay)
            if secilen is not None:
                self._yanit_gonder(istek_id, {"outcome": {"outcome": "selected", "optionId": secilen}})
            else:
                self._yanit_gonder(istek_id, {"outcome": {"outcome": "cancelled"}})
            return

        if method == "fs/read_text_file":
            yol = params.get("path", "")
            try:
                tam_yol = self._guvenli_yol(yol)
                icerik = tam_yol.read_text(encoding="utf-8", errors="replace")
                self.iz_ekle(aktif_ajan, "arac_fs_read", f"Okunan dosya: {yol}")
                self._yanit_gonder(istek_id, {"content": icerik})
            except Exception as e:
                self._gonder({"jsonrpc": "2.0", "id": istek_id, "error": {"code": -32000, "message": str(e)}})
            return

        if method == "fs/write_text_file":
            yol = params.get("path", "")
            if not self._izin_iste(aktif_ajan, "Dosya yazma (fs/write_text_file)", "file_write", yol):
                self._gonder({"jsonrpc": "2.0", "id": istek_id, "error": {"code": -32001, "message": "Kullanici dosya yazma iznini reddetti."}})
                return
            try:
                tam_yol = self._guvenli_yol(yol)
                tam_yol.parent.mkdir(parents=True, exist_ok=True)
                tam_yol.write_text(params.get("content", ""), encoding="utf-8")
                self.iz_ekle(aktif_ajan, "arac_fs_write", f"Yazilan dosya: {yol}")
                self._yanit_gonder(istek_id, {})
            except Exception as e:
                self._gonder({"jsonrpc": "2.0", "id": istek_id, "error": {"code": -32000, "message": str(e)}})
            return

        if method == "terminal/create":
            komut = params.get("command", "")
            args = params.get("args", [])
            tam_komut = f"{komut} {' '.join(args)}".strip()
            if not self._izin_iste(aktif_ajan, "Terminal komutu calistirma", "terminal", tam_komut):
                self._gonder({"jsonrpc": "2.0", "id": istek_id, "error": {"code": -32001, "message": "Kullanici terminal komutunu reddetti."}})
                return
            term_id = f"term-{uuid.uuid4().hex[:8]}"
            alt_proc = subprocess.Popen(
                tam_komut,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=self.calisma_dizini,
                env=self.alt_ortam,
            )
            self.terminaller[term_id] = {"proc": alt_proc, "cikti": ""}
            self.iz_ekle(aktif_ajan, "arac_terminal_create", f"Komut calistirildi: {tam_komut}")
            self._yanit_gonder(istek_id, {"terminalId": term_id})
            return

        if method == "terminal/output":
            term_id = params.get("terminalId", "")
            bilgi = self.terminaller.get(term_id)
            if not bilgi:
                self._yanit_gonder(istek_id, {"output": "", "truncated": False})
                return
            proc = bilgi["proc"]
            if proc.poll() is not None and proc.stdout:
                kalan = proc.stdout.read()
                if kalan:
                    bilgi["cikti"] += kalan
            self._yanit_gonder(
                istek_id,
                {
                    "output": bilgi["cikti"],
                    "truncated": False,
                    "exitStatus": {"exitCode": proc.returncode} if proc.returncode is not None else None,
                },
            )
            return

        if method == "terminal/wait_for_exit":
            term_id = params.get("terminalId", "")
            bilgi = self.terminaller.get(term_id)
            if not bilgi:
                self._yanit_gonder(istek_id, {"exitCode": 1})
                return
            out, _ = bilgi["proc"].communicate()
            if out:
                bilgi["cikti"] += out
            kod = bilgi["proc"].returncode
            self.iz_ekle(aktif_ajan, "arac_terminal_exit", f"Terminal {term_id} cikis kodu: {kod}")
            self._yanit_gonder(istek_id, {"exitCode": kod})
            return

        if method == "terminal/release":
            term_id = params.get("terminalId", "")
            self.terminaller.pop(term_id, None)
            self._yanit_gonder(istek_id, {})
            return

        if istek_id is not None:
            self._yanit_gonder(istek_id, {})

    def _yanit_bekle(self, aktif_ajan: str, hedef_id: int) -> tuple[dict, str]:
        yanit_parcalari: list[str] = []
        son_etkinlik = time.monotonic()
        while True:
            bekleme = 0.5
            if self.zaman_asimi_sn:
                kalan = self.zaman_asimi_sn - (time.monotonic() - son_etkinlik)
                if kalan <= 0:
                    oturum_bilgi = self.ajan_oturumlari.get(aktif_ajan) or self.acp_session_id or "baslatilamadi"
                    raise TimeoutError(
                        f"Zed ACP {self.zaman_asimi_sn} saniye yanit vermedi "
                        f"(oturum: {oturum_bilgi})."
                    )
                bekleme = min(bekleme, kalan)
            try:
                satir = self.cikti_kuyrugu.get(timeout=bekleme)
            except queue.Empty:
                # Surec kapandiysa okuyucu once kuyruktaki tum satirlari, sonra None koyar.
                continue
            if satir is None:
                raise RuntimeError(self._alt_surec_hata_mesaji())
            son_etkinlik = time.monotonic()
            satir = satir.strip()
            if not satir or not satir.startswith("{"):
                continue

            try:
                veri = json.loads(satir)
            except json.JSONDecodeError:
                continue

            if "method" in veri and "id" in veri:
                # Kullanici izin karari verirken zaman asimi sayacini durdur.
                self._istemci_istegini_isle(aktif_ajan, veri)
                son_etkinlik = time.monotonic()
                continue

            if veri.get("method") == "session/update":
                update = veri.get("params", {}).get("update", {})
                session_update = update.get("sessionUpdate", "")
                icerik = update.get("content", {})
                if isinstance(icerik, dict) and icerik.get("type") == "text":
                    parca = icerik.get("text", "")
                    if parca:
                        yanit_parcalari.append(parca)
                        self._olay_yayinla(
                            "ajan_akisi",
                            {"ajan": aktif_ajan, "metin": parca, "tur": session_update},
                        )
                elif session_update in ("tool_call", "tool_call_update"):
                    baslik = update.get("title") or update.get("status") or session_update
                    self.iz_ekle(aktif_ajan, f"acp_{session_update}", str(baslik))
                continue

            if veri.get("id") == hedef_id:
                if "error" in veri:
                    raise RuntimeError(f"ACP hatasi ({aktif_ajan}): {veri['error']}")
                return veri.get("result", {}), "".join(yanit_parcalari)

    def ajan_cagir(self, aktif_ajan: str, prompt_metni: str) -> str:
        oturum_id = self.oturum_al_veya_olustur(aktif_ajan)
        self.iz_ekle(
            aktif_ajan,
            "session_prompt_gonderildi",
            prompt_metni[:220],
            {"session_id": oturum_id},
        )
        pid = self._istek_gonder(
            "session/prompt",
            {
                "sessionId": oturum_id,
                "prompt": [{"type": "text", "text": prompt_metni}],
            },
        )
        res, metin = self._yanit_bekle(aktif_ajan, pid)
        self.iz_ekle(
            aktif_ajan,
            "session_prompt_tamam",
            f"stopReason={res.get('stopReason', 'end_turn')}",
            {"session_id": oturum_id},
        )
        return metin

    def kapat(self):
        for bilgi in self.terminaller.values():
            p = bilgi.get("proc")
            if p:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=2)
                    except Exception:
                        p.kill()
                if p.stdout:
                    p.stdout.close()
        if self.proc:
            for akis in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                if akis:
                    try:
                        akis.close()
                    except Exception:
                        pass
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=3)
                except Exception:
                    self.proc.kill()


class CokAjanliOrkestrator:
    """Kullanicidan tek is alir; Ajan 1 -> Ajan 2 -> Ajan 3 zincirini Zed ACP ile yurutur."""

    AJAN_SKILL_KURALLARI = {
        "ajan-1": (
            "skills/ajan1-alma/SKILL.md",
            "skills/ajan1-isleme/SKILL.md",
            "skills/ajan1-teslim/SKILL.md",
        ),
        "ajan-2": (
            "skills/ajan2-alma/SKILL.md",
            "skills/ajan2-isleme/SKILL.md",
            "skills/ajan2-teslim/SKILL.md",
        ),
        "ajan-3": (
            "skills/ajan3-alma/SKILL.md",
            "skills/ajan3-isleme/SKILL.md",
            "skills/ajan3-teslim/SKILL.md",
        ),
    }

    def __init__(
        self,
        ayarlar: dict | None = None,
        secilen_arac: str | None = None,
        izin_callback=None,
        olay_callback=None,
    ):
        self.ayarlar = ayarlar or ayarlari_yukle()
        self.secilen_arac = secilen_arac or self.ayarlar.get("varsayilan_acp_araci", "vibe")
        self.izin_callback = izin_callback
        self.olay_callback = olay_callback
        self.oturum_id = f"oturum-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        self.runs_klasoru = Path(self.ayarlar["cikti_yollari"]["runs_dizini"]) / self.oturum_id
        self.runs_klasoru.mkdir(parents=True, exist_ok=True)
        self.maks_tur = int(self.ayarlar.get("maksimum_geri_gonderme_turu", 2))

    def _skill_talimati(self, ajan: str) -> str:
        yollar = self.AJAN_SKILL_KURALLARI.get(ajan, ())
        if not yollar:
            return ""
        liste = ", ".join(f"`{y}`" for y in yollar)
        return f"Once {liste} dosyalarini okuyup kurallarina uyarak islem yap. "

    @staticmethod
    def _dosya_imzasi(yol: str):
        p = Path(yol)
        if not p.exists():
            return None
        st = p.stat()
        return (st.st_mtime_ns, st.st_size, p.read_bytes())

    @staticmethod
    def _bayat_kayit_kontrolu(ajan1_veri: dict, maks_gun: int = 3) -> list[str]:
        """Ajan 1 kayitlarinda eksik, gecersiz, gelecek veya maks_gun'den eski tarihleri listeler."""
        bugun = datetime.now().date()
        sorunlar: list[str] = []
        for idx, kayit in enumerate(ajan1_veri.get("kayitlar", [])):
            ham_tarih = str(kayit.get("veri_tarihi") or "").strip()
            urun = kayit.get("urun") or f"kayit[{idx}]"
            if not ham_tarih:
                sorunlar.append(f"{urun}: veri_tarihi eksik")
                continue
            try:
                veri_tarihi = date.fromisoformat(ham_tarih[:10])
            except ValueError:
                sorunlar.append(f"{urun}: gecersiz tarih ({ham_tarih})")
                continue
            fark_gun = (bugun - veri_tarihi).days
            if fark_gun > maks_gun:
                sorunlar.append(f"{urun}: {ham_tarih} ({fark_gun} gun eski)")
            elif fark_gun < 0:
                sorunlar.append(f"{urun}: gelecek tarih ({ham_tarih})")
        return sorunlar

    def _durum_bildir(self, aktif_ajan: str, tur: int, mesaj: str, durum: str = "calisiyor"):
        if self.olay_callback:
            self.olay_callback(
                "durum",
                {
                    "oturum_id": self.oturum_id,
                    "aktif_ajan": aktif_ajan,
                    "geri_gonderme_turu": tur,
                    "maks_tur": self.maks_tur,
                    "durum": durum,
                    "mesaj": mesaj,
                },
            )

    def _json_oku(self, yol: str) -> dict:
        p = Path(yol)
        if not p.exists():
            return {}
        return json.loads(p.read_text(encoding="utf-8-sig"))

    def _ara_dosya_yedekle(self, kaynak_yol: str, etiket: str):
        p = Path(kaynak_yol)
        if p.exists():
            hedef = self.runs_klasoru / f"{etiket}_{p.name}"
            shutil.copy2(p, hedef)
            return hedef.as_posix()
        return None

    def kosuyu_yurut(self, kullanici_gorevi: str, red_senaryosu_testi: bool = False) -> dict:
        arac_ayari = self.ayarlar["acp_araclari"].get(self.secilen_arac)
        if not arac_ayari:
            raise ValueError(f"Tanimsiz ACP araci: {self.secilen_arac}")

        baslangic = zaman_damgasi()
        geri_gonderme_turu = 0
        gerekce_notu = ""
        hedef_ajan = "ajan-1"
        son_karar = "basarisiz"
        son_ozet = ""
        ara_dosyalar: list[str] = []

        istemci = GercekZedACPIstemcisi(
            arac_anahtari=self.secilen_arac,
            arac_ayari=arac_ayari,
            calisma_dizini=arac_ayari.get("calisma_dizini", "."),
            izin_callback=self.izin_callback,
            olay_callback=self.olay_callback,
            zaman_asimi_sn=self.ayarlar.get("zaman_asimi_sn"),
        )

        try:
            self._durum_bildir("cekirdek", 0, f"Zed ACP ({arac_ayari['ad']}) baslatiliyor...")
            istemci.baslat()

            simule_bayat_aktif = red_senaryosu_testi

            while True:
                if hedef_ajan == "ajan-1":
                    self._durum_bildir(
                        "ajan-1",
                        geri_gonderme_turu,
                        f"Ajan 1 calisiyor (Tur {geri_gonderme_turu}/{self.maks_tur})...",
                    )
                    ek_talimat = (
                        f"ONCEKI TURDAN GELEN RED GEREKCESI: {gerekce_notu}. Bu gerekceyi dikkate alarak veriyi yeniden topla ve dogrula. "
                        if gerekce_notu
                        else ""
                    )
                    p1 = (
                        f"Sen RetailE Ajan 1 (Dis Veri ve Piyasa Toplayici) rolundesin. "
                        f"Kullanici gorevi: '{kullanici_gorevi}'. {ek_talimat}"
                        f"{self._skill_talimati('ajan-1')}"
                        f"Terminal aracini kullanarak `python src/ajan1_canli.py` betigini calistir. "
                        f"Islem bitince `data/ajan1-hal-cikti.json` dosyasinin uretildigini dogrula ve kisa ozet don."
                    )
                    yanit1 = istemci.ajan_cagir("ajan-1", p1)
                    yedek1 = self._ara_dosya_yedekle("data/ajan1-hal-cikti.json", f"tur{geri_gonderme_turu}_ajan1")
                    if yedek1:
                        ara_dosyalar.append(yedek1)

                    if simule_bayat_aktif:
                        ajan1_veri = self._json_oku("data/ajan1-hal-cikti.json")
                        if ajan1_veri.get("kayitlar"):
                            ajan1_veri["kayitlar"][0]["veri_tarihi"] = "2026-11-20"
                            Path("data/ajan1-hal-cikti.json").write_text(
                                json.dumps(ajan1_veri, ensure_ascii=False, indent=2),
                                encoding="utf-8",
                            )
                            istemci.iz_ekle(
                                "cekirdek",
                                "red_test_kosulu_uygulandi",
                                "Geri gonderme dongusu kaniti icin ilk turda kayitlar[0].veri_tarihi='2026-11-20' (bayat) olarak test edildi.",
                            )
                        simule_bayat_aktif = False

                    hedef_ajan = "ajan-2"

                if hedef_ajan == "ajan-2":
                    self._durum_bildir(
                        "ajan-2",
                        geri_gonderme_turu,
                        f"Ajan 2 calisiyor (Tur {geri_gonderme_turu}/{self.maks_tur})...",
                    )
                    ek_talimat2 = (
                        f"ONCEKI TURDAN GELEN RED GEREKCESI: {gerekce_notu}. "
                        if gerekce_notu
                        else ""
                    )
                    p2 = (
                        f"Sen RetailE Ajan 2 (Analiz ve Fizibilite) rolundesin. "
                        f"Kullanici gorevi: '{kullanici_gorevi}'. {ek_talimat2}"
                        f"{self._skill_talimati('ajan-2')}"
                        f"Terminal aracini kullanarak `python src/ajan2_analiz.py` komutunu calistir. "
                        f"Eger `data/ajan1-hal-cikti.json` icinde bayat tarih veya eksik alan varsa bunu `data/ajan2-red-cikti.json` olarak raporla; "
                        f"aksi halde `data/ajan2-analiz-cikti.json` ciktisini uret."
                    )
                    onceki_analiz_imza = self._dosya_imzasi("data/ajan2-analiz-cikti.json")
                    onceki_red_imza = self._dosya_imzasi("data/ajan2-red-cikti.json")
                    yanit2 = istemci.ajan_cagir("ajan-2", p2)

                    yeni_analiz_imza = self._dosya_imzasi("data/ajan2-analiz-cikti.json")
                    yeni_red_imza = self._dosya_imzasi("data/ajan2-red-cikti.json")
                    analiz_guncellendi = yeni_analiz_imza is not None and yeni_analiz_imza != onceki_analiz_imza
                    red_guncellendi = yeni_red_imza is not None and yeni_red_imza != onceki_red_imza

                    red_zarfi_ham = self._json_oku("data/ajan2-red-cikti.json")
                    gercek_red_zarfi = (
                        red_guncellendi
                        and not analiz_guncellendi
                        and red_zarfi_ham.get("durum") == "red"
                    )
                    ajan1_kontrol = self._json_oku("data/ajan1-hal-cikti.json")
                    bayat_nedenleri = self._bayat_kayit_kontrolu(ajan1_kontrol, maks_gun=3)
                    if gercek_red_zarfi or bayat_nedenleri:
                        red_zarfi = dict(red_zarfi_ham) if gercek_red_zarfi else {}
                        red_zarfi["durum"] = "red"
                        red_zarfi["hedef_ajan"] = red_zarfi.get("hedef_ajan") or "ajan-1"
                        red_zarfi["uretim_zamani"] = zaman_damgasi()
                        if not gercek_red_zarfi and bayat_nedenleri:
                            red_zarfi["gerekce"] = (
                                f"Bayat veya gecersiz veri_tarihi tespit edildi: "
                                f"{', '.join(bayat_nedenleri)} (maksimum yas: 3 gun)."
                            )
                        yedek_red = self._ara_dosya_yedekle("data/ajan2-red-cikti.json", f"tur{geri_gonderme_turu}_ajan2_red")
                        if yedek_red:
                            ara_dosyalar.append(yedek_red)

                        geri_gonderme_turu += 1
                        gerekce_notu = red_zarfi.get("gerekce", "Ajan 1 piyasa verisi bayat/uyumsuz.")
                        istemci.iz_ekle(
                            "ajan-2",
                            "geri_gonderme_red_zarfi",
                            f"Tur {geri_gonderme_turu}/{self.maks_tur} -> Hedef: ajan-1 | Gerekce: {gerekce_notu}",
                            {"red_zarfi": red_zarfi},
                        )
                        if geri_gonderme_turu > self.maks_tur:
                            son_karar = "ust_sinirda_durdu"
                            son_ozet = f"Maksimum geri gonderme siniri ({self.maks_tur} tur) asildi. Son gerekce: {gerekce_notu}"
                            break
                        hedef_ajan = "ajan-1"
                        continue

                    yedek2 = self._ara_dosya_yedekle("data/ajan2-analiz-cikti.json", f"tur{geri_gonderme_turu}_ajan2")
                    if yedek2:
                        ara_dosyalar.append(yedek2)
                    hedef_ajan = "ajan-3"

                if hedef_ajan == "ajan-3":
                    self._durum_bildir(
                        "ajan-3",
                        geri_gonderme_turu,
                        f"Ajan 3 denetliyor (Tur {geri_gonderme_turu}/{self.maks_tur})...",
                    )
                    p3 = (
                        f"Sen RetailE Ajan 3 (Denetim ve Son Cikti) rolundesin. "
                        f"Kullanici gorevi: '{kullanici_gorevi}'. "
                        f"{self._skill_talimati('ajan-3')}"
                        f"Terminal aracini kullanarak `python src/ajan3_denetim.py` komutunu calistir. "
                        f"`data/ajan3-final-cikti.json` ve `reports/final-yonetici-raporu.md` dosyalarini dogrula ve sonucu ozetle."
                    )
                    yanit3 = istemci.ajan_cagir("ajan-3", p3)
                    yedek3 = self._ara_dosya_yedekle("data/ajan3-final-cikti.json", f"tur{geri_gonderme_turu}_ajan3_final")
                    yedek_md = self._ara_dosya_yedekle("reports/final-yonetici-raporu.md", f"tur{geri_gonderme_turu}_rapor")
                    if yedek3:
                        ara_dosyalar.append(yedek3)
                    if yedek_md:
                        ara_dosyalar.append(yedek_md)

                    final_json = self._json_oku("data/ajan3-final-cikti.json")
                    if final_json.get("durum") == "red":
                        geri_gonderme_turu += 1
                        gerekce_notu = final_json.get("gerekce", "Ajan 3 denetim esigi gecilemedi.")
                        hedef_ajan = final_json.get("hedef_ajan", "ajan-2")
                        istemci.iz_ekle(
                            "ajan-3",
                            "geri_gonderme_red_zarfi",
                            f"Tur {geri_gonderme_turu}/{self.maks_tur} -> Hedef: {hedef_ajan} | Gerekce: {gerekce_notu}",
                            {"red_zarfi": final_json},
                        )
                        if geri_gonderme_turu > self.maks_tur:
                            son_karar = "ust_sinirda_durdu"
                            son_ozet = f"Maksimum geri gonderme siniri ({self.maks_tur} tur) asildi. Son gerekce: {gerekce_notu}"
                            break
                        continue

                    son_karar = "onay"
                    rapor_yolu = Path("reports/final-yonetici-raporu.md")
                    son_ozet = rapor_yolu.read_text(encoding="utf-8") if rapor_yolu.exists() else yanit3
                    break

        except Exception as hata:
            son_karar = "hata"
            son_ozet = f"Calisma sirasinda hata olustu: {hata}"
            istemci.iz_ekle("cekirdek", "hata", str(hata))
        finally:
            istemci.kapat()

        bitis = zaman_damgasi()
        oturum_kaydi = {
            "oturum_id": self.oturum_id,
            "acp_session_id": istemci.acp_session_id,
            "acp_ajan_oturumlari": dict(istemci.ajan_oturumlari),
            "baslangic_zamani": baslangic,
            "bitis_zamani": bitis,
            "kullanici_gorevi": kullanici_gorevi,
            "secilen_acp_araci": istemci.acp_ajan_bilgisi,
            "son_durum": son_karar,
            "toplam_geri_gonderme_turu": geri_gonderme_turu,
            "maksimum_geri_gonderme_siniri": self.maks_tur,
            "ara_cikti_dosyalari": ara_dosyalar,
            "arac_izleri": istemci.izler,
            "son_cikti_ozeti": son_ozet,
        }

        kayit_yolu = self.runs_klasoru / "oturum_kaydi.json"
        kayit_yolu.write_text(json.dumps(oturum_kaydi, ensure_ascii=False, indent=2), encoding="utf-8")

        birlesik_yol = Path(self.ayarlar["cikti_yollari"]["birlesik_rapor"])
        birlesik_yol.parent.mkdir(parents=True, exist_ok=True)
        birlesik_yol.write_text(json.dumps(oturum_kaydi, ensure_ascii=False, indent=2), encoding="utf-8")

        self._durum_bildir(
            "tamamlandi",
            geri_gonderme_turu,
            f"Oturum tamamlandi ({son_karar}). Kayit: {kayit_yolu}",
            durum=son_karar,
        )
        return oturum_kaydi


def main():
    gorev = " ".join(sys.argv[1:]).strip() or (
        "Antalya hal guncel sebze-meyve fiyatlarini topla, RetailE G2 satis verisiyle birlestirip "
        "haftalik tedarik ve raf fiyati fizibilite raporu olustur."
    )
    ork = CokAjanliOrkestrator()
    sonuc = ork.kosuyu_yurut(gorev)
    print(f"\n[OTURUM TAMAMLANDI] ID: {sonuc['oturum_id']} | Durum: {sonuc['son_durum']}")
    print(f"Kayit dosyasi: runs/{sonuc['oturum_id']}/oturum_kaydi.json")


if __name__ == "__main__":
    main()
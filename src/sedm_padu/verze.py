"""Volitelná kontrola nové verze na veřejném GitHub API pro CLI (nikdy při importu)."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, TextIO

REPO = "sedm-padu"
API_URL = f"https://api.github.com/repos/MikeJeGit/{REPO}/releases/latest"
ENV_NAZEV = "KONTROLA_VERZE"
INTERVAL_SEKUND = 86400
TIMEOUT_SEKUND = 3.0
MAX_BAJTU = 65536
AKTUALIZACE = f"pip install --upgrade git+https://github.com/MikeJeGit/{REPO}.git"

_VERZE_RE = re.compile(r"^v?(\d{1,5})\.(\d{1,5})\.(\d{1,5})$")
_ODKAZ_RE = re.compile(r"^https://github\.com/MikeJeGit/" + re.escape(REPO) + r"/releases/[A-Za-z0-9._~/%+-]+$")


@dataclass(frozen=True)
class NovaVerze:
    aktualni: str
    nova: str
    odkaz: str
    aktualizace: str = AKTUALIZACE

    def zprava(self) -> str:
        return (
            f"Vyšla nová verze {self.nova} (máte {self.aktualni})\n"
            f"Vydání: {self.odkaz}\n"
            f"Jak aktualizovat: {self.aktualizace}"
        )


def rozparsuj_verzi(text: object) -> tuple[int, int, int] | None:
    if not isinstance(text, str):
        return None
    m = _VERZE_RE.fullmatch(text.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def formatuj_verzi(verze: tuple[int, int, int]) -> str:
    return f"{verze[0]}.{verze[1]}.{verze[2]}"


def je_novejsi(kandidat: str, aktualni: str) -> bool:
    k = rozparsuj_verzi(kandidat)
    a = rozparsuj_verzi(aktualni)
    if k is None or a is None:
        return False
    return k > a


def over_odkaz(url: object) -> str | None:
    if not isinstance(url, str):
        return None
    cisty = url.strip()
    if not _ODKAZ_RE.fullmatch(cisty):
        return None
    parsed = urllib.parse.urlsplit(cisty)
    if parsed.scheme != "https" or parsed.netloc != "github.com":
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    if not parsed.path.startswith(f"/MikeJeGit/{REPO}/releases/"):
        return None
    if ".." in parsed.path.split("/"):
        return None
    return cisty


def vychozi_cache_cesta() -> Path:
    baze = os.environ.get("XDG_CACHE_HOME", "").strip()
    # Relativní cestu má program podle specifikace XDG ignorovat
    koren = Path(baze) if os.path.isabs(baze) else (Path.home() / ".cache")
    return koren / REPO / "kontrola_verze.json"


def vychozi_config_cesta() -> Path:
    baze = os.environ.get("XDG_CONFIG_HOME", "").strip()
    koren = Path(baze) if os.path.isabs(baze) else (Path.home() / ".config")
    return koren / REPO / "config.json"


def _nacti_config_priznak(config_cesta: Path | None = None) -> bool | None:
    cesta = config_cesta or vychozi_config_cesta()
    try:
        data = json.loads(cesta.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("kontrola_verze"), bool):
            return data["kontrola_verze"]
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    return None


def _parsuj_env_bool(env: dict[str, str] | None = None) -> bool | None:
    zdroj = os.environ if env is None else env
    raw = zdroj.get(ENV_NAZEV)
    if raw is None or raw.strip() == "":
        return None
    hodnota = raw.strip().lower()
    if hodnota in ("0", "false", "ne", "off", "no"):
        return False
    if hodnota in ("1", "true", "ano", "on", "yes"):
        return True
    return None


def je_povolena(
    *,
    vychozi: bool,
    povoleno: bool | None = None,
    config_cesta: Path | None = None,
    env: dict[str, str] | None = None,
) -> bool:
    env_val = _parsuj_env_bool(env)
    if env_val is not None:
        return env_val
    if povoleno is not None:
        return bool(povoleno)
    cfg_val = _nacti_config_priznak(config_cesta)
    if cfg_val is not None:
        return cfg_val
    return vychozi


def _bezpecny_etag(raw: object) -> str | None:
    if not isinstance(raw, str):
        return None
    cisty = raw.strip()
    if not cisty or len(cisty) > 200 or "\r" in cisty or "\n" in cisty:
        return None
    return cisty


class _BezPresmerovani(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener_pro(url: str) -> urllib.request.OpenerDirector:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    handlers: list[urllib.request.BaseHandler] = [_BezPresmerovani()]
    if host in ("127.0.0.1", "localhost", "::1"):
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def _zpracuj_vydani(data: object) -> tuple[str, str] | None:
    if not isinstance(data, dict):
        return None
    if data.get("draft") or data.get("prerelease"):
        return None
    verze_tuple = rozparsuj_verzi(data.get("tag_name"))
    if verze_tuple is None:
        return None
    odkaz = over_odkaz(data.get("html_url"))
    if odkaz is None:
        return None
    return (formatuj_verzi(verze_tuple), odkaz)


def _nacti_cache(cesta: Path | None) -> dict[str, object]:
    if cesta is None:
        return {}
    try:
        data = json.loads(cesta.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    return {}


def _uloz_cache(cesta: Path | None, stav: dict[str, object]) -> None:
    if cesta is None:
        return
    tmp = None
    try:
        cesta.parent.mkdir(parents=True, exist_ok=True)
        # Náhodné jméno: souběžné běhy si soubor nepřepíšou a nejde podstrčit odkaz
        fd, tmp = tempfile.mkstemp(prefix=cesta.name, suffix=".tmp", dir=cesta.parent)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(stav, f, ensure_ascii=False)
        os.replace(tmp, cesta)
    except OSError:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _over_api_url(url: str) -> None:
    casti = urllib.parse.urlsplit(url)
    mistni = casti.scheme == "http" and casti.hostname in ("127.0.0.1", "localhost", "::1")
    if casti.scheme != "https" and not mistni:
        raise ValueError(f"Adresa kontroly verze musí začínat https://: {url!r}")


def zkontroluj_verzi(
    aktualni: str,
    *,
    api_url: str | None = None,
    timeout: float = TIMEOUT_SEKUND,
    interval: float = INTERVAL_SEKUND,
    povoleno: bool | None = None,
    vychozi_povoleno: bool = True,
    cache_cesta: Path | None = None,
    config_cesta: Path | None = None,
    casovac: Callable[[], float] | None = None,
    vynutit: bool = False,
    pri_chybe: Callable[[str], None] | None = None,
) -> NovaVerze | None:
    if not je_povolena(vychozi=vychozi_povoleno, povoleno=povoleno, config_cesta=config_cesta):
        return None
    cil_url = api_url or API_URL
    _over_api_url(cil_url)

    cesta = cache_cesta if cache_cesta is not None else vychozi_cache_cesta()
    ted = (casovac or time.time)()
    stav = _nacti_cache(cesta)
    posledni_cas = stav.get("checked_at")
    if (
        not vynutit
        and isinstance(posledni_cas, (int, float))
        and 0 <= ted - float(posledni_cas) < interval
    ):
        nova = stav.get("latest_version")
        odkaz = over_odkaz(stav.get("url"))
        if isinstance(nova, str) and odkaz and je_novejsi(nova, aktualni):
            return NovaVerze(aktualni=aktualni, nova=nova, odkaz=odkaz)
        return None

    etag = _bezpecny_etag(stav.get("etag"))
    hlavicky = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": f"{REPO}/{aktualni}",
    }
    if etag:
        hlavicky["If-None-Match"] = etag

    # Při výpadku sítě i odpovědi 304 zůstává, co už víme. Zahodí to jen nová odpověď nebo 404.
    # Nepovedený dotaz se nepočítá jako dnešní kontrola, takže se příště zkusí znovu.
    chyba: str | None = None
    novy_stav: dict[str, object] = {**{k: stav[k] for k in ("latest_version", "url") if k in stav}, "checked_at": ted}
    if etag:
        novy_stav["etag"] = etag

    req = urllib.request.Request(cil_url, headers=hlavicky, method="GET")
    opener = _opener_pro(cil_url)
    try:
        with opener.open(req, timeout=timeout) as resp:
            novy_etag = _bezpecny_etag(resp.headers.get("ETag"))
            telo = resp.read(MAX_BAJTU + 1)
            vydani = _zpracuj_vydani(json.loads(telo.decode("utf-8"))) if len(telo) <= MAX_BAJTU else None
            novy_stav = {"checked_at": ted}
            if vydani is not None:
                novy_stav["latest_version"], novy_stav["url"] = vydani
                if novy_etag:
                    novy_stav["etag"] = novy_etag
    except urllib.error.HTTPError as e:
        try:
            if e.code == 304:
                novy_etag = _bezpecny_etag(e.headers.get("ETag")) if e.headers else None
                if novy_etag:
                    novy_stav["etag"] = novy_etag
            elif e.code == 404:
                novy_stav = {"checked_at": ted}
            else:
                chyba = f"GitHub odpověděl {e.code}"
        finally:
            e.close()
    except Exception as e:
        chyba = f"GitHub se neozval: {e}"

    if chyba is None:
        _uloz_cache(cesta, novy_stav)
    elif pri_chybe is not None:
        pri_chybe(chyba)
    nova = novy_stav.get("latest_version")
    odkaz = over_odkaz(novy_stav.get("url"))
    if isinstance(nova, str) and odkaz and je_novejsi(nova, aktualni):
        return NovaVerze(aktualni=aktualni, nova=nova, odkaz=odkaz)
    return None


def spust_pripominku_na_pozadi(
    aktualni: str,
    *,
    vystup: TextIO | None = None,
    api_url: str | None = None,
    timeout: float = TIMEOUT_SEKUND,
    cache_cesta: Path | None = None,
    config_cesta: Path | None = None,
) -> threading.Thread | None:
    """Volitelná připomínka v CLI. Ve výchozím stavu vypnutá; nikdy neběží při importu."""
    if not je_povolena(vychozi=False, config_cesta=config_cesta):
        return None
    cil = vystup or sys.stderr

    def _prace() -> None:
        vysledek = zkontroluj_verzi(
            aktualni,
            api_url=api_url,
            timeout=timeout,
            vychozi_povoleno=False,
            cache_cesta=cache_cesta,
            config_cesta=config_cesta,
        )
        if vysledek is not None:
            print(vysledek.zprava(), file=cil)

    vlakno = threading.Thread(target=_prace, name=f"{REPO}-kontrola-verze", daemon=True)
    vlakno.start()
    return vlakno

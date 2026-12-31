"""Rozpoznávání a skloňování českých akademických a profesních titulů."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import unicodedata

_VYJIMKY_PATH = Path(__file__).resolve().parent / "data" / "vyjimky.json"


def _nacti_tituly() -> tuple[list[str], list[str], dict[str, dict[str, object]]]:
    with _VYJIMKY_PATH.open(encoding="utf-8") as f:
        data = json.load(f)
    pred = sorted(data["tituly_pred"], key=len, reverse=True)
    za = sorted(data["tituly_za"], key=len, reverse=True)
    osloveni = data["tituly_osloveni"]
    return pred, za, osloveni


TITULY_PRED, TITULY_ZA, TITULY_OSLOVENI = _nacti_tituly()


# Tituly psané bez tečky (Ing Petr Novák) a volnější zápis titulů za jménem (PhD, Ph. D.)
_BEZ_TECKY = frozenset({
    "prof.", "doc.", "Ing.", "MUDr.", "MDDr.", "MVDr.", "JUDr.", "PhDr.", "RNDr.",
    "PharmDr.", "ThDr.", "PaedDr.", "Mgr.", "MgA.", "Bc.", "BcA.",
})
_VOLNE_ZA = frozenset({"Ph.D.", "Th.D.", "CSc.", "DrSc.", "DSc.", "MSc.", "DiS."})


# Delší vstup není jedno jméno. Mez drží rozbor titulů rychlý i u nesmyslných dat.
MAX_DELKA = 300


@dataclass(frozen=True)
class RozlozeneJmeno:
    tituly_pred: tuple[str, ...]
    jmeno_casti: tuple[str, ...]
    tituly_za: tuple[str, ...]


def _match_prefix_title(text: str) -> tuple[str, str] | None:
    stripped = text.lstrip()
    for titul in TITULY_PRED:
        pat = re.escape(titul).replace(r"\ ", r"\s*")
        # Za tečkou může mezera chybět: Ing.Petr Novák
        m = re.match(rf"^({pat})(?:(?=\s|$|,)|(?<=\.)(?=\w))", stripped, flags=re.IGNORECASE)
        if m is None and titul in _BEZ_TECKY:
            m = re.match(rf"^({re.escape(titul[:-1])})(?=\s+\w)", stripped, flags=re.IGNORECASE)
        if m:
            rest = stripped[m.end() :].lstrip(" ,")
            return titul, rest
    return None


def _match_suffix_title(text: str) -> tuple[str, str] | None:
    stripped = text.rstrip(" ,")
    for titul in TITULY_ZA:
        pat = re.escape(titul)
        m = re.search(rf"(?:^|[\s,])({pat})$", stripped, flags=re.IGNORECASE)
        if m is None and titul in _VOLNE_ZA:
            m = re.search(rf"[\s,]({pat.replace(re.escape('.'), r'[.]?[ ]?')})$", stripped)
        if m:
            before = stripped[: m.start()].rstrip(" ,")
            return titul, before
    return None


def rozloz_tituly(text: str) -> RozlozeneJmeno:
    """Oddělí akademické a profesní tituly před jménem a za jménem."""
    s = unicodedata.normalize("NFC", text or "")
    s = re.sub(r"\s+", " ", s.strip())
    # Novák - Dvořák i dlouhé pomlčky z Wordu jsou totéž co Novák-Dvořák
    s = re.sub(r"\s*[\u2010-\u2015]\s*|\s+-\s+", "-", s)
    if not s:
        return RozlozeneJmeno((), (), ())
    if len(s) > MAX_DELKA:
        return RozlozeneJmeno((), tuple(s.split(" ")), ())

    pred: list[str] = []
    za: list[str] = []

    # Zpracuj tituly před jménem včetně spojky „et“ (např. Mgr. et Mgr.)
    while True:
        res = _match_prefix_title(s)
        if res is None:
            break
        titul, s = res
        pred.append(titul)
        m_et = re.match(r"^et\s+", s, flags=re.IGNORECASE)
        if m_et:
            # Zkontroluj, zda za „et“ následuje další titul
            after_et = s[m_et.end() :]
            if _match_prefix_title(after_et) is not None:
                pred.append("et")
                s = after_et

    # Zpracuj tituly za jménem (odzadu)
    while True:
        res = _match_suffix_title(s)
        if res is None:
            break
        titul, s = res
        za.insert(0, titul)

    s = s.strip(" ,")
    casti = tuple(tok for tok in s.split(" ") if tok) if s else ()
    return RozlozeneJmeno(tuple(pred), casti, tuple(za))


def nejvyssi_titul_osloveni(
    tituly_pred: tuple[str, ...],
    tituly_za: tuple[str, ...],
    pohlavi: str,
) -> str | None:
    """Vrátí české oslovení nejvyšším titulem (např. „pane doktore“ / „paní inženýrko“)."""
    if pohlavi not in ("M", "F"):
        return None
    vsechny = [t for t in (*tituly_pred, *tituly_za) if t.lower() != "et"]
    nejlepsi: tuple[int, str] | None = None
    for t in vsechny:
        info = TITULY_OSLOVENI.get(t)
        if not info:
            # Zkus case-insensitive shodu
            for k, v in TITULY_OSLOVENI.items():
                if k.lower() == t.lower():
                    info = v
                    break
        if info:
            prio = int(info["priorita"])
            tvar = str(info[pohlavi])
            if nejlepsi is None or prio > nejlepsi[0]:
                nejlepsi = (prio, tvar)
    return nejlepsi[1] if nejlepsi else None

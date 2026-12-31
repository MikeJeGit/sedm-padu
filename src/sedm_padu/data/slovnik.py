"""Načítání slovníku ověřených křestních jmen a příjmení z přiloženého korpusu (ČSÚ + Wikidata CC0)."""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
import unicodedata

_DATA_DIR = Path(__file__).resolve().parent
DEFAULT_CORPUS_CSV = _DATA_DIR / "korpus_jmen.csv"


def _klic(jmeno: str) -> str:
    return unicodedata.normalize("NFC", jmeno).strip().lower()


def bez_diakritiky(text: str) -> str:
    rozlozeny = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(ch for ch in rozlozeny if not unicodedata.combining(ch))


class SlovnikJmen:
    """Paměťový index ověřených křestních jmen a příjmení pro určení pohlaví a jistoty."""

    def __init__(self) -> None:
        # lower_name -> set of genders ('M', 'F', 'U')
        self.krestni: dict[str, set[str]] = {}
        self.prijmeni: dict[str, set[str]] = {}
        # Příjmení na -á zapsaná bez diakritiky (cerna, mala), aby šlo poznat chybějící háčky a čárky
        self._na_a_bez_diakritiky: set[str] = set()
        # kral -> {král: počet nositelů na Wikidatech}, jen mužská příjmení
        self._muzska_podle_ascii: dict[str, dict[str, int]] = {}

    def nacti_z_csv(self, cesta: Path) -> bool:
        if not cesta.exists():
            return False
        with cesta.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                klic = _klic(row["jmeno"])
                if not klic:
                    continue
                typ = row["typ"].strip()
                if typ in ("krestni", "prijmeni"):
                    getattr(self, typ).setdefault(klic, set()).add(row["pohlavi"].strip())
                    if typ == "prijmeni" and klic.endswith("á"):
                        self._na_a_bez_diakritiky.add(bez_diakritiky(klic))
                    if typ == "prijmeni" and row["pohlavi"].strip() == "M":
                        podoby = self._muzska_podle_ascii.setdefault(bez_diakritiky(klic), {})
                        podoby[klic] = int(row.get("cetnost_wd") or 0)
        return True

    def chybi_diakritika(self, prijmeni: str) -> bool:
        """True u ženských příjmení Cerna nebo Mala, která jsou nejspíš Černá a Malá."""
        klic = _klic(prijmeni)
        # Novakova a Zelenska mají v pravidlech bezpečný tvar i bez čárky
        if klic.endswith(("ova", "eva", "ska", "cka")):
            return False
        return klic.isascii() and klic in self._na_a_bez_diakritiky

    def podoba_s_diakritikou(self, prijmeni: str) -> str | None:
        """U příjmení Kral vrátí Král, když je podoba s háčky a čárkami aspoň pětkrát častější."""
        klic = _klic(prijmeni)
        if not klic.isascii():
            return None
        podoby = self._muzska_podle_ascii.get(klic, {})
        nejcastejsi = max(podoby, key=lambda p: podoby[p], default=klic)
        if nejcastejsi == klic or podoby[nejcastejsi] < 5 * podoby.get(klic, 0):
            return None
        return nejcastejsi.capitalize()

    def ma_krestni(self, jmeno: str) -> bool:
        return _klic(jmeno) in self.krestni

    def ma_prijmeni(self, prijmeni: str) -> bool:
        return _klic(prijmeni) in self.prijmeni

    def pohlavi_krestni(self, jmeno: str) -> set[str]:
        return set(self.krestni.get(_klic(jmeno), ()))

    def pohlavi_prijmeni(self, prijmeni: str) -> set[str]:
        return set(self.prijmeni.get(_klic(prijmeni), ()))


@lru_cache(maxsize=1)
def nacti_slovnik() -> SlovnikJmen:
    slovnik = SlovnikJmen()
    if DEFAULT_CORPUS_CSV.exists():
        slovnik.nacti_z_csv(DEFAULT_CORPUS_CSV)
    return slovnik

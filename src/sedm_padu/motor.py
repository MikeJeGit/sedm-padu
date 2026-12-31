"""Hlavní rozhraní modulu: urci_pohlavi, sklonuj a osloveni."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from functools import lru_cache

from sedm_padu.data.slovnik import SlovnikJmen, bez_diakritiky, nacti_slovnik
from sedm_padu.pravidla import (
    _CIZI_ZNAKY_RE,
    VysledekSlova,
    _je_platne_jmeno,
    _min_jistota,
    _nevim_vysledek,
    nacti_vyjimky,
    sklonuj_slovo,
)
from sedm_padu.tituly import MAX_DELKA, RozlozeneJmeno, nejvyssi_titul_osloveni, rozloz_tituly


@dataclass(frozen=True)
class VysledekPohlavi:
    pohlavi: str  # "M" | "F" | "nejasne"
    jistota: str  # "jisté" | "odhad" | "nevím"
    duvod: str


@dataclass(frozen=True)
class VysledekSklonovani:
    vstup: str
    tituly_pred: tuple[str, ...]
    jmeno: str
    prijmeni: str
    tituly_za: tuple[str, ...]
    pohlavi: str
    pohlavi_jistota: str
    pady: dict[int, str]
    varianty: dict[int, list[str]]
    jmeno_pady: dict[int, str] | None
    prijmeni_pady: dict[int, str] | None
    rodina: str | None
    rodina_varianty: list[str]
    vzor_jmeno: str | None
    vzor_prijmeni: str | None
    jistota: str
    duvod_jistoty: str

    def pad(self, cislo: int) -> str:
        """Vrátí vyskloňovaný tvar pro zadaný pád (1 až 7)."""
        if cislo not in self.pady:
            raise ValueError(f"Neplatné číslo pádu: {cislo!r}. Povoleny jsou hodnoty 1 až 7.")
        return self.pady[cislo]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["tituly_pred"] = list(self.tituly_pred)
        d["tituly_za"] = list(self.tituly_za)
        d["pady"] = {str(k): v for k, v in self.pady.items()}
        d["varianty"] = {str(k): v for k, v in self.varianty.items()}
        if self.jmeno_pady is not None:
            d["jmeno_pady"] = {str(k): v for k, v in self.jmeno_pady.items()}
        if self.prijmeni_pady is not None:
            d["prijmeni_pady"] = {str(k): v for k, v in self.prijmeni_pady.items()}
        return d


@dataclass(frozen=True)
class VysledekOsloveni:
    text: str
    pouzita_nahrada: bool
    pohlavi: str
    jistota: str
    styl: str
    duvod: str

    def to_dict(self) -> dict:
        return asdict(self)


_PRILIS_DLOUHE = f"vstup je delší než {MAX_DELKA} znaků, takže to není jedno jméno"


def _over_text(*hodnoty: object) -> None:
    for h in hodnoty:
        if h is not None and not isinstance(h, str):
            raise TypeError(f"Jméno musí být text, ne {type(h).__name__}.")


def _normalizuj_pohlavi(pohlavi: str | None) -> str | None:
    if pohlavi is None:
        return None
    p = pohlavi.strip().lower()
    if p in ("m", "muz", "muž", "male", "m."):
        return "M"
    if p in ("f", "z", "ž", "zena", "žena", "female", "ž."):
        return "F"
    if p in ("u", "nejasne", "nejasné", "unisex", ""):
        return None
    raise ValueError(f"Neznámá hodnota pohlaví: {pohlavi!r}. Použijte 'M', 'F' nebo None.")


_PAN_PANI = {"pan": "M", "pán": "M", "paní": "F", "pani": "F", "slečna": "F"}
# Slova, která k příjmení patří, ale neskloňují se (van Beethoven, de Niro)
_CASTICE = frozenset({
    "van", "von", "der", "den", "de", "da", "di", "du", "del", "della", "dos", "la", "le",
    "ten", "ter", "zu", "zum", "af", "av", "bin", "ibn", "al", "el", "z", "ze",
})
# Příjmení, která v češtině nosí muži i ženy ve stejném tvaru, takže z nich pohlaví nepoznáme
_SPOLECNA_ZAKONCENI = (
    "o", "i", "y", "u", "ů", "í", "é", "ých", "ův", "ůj", "uk", "yk", "yan", "ian", "jan", "dze",
)


@lru_cache(maxsize=None)
def _seznam(klic: str) -> frozenset[str]:
    return frozenset(x.lower() for x in nacti_vyjimky()[klic])


def _je_vietnamske(slovo: str) -> bool:
    return bez_diakritiky(slovo) in _seznam("vietnamska_prijmeni")


def _neurcite_poradi(casti: tuple[str, ...] | list[str], slovnik: SlovnikJmen) -> str | None:
    """Důvod, proč se nedá poznat, co je jméno a co příjmení (Novák Petr, Nguyen Van Nam)."""
    prvni, posledni = casti[0], casti[-1]
    if any("," in c for c in casti):
        return "jméno obsahuje čárku, zadejte jméno a příjmení zvlášť"
    if slovnik.ma_krestni(posledni) and not slovnik.ma_krestni(prvni) and (
        slovnik.ma_prijmeni(prvni) or prvni.lower().endswith("ová")
    ):
        return "vypadá to na příjmení před jménem, zadejte je v pořadí jméno a příjmení"
    ceske_na_konci = posledni.lower().endswith("ová") or (
        slovnik.ma_prijmeni(posledni) and not _je_vietnamske(posledni)
    )
    if _je_vietnamske(prvni) and not ceske_na_konci:
        return "vietnamské jméno může mít příjmení na začátku, zadejte jméno a příjmení zvlášť"
    return None


def _zacatek_prijmeni(casti: tuple[str, ...] | list[str], slovnik: SlovnikJmen) -> int:
    """Kde v celém jménu začíná příjmení (Jana | Nováková Dvořáková, Ludwig | van Beethoven)."""
    if casti[0].islower() and casti[0] in _CASTICE:
        return 0
    i = len(casti) - 1
    while i > 1:
        predchozi = casti[i - 1]
        if predchozi.lower() in _CASTICE or (
            not slovnik.ma_krestni(predchozi)
            and (slovnik.ma_prijmeni(predchozi) or predchozi.lower().endswith("ová"))
        ):
            i -= 1
        else:
            break
    return i


def _bez_diakritiky_opatrne(v: VysledekSlova, slovnik: SlovnikJmen) -> VysledekSlova:
    """Kral je nejspíš Král: když by se tím změnil 5. pád (Krale, Králi), tvar se radši neurčí."""
    if v.pohlavi != "M" or v.jistota == "nevím":
        return v
    for cast in v.slovo.split("-"):
        podoba = slovnik.podoba_s_diakritikou(cast)
        if podoba is None:
            continue
        duvod = f"příjmení je nejspíš zapsané bez háčků a čárek ({podoba})"
        tvar = sklonuj_slovo(cast, "M", "prijmeni", True).pady[5]
        if bez_diakritiky(tvar) != bez_diakritiky(sklonuj_slovo(podoba, "M", "prijmeni", True).pady[5]):
            return _nevim_vysledek(v.slovo, "M", "prijmeni", duvod)
        v = replace(v, jistota="odhad", duvod_jistoty=duvod)
    return v


def _sklonuj_prijmeni(prijmeni: str, pohlavi: str, slovnik: SlovnikJmen) -> VysledekSlova:
    """Vyskloňuje příjmení, i když má víc slov (Nováková Dvořáková, van Beethoven, Žižka z Trocnova)."""
    slova = prijmeni.split(" ")
    if pohlavi == "F" and any(slovnik.chybi_diakritika(c) for s in slova for c in s.split("-")):
        return _nevim_vysledek(prijmeni, pohlavi, "prijmeni", "příjmení je nejspíš zapsané bez háčků a čárek (Cerna, Černá)")
    if len(slova) == 1:
        return _bez_diakritiky_opatrne(
            sklonuj_slovo(prijmeni, pohlavi, "prijmeni", slovnik.ma_prijmeni(prijmeni)), slovnik
        )
    tvary: list[dict[int, str]] = []
    vysledky: list[VysledekSlova] = []
    za_predlozkou = False
    for poradi, slovo in enumerate(slova):
        je_castice = slovo.lower() in _CASTICE and poradi < len(slova) - 1
        if za_predlozkou or je_castice:
            tvary.append({i: slovo for i in range(1, 8)})
            za_predlozkou = za_predlozkou or slovo.lower() in ("z", "ze")
            continue
        v = _bez_diakritiky_opatrne(sklonuj_slovo(slovo, pohlavi, "prijmeni", slovnik.ma_prijmeni(slovo)), slovnik)
        vysledky.append(v)
        tvary.append(v.pady)
    pady = {i: " ".join(t[i] for t in tvary) for i in range(1, 8)}
    jistota = "odhad"
    for v in vysledky:
        jistota = _min_jistota(jistota, v.jistota)
    rodina = None
    if len(vysledky) == len(slova) and all(v.rodina for v in vysledky):
        rodina = " ".join(v.rodina or "" for v in vysledky)
    return VysledekSlova(
        slovo=prijmeni,
        pohlavi=pohlavi,
        typ="prijmeni",
        pady=pady,
        varianty={i: [pady[i]] for i in range(1, 8)},
        rodina=rodina,
        rodina_varianty=[rodina] if rodina else [],
        vzor=" + ".join(v.vzor for v in vysledky) or "nesklonné",
        jistota=jistota,
        duvod_jistoty="víceslovné příjmení skloňované po částech",
    )


def _pohlavi_z_prijmeni(prijmeni: str, slovnik: SlovnikJmen) -> VysledekPohlavi:
    s = prijmeni.strip()
    if not s:
        return VysledekPohlavi("nejasne", "nevím", "chybí příjmení")
    ok, duvod = _je_platne_jmeno(s)
    if not ok:
        return VysledekPohlavi("nejasne", "nevím", duvod)
    # U dvojitého příjmení rozhoduj podle první a poslední části
    casti = [c for c in s.split("-") if c]
    posl = casti[-1]
    low = posl.lower()

    if low.endswith("ová") and len(posl) >= 5:
        return VysledekPohlavi("F", "jisté", "příjmení končí na -ová")
    if low.endswith("á") and len(posl) >= 3:
        return VysledekPohlavi("F", "jisté", "přídavné ženské příjmení na -á")
    if low.endswith("ý") and len(posl) >= 3:
        return VysledekPohlavi("M", "jisté", "přídavné mužské příjmení na -ý")
    if low.endswith(("ů", "í")):
        return VysledekPohlavi("nejasne", "nevím", "příjmení na -ů/-í je společné pro muže i ženy")
    if low.endswith(("skyj", "ckyj", "skij", "ckij")):
        return VysledekPohlavi("M", "jisté", "mužské příjmení na -skyj/-skij")
    if low.endswith(_SPOLECNA_ZAKONCENI) or _CIZI_ZNAKY_RE.search(posl) or _je_vietnamske(posl):
        return VysledekPohlavi("nejasne", "nevím", f"příjmení „{s}“ mohou mít ve stejném tvaru muži i ženy")

    # Kontrola ve slovníku
    genders = slovnik.pohlavi_prijmeni(s)
    if genders == {"F"}:
        return VysledekPohlavi("F", "jisté", "ženské příjmení ve slovníku")
    if genders == {"M"}:
        # Poznámka: mužské příjmení v ČR může ojediněle nést i žena v nepřechýlené podobě,
        # ale bez křestního jména jde o spolehlivý odhad mužského pohlaví.
        return VysledekPohlavi("M", "odhad", "mužský tvar příjmení (bez křestního jména)")
    if low.endswith(("ák", "ík", "ek", "ěk", "ec", "ář", "ař", "ač", "áč", "eš", "uš", "oš", "ka", "ra")):
        return VysledekPohlavi("M", "odhad", "česky vypadající mužský tvar příjmení bez křestního jména")
    return VysledekPohlavi("nejasne", "nevím", "z příjmení nelze určit pohlaví")


def _pohlavi_z_krestniho(jmeno: str, slovnik: SlovnikJmen) -> VysledekPohlavi:
    s = jmeno.strip()
    if not s:
        return VysledekPohlavi("nejasne", "nevím", "chybí křestní jméno")
    if s.lower() in _PAN_PANI:
        return VysledekPohlavi(_PAN_PANI[s.lower()], "jisté", f"zadáno „{s}“")
    ok, duvod = _je_platne_jmeno(s)
    if not ok:
        return VysledekPohlavi("nejasne", "nevím", duvod)
    low = s.lower()
    vyjimky = nacti_vyjimky()
    if low in _seznam("obourodna_jmena"):
        return VysledekPohlavi("nejasne", "nevím", f"jméno „{s}“ je obourodné")

    if low in _seznam("muzska_domacka_na_a"):
        return VysledekPohlavi("M", "jisté", "mužské křestní jméno na -a")
    if low in _seznam("zenska_jmena_na_a"):
        return VysledekPohlavi("F", "jisté", "ženské křestní jméno z tabulky výjimek")
    if low in _seznam("zeny_na_souhlasku_nesklonne") or low in _seznam("zeny_na_samohlasku_nesklonne"):
        return VysledekPohlavi("F", "jisté", "ženské křestní jméno z tabulky výjimek")
    if any(k.lower() == low for k in vyjimky["tvarove_vyjimky_f"]):
        return VysledekPohlavi("F", "jisté", "ženské křestní jméno z tabulky výjimek")
    if any(k.lower() == low for k in vyjimky["tvarove_vyjimky_m"]):
        return VysledekPohlavi("M", "jisté", "mužské křestní jméno z tabulky výjimek")

    genders = slovnik.pohlavi_krestni(s)
    if genders == {"M"}:
        return VysledekPohlavi("M", "jisté", "mužské křestní jméno ve slovníku")
    if genders == {"F"}:
        return VysledekPohlavi("F", "jisté", "ženské křestní jméno ve slovníku")
    if "U" in genders or genders == {"M", "F"}:
        return VysledekPohlavi("nejasne", "nevím", f"jméno „{s}“ je ve slovníku pro obě pohlaví")

    # Morfologická heuristika pro jména mimo slovník
    if low.endswith(("a", "ie", "še", "ce")) and len(s) >= 3:
        return VysledekPohlavi("F", "odhad", "křestní jméno končící na -a/-ie/-še (odhad)")
    if low.endswith(("slav", "mír", "mil", "ij", "ek", "ěk", "ík", "áš", "oš")) and not _CIZI_ZNAKY_RE.search(s):
        return VysledekPohlavi("M", "odhad", "mužské zakončení křestního jména (odhad)")
    # Neznámé cizí jméno na souhlásku nebo -o (Linh, Hiroko) může být mužské i ženské, nehádáme
    return VysledekPohlavi("nejasne", "nevím", "z křestního jména nelze určit pohlaví")


# Jurečka, Dvořáček, Kovářík: přípony, které cizí příjmení nemívají
_CESKA_ZAKONCENI = ("ák", "ík", "ek", "ěk", "ec", "ář", "ař", "ač", "áč", "eš", "uš", "oš", "ka")


def _muze_byt_zena(prijmeni: str, slovnik: SlovnikJmen) -> bool:
    """Příjmení má ženský tvar: Nováková, Radwańska, Ivanova. Láska a Novák ne."""
    vp = _pohlavi_z_prijmeni(prijmeni, slovnik)
    if vp.pohlavi == "F":
        return True
    return not slovnik.ma_prijmeni(prijmeni) and prijmeni.lower().endswith(("ska", "cka", "dzka", "ova", "owa", "eva", "ewa"))


def _je_ceske_prijmeni(prijmeni: str, slovnik: SlovnikJmen) -> bool:
    """Příjmení, ke kterému je ve slovníku i ženská podoba (Novák a Nováková), známé na -í/-ů nebo s českou příponou."""
    low = prijmeni.strip().lower()
    if low.endswith(_CESKA_ZAKONCENI):
        return True
    if not slovnik.ma_prijmeni(low):
        return False
    if low.endswith(("í", "ů")):
        return True
    zaklady = {low, low[:-1]}
    if low.endswith(("ek", "ec", "el")):
        zaklady.add(low[:-2] + low[-1])
    return any(slovnik.ma_prijmeni(z + "ová") for z in zaklady)


def _je_samotne_prijmeni(slovo: str, slovnik: SlovnikJmen) -> bool:
    """Pozná, že jediné zadané slovo je příjmení (Nováková, Tichá, Novotný, Svoboda, Krejčí)."""
    s = slovo.strip()
    if len(s) < 3 or slovnik.ma_krestni(s):
        return False
    return s.lower().endswith(("á", "ý", "ů")) or slovnik.ma_prijmeni(s)


def urci_pohlavi(
    jmeno: str = "",
    prijmeni: str = "",
    *,
    slovnik: SlovnikJmen | None = None,
) -> VysledekPohlavi:
    """Určí pohlaví ('M', 'F', 'nejasne') z křestního jména a/nebo příjmení."""
    _over_text(jmeno, prijmeni)
    sl = slovnik or nacti_slovnik()
    j = (jmeno or "").strip()
    p = (prijmeni or "").strip()
    if len(j) + len(p) > MAX_DELKA:
        return VysledekPohlavi("nejasne", "nevím", _PRILIS_DLOUHE)

    # Když přijde celé jméno v prvním parametru
    if j and not p and (" " in j or "." in j):
        roz = rozloz_tituly(j)
        if len(roz.jmeno_casti) >= 2:
            casti = roz.jmeno_casti
            duvod = _neurcite_poradi(casti, sl)
            if duvod and sl.ma_krestni(casti[-1]) and "," not in "".join(casti) and not _je_vietnamske(casti[0]):
                casti = casti[::-1]  # Nováková Jana: pohlaví je jasné, i když je pořadí obrácené
            elif duvod:
                return VysledekPohlavi("nejasne", "nevím", duvod)
            j, p = casti[0], casti[-1]
        elif len(roz.jmeno_casti) == 1:
            j = roz.jmeno_casti[0]

    # Samotné příjmení zadané jedním slovem (Nováková, Tichá, Novotný) není křestní jméno
    if j and not p and " " not in j and _je_samotne_prijmeni(j, sl):
        j, p = "", j

    vj = _pohlavi_z_krestniho(j, sl) if j else None
    vp = _pohlavi_z_prijmeni(p, sl) if p else None

    # Příjmení na -ová nebo -á/-ý je nejsilnější signál pro disambiguaci obourodných jmen (Nikola Nováková vs Nikola Novák)
    if vp and vp.jistota == "jisté":
        if vj and vj.pohlavi in ("M", "F") and vj.pohlavi != vp.pohlavi:
            # Simona Novotný, Petr Nováková: překlep, nebo nepřechýlené příjmení. Neví se, tak se nehádá.
            if vj.jistota == "jisté":
                return VysledekPohlavi(
                    "nejasne", "nevím",
                    f"příjmení ukazuje na {vp.pohlavi}, ale křestní jméno na {vj.pohlavi}",
                )
            return VysledekPohlavi(
                vp.pohlavi, "odhad",
                f"příjmení ukazuje na {vp.pohlavi}, ale křestní jméno na {vj.pohlavi}",
            )
        return vp

    # Andrea Novák je u nás žena, Andrea Bocelli muž. S cizím příjmením se u takových jmen nehádá.
    if vj and vj.jistota == "jisté" and p and j.lower() in _seznam("jinde_opacne_pohlavi"):
        if not _je_ceske_prijmeni(p, sl):
            return VysledekPohlavi("nejasne", "nevím", f"jméno „{j}“ nosí v jiné zemi opačné pohlaví")
        if vj.pohlavi == "F":  # příjmení nemá ženský tvar, takže zůstává odhad
            return VysledekPohlavi("F", "odhad", f"jméno „{j}“ nosí v jiné zemi opačné pohlaví")

    # Neznámé jméno na -a nebo -e může nosit i muž (Akira, Lance). Bez ženského příjmení se nehádá.
    if vj and vj.pohlavi == "F" and vj.jistota == "odhad" and p and not _muze_byt_zena(p, sl):
        return VysledekPohlavi("nejasne", "nevím", f"jméno „{j}“ není ve slovníku a příjmení „{p}“ na ženu neukazuje")

    if vj and vj.pohlavi in ("M", "F"):
        # Pokud máme jisté křestní jméno (např. Jana Novák -> F, Petr Janů -> M), má přednost před odhadem z nepřechýleného příjmení
        if vj.jistota == "jisté":
            return vj
        if vp and vp.pohlavi == vj.pohlavi:
            return VysledekPohlavi(vj.pohlavi, "odhad", f"shoda křestního jména i příjmení ({vj.pohlavi})")
        return vj

    # Křestní jméno je obourodné (Nikola, Saša, Alex, René, Robin)
    if vj and vj.pohlavi == "nejasne":
        if vp and vp.pohlavi in ("M", "F"):
            # Nepřechýlené příjmení u obourodného jména (např. „Nikola Novák“) je silný signál pro M, ale u cizích příjmení (Nikola Nguyen) zůstává nejasné
            low_p = p.lower()
            if vp.jistota == "jisté":
                return vp
            # Platí jen pro známá obourodná jména. Meryl Novák nebo Олена Novák může být žena, tam se nehádá.
            zname = j.lower() in _seznam("obourodna_jmena") or sl.ma_krestni(j)
            if zname and sl.ma_prijmeni(p) and not low_p.endswith(("ů", "í")):
                return VysledekPohlavi("M", "odhad", f"obourodné jméno „{j}“ s mužským tvarem příjmení „{p}“")
            return VysledekPohlavi("nejasne", "nevím", f"z jména „{j}“ a příjmení „{p}“ nelze určit pohlaví")
        return vj

    if vp:
        return vp
    return VysledekPohlavi("nejasne", "nevím", "chybí jméno i příjmení")


def _sloz_plny_tvar(
    tituly_pred: tuple[str, ...],
    casti: list[str],
    tituly_za: tuple[str, ...],
) -> str:
    jadro = " ".join(c for c in casti if c)
    if tituly_pred:
        jadro = f"{' '.join(tituly_pred)} {jadro}".strip()
    for titul in tituly_za:
        # Jan Novák ml., Ph.D.: před ml., st., jr. a sr. se čárka nepíše
        oddelovac = " " if titul in ("ml.", "st.", "jr.", "sr.") else ", "
        jadro = f"{jadro}{oddelovac}{titul}" if jadro else titul
    return jadro


def _nevim_cele(
    vstup: str, roz: RozlozeneJmeno, pohlavi: str | None, duvod: str, slovnik: SlovnikJmen
) -> VysledekSklonovani:
    """Jméno, u kterého nejde poznat pořadí: vrátí se beze změny a s jistotou nevím."""
    jadro = " ".join(roz.jmeno_casti)
    tvar = _sloz_plny_tvar(roz.tituly_pred, [jadro], roz.tituly_za)
    vp = VysledekPohlavi(pohlavi, "jisté", "") if pohlavi else urci_pohlavi(jadro, slovnik=slovnik)
    return VysledekSklonovani(
        vstup=vstup, tituly_pred=roz.tituly_pred, jmeno=jadro, prijmeni="", tituly_za=roz.tituly_za,
        pohlavi=vp.pohlavi, pohlavi_jistota=vp.jistota,
        pady={i: tvar for i in range(1, 8)}, varianty={i: [tvar] for i in range(1, 8)},
        jmeno_pady=None, prijmeni_pady=None, rodina=None, rodina_varianty=[],
        vzor_jmeno=None, vzor_prijmeni=None, jistota="nevím", duvod_jistoty=duvod,
    )


def sklonuj(
    jmeno: str = "",
    prijmeni: str = "",
    pohlavi: str | None = None,
    *,
    slovnik: SlovnikJmen | None = None,
) -> VysledekSklonovani:
    """Vyskloňuje křestní jméno, příjmení nebo celé jméno (včetně titulů a dvojitých příjmení) do 7 pádů."""
    _over_text(jmeno, prijmeni)
    sl = slovnik or nacti_slovnik()
    vstup_raw = " ".join(x.strip() for x in (jmeno, prijmeni) if x and x.strip())

    if len(vstup_raw) > MAX_DELKA:
        return _nevim_cele(vstup_raw, RozlozeneJmeno((), (vstup_raw,), ()), _normalizuj_pohlavi(pohlavi), _PRILIS_DLOUHE, sl)

    # Rozlož tituly
    tit_pred: list[str] = []
    tit_za: list[str] = []
    j_str = (jmeno or "").strip()
    p_str = (prijmeni or "").strip()

    if j_str and not p_str:
        roz = rozloz_tituly(j_str)
        tit_pred.extend(roz.tituly_pred)
        tit_za.extend(roz.tituly_za)
        if len(roz.jmeno_casti) == 0:
            j_str, p_str = "", ""
        elif len(roz.jmeno_casti) == 1:
            if _je_samotne_prijmeni(roz.jmeno_casti[0], sl):
                j_str, p_str = "", roz.jmeno_casti[0]
            else:
                j_str, p_str = roz.jmeno_casti[0], ""
        else:
            duvod = _neurcite_poradi(roz.jmeno_casti, sl)
            if duvod:
                return _nevim_cele(vstup_raw, roz, _normalizuj_pohlavi(pohlavi), duvod, sl)
            i = _zacatek_prijmeni(roz.jmeno_casti, sl)
            j_str = " ".join(roz.jmeno_casti[:i])
            p_str = " ".join(roz.jmeno_casti[i:])
    else:
        if j_str:
            roz_j = rozloz_tituly(j_str)
            tit_pred.extend(roz_j.tituly_pred)
            tit_za.extend(roz_j.tituly_za)
            j_str = " ".join(roz_j.jmeno_casti)
        if p_str:
            roz_p = rozloz_tituly(p_str)
            tit_pred.extend(roz_p.tituly_pred)
            tit_za.extend(roz_p.tituly_za)
            p_str = " ".join(roz_p.jmeno_casti)

    zadane_pohlavi = _normalizuj_pohlavi(pohlavi)
    if zadane_pohlavi:
        vp = VysledekPohlavi(zadane_pohlavi, "jisté", "pohlaví zadáno volajícím")
    else:
        prvni_jmeno = j_str.split(" ")[0] if j_str else ""
        vp = urci_pohlavi(prvni_jmeno, p_str.split(" ")[-1], slovnik=sl)

    tp = tuple(tit_pred)
    tz = tuple(tit_za)

    if not j_str and not p_str:
        prazdne = {i: "" for i in range(1, 8)}
        return VysledekSklonovani(
            vstup=vstup_raw, tituly_pred=tp, jmeno="", prijmeni="", tituly_za=tz,
            pohlavi="nejasne", pohlavi_jistota="nevím",
            pady=prazdne, varianty={i: [""] for i in range(1, 8)},
            jmeno_pady=None, prijmeni_pady=None,
            rodina=None, rodina_varianty=[],
            vzor_jmeno=None, vzor_prijmeni=None,
            jistota="nevím", duvod_jistoty="nebylo zadáno žádné jméno ani příjmení",
        )

    # Skloňování křestního jména (podporuje i dvě křestní jména oddělená mezerou)
    vj_list: list[VysledekSlova] = []
    if j_str:
        for tok in j_str.split(" "):
            vj_list.append(sklonuj_slovo(tok, vp.pohlavi, "krestni", sl.ma_krestni(tok)))

    vp_res: VysledekSlova | None = None
    if p_str:
        vp_res = _sklonuj_prijmeni(p_str, vp.pohlavi, sl)

    jmeno_pady: dict[int, str] | None = None
    if vj_list:
        jmeno_pady = {i: " ".join(v.pady[i] for v in vj_list) for i in range(1, 8)}

    prijmeni_pady: dict[int, str] | None = vp_res.pady if vp_res else None

    pady: dict[int, str] = {}
    varianty: dict[int, list[str]] = {}
    for i in range(1, 8):
        casti_i: list[str] = []
        if jmeno_pady is not None:
            casti_i.append(jmeno_pady[i])
        if prijmeni_pady is not None:
            casti_i.append(prijmeni_pady[i])
        prim = _sloz_plny_tvar(tp, casti_i, tz)
        pady[i] = prim

        # Sestav varianty (primární + alternativy křestního nebo příjmení)
        var_i = [prim]
        if vj_list and len(vj_list[-1].varianty[i]) > 1:
            j_pref = " ".join(v.pady[i] for v in vj_list[:-1])
            for alt_j in vj_list[-1].varianty[i][1:]:
                j_alt_full = f"{j_pref} {alt_j}".strip()
                c_alt = [j_alt_full] + ([prijmeni_pady[i]] if prijmeni_pady else [])
                tvar = _sloz_plny_tvar(tp, c_alt, tz)
                if tvar not in var_i:
                    var_i.append(tvar)
        if vp_res and len(vp_res.varianty[i]) > 1:
            for alt_p in vp_res.varianty[i][1:]:
                c_alt = ([jmeno_pady[i]] if jmeno_pady else []) + [alt_p]
                tvar = _sloz_plny_tvar(tp, c_alt, tz)
                if tvar not in var_i:
                    var_i.append(tvar)
        varianty[i] = var_i

    # Celková jistota
    jistota = "jisté"
    duvody: list[str] = []
    if vp.pohlavi == "nejasne":
        jistota = "nevím"
        duvody.append(vp.duvod)
    else:
        if vp.jistota != "jisté":
            jistota = _min_jistota(jistota, vp.jistota)
            duvody.append(vp.duvod)
        for v in vj_list:
            jistota = _min_jistota(jistota, v.jistota)
            if v.jistota != "jisté":
                duvody.append(f"jméno: {v.duvod_jistoty}")
        if vp_res:
            jistota = _min_jistota(jistota, vp_res.jistota)
            if vp_res.jistota != "jisté":
                duvody.append(f"příjmení: {vp_res.duvod_jistoty}")

    duvod_text = "; ".join(duvody) if duvody else "všechny části ověřeny s jistotou"

    return VysledekSklonovani(
        vstup=vstup_raw,
        tituly_pred=tp,
        jmeno=j_str,
        prijmeni=p_str,
        tituly_za=tz,
        pohlavi=vp.pohlavi,
        pohlavi_jistota=vp.jistota,
        pady=pady,
        varianty=varianty,
        jmeno_pady=jmeno_pady,
        prijmeni_pady=prijmeni_pady,
        rodina=vp_res.rodina if vp_res else None,
        rodina_varianty=vp_res.rodina_varianty if vp_res else [],
        vzor_jmeno=" + ".join(v.vzor for v in vj_list) if vj_list else None,
        vzor_prijmeni=vp_res.vzor if vp_res else None,
        jistota=jistota,
        duvod_jistoty=duvod_text,
    )


def sklonuj_pad(
    jmeno: str,
    pad: int,
    prijmeni: str = "",
    pohlavi: str | None = None,
    *,
    slovnik: SlovnikJmen | None = None,
) -> str:
    """Vyskloňuje jméno nebo celé jméno přímo do zvoleného pádu (1 až 7)."""
    if isinstance(pad, bool) or not isinstance(pad, int) or pad < 1 or pad > 7:
        raise ValueError(f"Neplatné číslo pádu: {pad!r}. Povoleny jsou hodnoty 1 až 7.")
    return sklonuj(jmeno, prijmeni, pohlavi, slovnik=slovnik).pady[pad]


def osloveni(
    jmeno: str = "",
    prijmeni: str = "",
    pohlavi: str | None = None,
    *,
    styl: str = "tykani",
    pozdrav: str | None = None,
    bezpecna_nahrada: str | None = None,
    min_jistota: str = "odhad",
    slovnik: SlovnikJmen | None = None,
) -> VysledekOsloveni:
    """Vytvoří e-mailové oslovení s bezpečnou náhradou, když jistota nebo pohlaví chybí.

    Podporované styly:
    - ``tykani``: „Ahoj Petře“ (5. pád křestního jména; náhrada „Ahoj“)
    - ``pane_pani``: „pane Nováku“ / „paní Nováková“ (náhrada „Dobrý den“)
    - ``dobry_den``: „Dobrý den, pane Nováku“ / „Dobrý den, paní Nováková“ (náhrada „Dobrý den“)
    - ``formalni``: „Vážený pane Nováku“ / „Vážená paní Nováková“ (náhrada „Dobrý den“)
    - ``formalni_titul``: při přítomném titulu „Vážený pane doktore“ (dle ÚJČ bez příjmení), jinak „Vážený pane Nováku“
    """
    poradi = {"nevím": 0, "odhad": 1, "jisté": 2}
    if min_jistota not in poradi:
        raise ValueError(f"Neznámá jistota: {min_jistota!r}. Použijte 'jisté', 'odhad' nebo 'nevím'.")
    if styl not in ("tykani", "pane_pani", "dobry_den", "formalni", "formalni_titul"):
        raise ValueError(f"Neznámý styl oslovení: {styl!r}.")
    prah = poradi[min_jistota]

    res = sklonuj(jmeno, prijmeni, pohlavi, slovnik=slovnik)

    vychozi_nahrada = {
        "tykani": pozdrav or "Ahoj",
        "pane_pani": "Dobrý den",
        "dobry_den": pozdrav or "Dobrý den",
        "formalni": "Dobrý den",
        "formalni_titul": "Dobrý den",
    }.get(styl, "Dobrý den")
    nahrada = bezpecna_nahrada if bezpecna_nahrada is not None else vychozi_nahrada

    if styl == "tykani":
        if not res.jmeno or res.jmeno_pady is None:
            return VysledekOsloveni(nahrada, True, res.pohlavi, "nevím", styl, "chybí křestní jméno")
        if res.pohlavi == "nejasne":
            return VysledekOsloveni(nahrada, True, res.pohlavi, "nevím", styl, "nejasné pohlaví křestního jména")
        # Pro tykání rozhoduje jistota křestního jména
        sl = slovnik or nacti_slovnik()
        prvni = res.jmeno.split(" ")[0]
        vj = sklonuj_slovo(prvni, res.pohlavi, "krestni", sl.ma_krestni(prvni))
        jistota = _min_jistota(vj.jistota, res.pohlavi_jistota)
        if poradi.get(jistota, 0) < prah:
            return VysledekOsloveni(
                nahrada, True, res.pohlavi, jistota, styl,
                f"jistota křestního jména nebo pohlaví ({jistota}) je pod prahem ({min_jistota})",
            )
        p = pozdrav if pozdrav is not None else "Ahoj"
        text = f"{p} {vj.pady[5]}".strip()
        return VysledekOsloveni(text, False, res.pohlavi, jistota, styl, "5. pád křestního jména")

    # Vykací styly vyžadují známé pohlaví (pane / paní)
    if res.pohlavi not in ("M", "F"):
        return VysledekOsloveni(nahrada, True, res.pohlavi, "nevím", styl, "bez určeného pohlaví nelze zvolit pane/paní")

    # Styl s titulem (dle ÚJČ: nejvyšší titul bez příjmení)
    if styl == "formalni_titul":
        titul_osl = nejvyssi_titul_osloveni(res.tituly_pred, res.tituly_za, res.pohlavi)
        if titul_osl and poradi.get(res.pohlavi_jistota, 0) < prah:
            return VysledekOsloveni(
                nahrada, True, res.pohlavi, res.pohlavi_jistota, styl,
                f"jistota pohlaví ({res.pohlavi_jistota}) je pod prahem ({min_jistota})",
            )
        if titul_osl:
            uvod = "Vážený" if res.pohlavi == "M" else "Vážená"
            p = pozdrav if pozdrav is not None else uvod
            text = f"{p} {titul_osl}".strip()
            return VysledekOsloveni(text, False, res.pohlavi, res.pohlavi_jistota, styl, "oslovení nejvyšším akademickým titulem")

    if not res.prijmeni or res.prijmeni_pady is None:
        return VysledekOsloveni(nahrada, True, res.pohlavi, "nevím", styl, "chybí příjmení pro vykání")

    sl = slovnik or nacti_slovnik()
    vp_slovo = _sklonuj_prijmeni(res.prijmeni, res.pohlavi, sl)
    ef_jistota = _min_jistota(vp_slovo.jistota, res.pohlavi_jistota)
    if poradi.get(ef_jistota, 0) < prah:
        return VysledekOsloveni(
            nahrada, True, res.pohlavi, ef_jistota, styl,
            f"jistota příjmení/pohlaví ({ef_jistota}) je pod prahem ({min_jistota})",
        )

    pane_pani = "pane" if res.pohlavi == "M" else "paní"
    prijmeni_5p = vp_slovo.pady[5]

    if styl == "pane_pani":
        text = f"{pane_pani} {prijmeni_5p}"
    elif styl == "dobry_den":
        p = pozdrav if pozdrav is not None else "Dobrý den"
        text = f"{p}, {pane_pani} {prijmeni_5p}" if p.strip() else f"{pane_pani} {prijmeni_5p}"
    else:  # formalni / formalni_titul bez titulu
        uvod = "Vážený" if res.pohlavi == "M" else "Vážená"
        p = pozdrav if pozdrav is not None else uvod
        text = f"{p} {pane_pani} {prijmeni_5p}"

    return VysledekOsloveni(text, False, res.pohlavi, ef_jistota, styl, "5. pád příjmení")

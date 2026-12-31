"""Pravidla skloňování českých, slovenských a cizích jmen a příjmení (jen stdlib Python)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

_VYJIMKY_PATH = Path(__file__).resolve().parent / "data" / "vyjimky.json"

SAMOHLASKY = set("aáeéěiíoóuúůyýäöüô")
MEKKE_SOUHLASKY = set("žščřcjďťňľćśźńđ")

_LATIN_NAME_RE = re.compile(
    r"^[A-Za-zÁČĎÉĚÍŇÓŘŠŤÚŮÝŽáčďéěíňóřšťúůýžĽĹŔÔÄÖÜäöüľĺŕôßĆŁŃŚŹŻćłńśźżÀÂÆÇÈÊËÎÏÑÒÔŒÙÛÜàâæçèêëîïñòôœùûüĐđ'’\-]+$"
)
_CIZI_ZNAKY_RE = re.compile(r"[wqxyäöüßàâæçèêëîïñòœùû]|ph|th|sh|ck|tz|cz|sz|sch|gh", re.IGNORECASE)
_SLABIKA_RE = re.compile(r"[aáeéěiíoóuúůyýäöü]|[^aáeéěiíoóuúůyýäöü][rl][^aáeéěiíoóuúůyýäöü]")
_NEJMENA_SLOVA = frozenset({
    "admin", "info", "podpora", "support", "noreply", "kontakt", "sales",
    "test", "user", "zakaznik", "klient", "firma", "spolecnost", "s.r.o.",
    "a.s.", "v.o.s.", "k.s.", "z.s.", "spol.", "team", "tym", "redakce",
    "pan", "pán", "paní", "pani", "slečna", "manželé", "rodina", "firma",
    "nezjištěno", "neuvedeno", "neznámý", "neznámá",
    "fakturace", "obchod", "servis", "unknown", "anonym", "null", "none",
})


@dataclass(frozen=True)
class VysledekSlova:
    slovo: str
    pohlavi: str
    typ: str
    pady: dict[int, str]
    varianty: dict[int, list[str]]
    rodina: str | None
    rodina_varianty: list[str]
    vzor: str
    jistota: str  # "jisté" | "odhad" | "nevím"
    duvod_jistoty: str


@lru_cache(maxsize=1)
def nacti_vyjimky() -> dict:
    with _VYJIMKY_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def _zachovej_velikost(vzorovy: str, tvar: str) -> str:
    if not vzorovy or not tvar:
        return tvar
    if vzorovy.isupper() and len(vzorovy) > 1:
        return tvar.upper()
    if vzorovy[0].isupper():
        return tvar[0].upper() + tvar[1:]
    return tvar


def _dedup(items: list[str]) -> list[str]:
    out: list[str] = []
    for x in items:
        if x and x not in out:
            out.append(x)
    return out


def _je_platne_jmeno(slovo: str) -> tuple[bool, str]:
    s = slovo.strip()
    if not s:
        return False, "prázdný vstup"
    if len(s) < 2:
        return False, "příliš krátké jméno nebo iniciála"
    if s.endswith("."):
        return False, "zkratka nebo iniciála"
    if "@" in s or any(ch.isdigit() for ch in s):
        return False, "obsahuje číslice nebo znak e-mailu"
    if s.lower() in _NEJMENA_SLOVA:
        return False, "obecný nebo firemní výraz místo jména"
    if not _LATIN_NAME_RE.match(s):
        return False, "nepodporované znaky nebo nelatinkové písmo"
    # Kontrola, zda slovo obsahuje alespoň jednu samohlásku nebo slabikotvorné r/l
    low = s.lower()
    if not any(ch in SAMOHLASKY or ch in "rl" for ch in low):
        return False, "pravděpodobně zkratka nebo neplatný řetězec"
    return True, ""


def _nevim_vysledek(slovo: str, pohlavi: str, typ: str, duvod: str) -> VysledekSlova:
    pady = {i: slovo for i in range(1, 8)}
    varianty = {i: [slovo] for i in range(1, 8)}
    return VysledekSlova(
        slovo=slovo,
        pohlavi=pohlavi,
        typ=typ,
        pady=pady,
        varianty=varianty,
        rodina=None,
        rodina_varianty=[],
        vzor="neurčeno",
        jistota="nevím",
        duvod_jistoty=duvod,
    )


def _nesklonne_vysledek(
    slovo: str,
    pohlavi: str,
    typ: str,
    vzor: str,
    jistota: str,
    duvod: str,
    rodina: list[str] | None = None,
) -> VysledekSlova:
    pady = {i: slovo for i in range(1, 8)}
    varianty = {i: [slovo] for i in range(1, 8)}
    rod = rodina if rodina is not None else ([slovo] if typ == "prijmeni" else [])
    return VysledekSlova(
        slovo=slovo,
        pohlavi=pohlavi,
        typ=typ,
        pady=pady,
        varianty=varianty,
        rodina=rod[0] if rod else None,
        rodina_varianty=rod,
        vzor=vzor,
        jistota=jistota,
        duvod_jistoty=duvod,
    )


def _rodina_pridavne_mnoz_m(kmen: str) -> str:
    """Utvoří 1. pád mn. č. životného pro přídavná příjmení (Novotný -> Novotní, Kopecký -> Kopečtí)."""
    low = kmen.lower()
    if low.endswith("ck"):
        return kmen[:-2] + "čtí"
    if low.endswith("sk"):
        return kmen[:-2] + "ští"
    if low.endswith("ch"):
        return kmen[:-2] + "ší"
    if low.endswith("k"):
        return kmen[:-1] + "cí"
    if low.endswith("h"):
        return kmen[:-1] + "zí"
    if low.endswith("r"):
        return kmen[:-1] + "ří"
    return kmen + "í"


def _dative_lokal_zena(slovo: str) -> tuple[str, list[str]]:
    """Vrátí 3./6. pád pro ženské jméno končící na krátké -a (vzor žena)."""
    kmen = slovo[:-1]
    low = kmen.lower()
    if low.endswith("ch"):
        t = kmen[:-2] + "še"
        return t, [t]
    if low.endswith("th"):
        t = kmen[:-1] + "ě"  # Martha: Martě
        return t, [t]
    if low.endswith("sh"):
        t = kmen + "e"  # Natasha: Natashe
        return t, [t]
    if low.endswith(("o", "u")):
        t = kmen + "i"  # Moa: Moi
        return t, [t]
    if low.endswith("k"):
        t = kmen[:-1] + "ce"
        return t, [t]
    if low.endswith("g") or low.endswith("h"):
        t = kmen[:-1] + "ze"
        return t, [t]
    if low.endswith("r"):
        t = kmen[:-1] + "ře"
        return t, [t]
    if low.endswith("ň"):
        t1 = kmen[:-1] + "ně"
        t2 = kmen[:-1] + "ni"
        return t1, [t1, t2]
    if low.endswith("ď"):
        t1 = kmen[:-1] + "dě"
        t2 = kmen[:-1] + "di"
        return t1, [t1, t2]
    if low.endswith("ť"):
        t1 = kmen[:-1] + "tě"
        t2 = kmen[:-1] + "ti"
        return t1, [t1, t2]
    if low and low[-1] in set("žščřcj"):
        tvary = [kmen + "e", kmen + "i"]
        if low.endswith("ij"):
            tvary.reverse()  # Natalija: Nataliji
        return tvary[0], tvary
    if low and low[-1] in set("dtnbmfvpw"):
        t = kmen + "ě"
        return t, [t]
    t = kmen + "e"
    return t, [t]


def _vyjimka_vysledek(
    slovo: str, pohlavi: str, typ: str, zaznam: dict
) -> VysledekSlova:
    raw_pady = zaznam["pady"]
    pady = {i: _zachovej_velikost(slovo, raw_pady[i - 1]) for i in range(1, 8)}
    raw_var = zaznam.get("varianty", {})
    varianty: dict[int, list[str]] = {}
    for i in range(1, 8):
        if str(i) in raw_var:
            varianty[i] = _dedup([_zachovej_velikost(slovo, v) for v in raw_var[str(i)]])
        else:
            varianty[i] = [pady[i]]
    # Doplň rodinu pro příjmení
    if typ == "prijmeni":
        raw_rod = zaznam.get("rodina")
        if raw_rod:
            rod_list = [_zachovej_velikost(slovo, r) for r in raw_rod]
        else:
            rod_list = [pady[3]]
    else:
        rod_list = []

    # Pro mužská křestní jména doplň do 3./6. pádu variantu -u/-i pokud dává smysl
    if typ == "krestni" and pohlavi == "M":
        for pad_idx in (3, 6):
            p_val = pady[pad_idx]
            if p_val.endswith("ovi"):
                base = p_val[:-3]
                if base and base[-1].lower() in MEKKE_SOUHLASKY:
                    varianty[pad_idx] = _dedup(varianty[pad_idx] + [base + "i"])
                elif base and base[-1].lower() not in SAMOHLASKY and not slovo.lower().endswith("a"):
                    varianty[pad_idx] = _dedup(varianty[pad_idx] + [base + "u"])

    return VysledekSlova(
        slovo=slovo,
        pohlavi=pohlavi,
        typ=typ,
        pady=pady,
        varianty=varianty,
        rodina=rod_list[0] if rod_list else None,
        rodina_varianty=rod_list,
        vzor=zaznam.get("vzor", "výjimka"),
        jistota=zaznam.get("jistota", "jisté"),
        duvod_jistoty=zaznam.get("duvod", "ověřeno v tabulce výjimek"),
    )


def _sklonuj_jedno_slovo_zenske(
    slovo: str, typ: str, vyjimky: dict, v_slovniku: bool
) -> VysledekSlova:
    low = slovo.lower()

    # 1. Výjimky v externí tabulce
    for klic, zaznam in vyjimky["tvarove_vyjimky_f"].items():
        if klic.lower() == low:
            return _vyjimka_vysledek(slovo, "F", typ, zaznam)

    # 2. Příjmení zakončená na -ů (Janů, Pavlů, Petrů) -> nesklonné
    if low.endswith("ů"):
        return _nesklonne_vysledek(
            slovo, "F", typ, "nesklonné (-ů)", "jisté", "české příjmení na -ů je nesklonné", [slovo]
        )

    # 3. Příjmení na -ová (Nováková, Svobodová...) -> přídavné jméno tvrdé, 100% jisté
    if typ == "prijmeni" and low.endswith("ová") and len(slovo) >= 5:
        kmen = slovo[:-1]  # Novákov
        pady = {
            1: slovo,
            2: kmen + "é",
            3: kmen + "é",
            4: kmen + "ou",
            5: slovo,
            6: kmen + "é",
            7: kmen + "ou",
        }
        rodina = slovo[:-3] + "ovi"
        return VysledekSlova(
            slovo=slovo,
            pohlavi="F",
            typ=typ,
            pady=pady,
            varianty={i: [pady[i]] for i in range(1, 8)},
            rodina=rodina,
            rodina_varianty=[rodina],
            vzor="mladá (-ová)",
            jistota="jisté",
            duvod_jistoty="pravidelné přechýlené příjmení na -ová",
        )

    # 4. Přídavná ženská příjmení zakončená na dlouhé -á (Novotná, Krátká, Černá, Kopecká)
    if low.endswith("á") and len(slovo) >= 3:
        kmen = slovo[:-1]
        pady = {
            1: slovo,
            2: kmen + "é",
            3: kmen + "é",
            4: kmen + "ou",
            5: slovo,
            6: kmen + "é",
            7: kmen + "ou",
        }
        rod = [_rodina_pridavne_mnoz_m(kmen)] if typ == "prijmeni" else []
        jist = "jisté" if (typ == "prijmeni" or v_slovniku) else "odhad"
        return VysledekSlova(
            slovo=slovo,
            pohlavi="F",
            typ=typ,
            pady=pady,
            varianty={i: [pady[i]] for i in range(1, 8)},
            rodina=rod[0] if rod else None,
            rodina_varianty=rod,
            vzor="mladá (přídavné -á)",
            jistota=jist,
            duvod_jistoty="přídavné příjmení na -á" if typ == "prijmeni" else "tvar na -á",
        )

    # 5. Ženská příjmení na -í (Krejčí, Kočí, Jarní) -> nesklonné jarní
    if low.endswith("í"):
        rod = [slovo, slovo[:-1] + "ovi"] if typ == "prijmeni" else []
        jist = "jisté" if (typ == "prijmeni" or v_slovniku) else "odhad"
        return _nesklonne_vysledek(
            slovo, "F", typ, "jarní ž. (-í)", jist, "ženský tvar na -í se nemění", rod
        )

    # 6. Nepřechýlená ženská příjmení (např. Jana Novák, Anna Petrosjan, Linh Nguyen)
    if typ == "prijmeni" and not low.endswith(("a", "e", "ě")):
        # Zkusíme určit rodinu od mužského tvaru, pokud je to konsonantní příjmení
        rod = [sklonuj_slovo(slovo, "M", "prijmeni", v_slovniku).rodina or slovo]
        jist = "jisté" if not low.endswith(("u", "ú")) else "odhad"
        return _nesklonne_vysledek(
            slovo,
            "F",
            typ,
            "nesklonné (nepřechýlené ž. příjmení)",
            jist,
            "nepřechýlená ženská příjmení se v češtině neskloňují",
            rod,
        )

    # 6b. Slovanská příjmení psaná bez dlouhého á (Ivanova, Zelenska, Dvorakova): přídavné skloňování
    if typ == "prijmeni" and len(slovo) >= 5 and low.endswith(("ova", "eva", "ska", "cka")):
        kmen = slovo[:-1]
        pady = {1: slovo, 2: kmen + "é", 3: kmen + "é", 4: kmen + "ou", 5: slovo, 6: kmen + "é", 7: kmen + "ou"}
        return VysledekSlova(
            slovo=slovo, pohlavi="F", typ=typ, pady=pady,
            varianty={i: _dedup([pady[i], slovo]) for i in range(1, 8)},
            rodina=None, rodina_varianty=[], vzor="mladá (-ova/-ska bez čárky)", jistota="odhad",
            duvod_jistoty="příjmení bez dlouhého á: přídavné skloňování, může zůstat i nesklonné",
        )
    if typ == "prijmeni" and low.endswith("aja"):
        return _nevim_vysledek(slovo, "F", typ, "ruské příjmení na -aja nemá v češtině ustálené skloňování")

    # 7. Nesklonná ženská křestní jména ze seznamu výjimek
    neskl_cons = {x.lower() for x in vyjimky["zeny_na_souhlasku_nesklonne"]}
    neskl_vow = {x.lower() for x in vyjimky["zeny_na_samohlasku_nesklonne"]}
    if low in neskl_cons or low in neskl_vow:
        return _nesklonne_vysledek(
            slovo, "F", typ, "nesklonné (ž. jméno)", "jisté", "ověřeno jako nesklonné ženské jméno"
        )

    # 8. Ženská jména zakončená na krátké -a (žena / idea / -ia / -ea)
    if low.endswith("a") and len(slovo) >= 3:
        kmen = slovo[:-1]
        # Podtyp -ea (Andrea, Lea, Thea, Bea, Rea)
        if low.endswith("ea"):
            pady = {
                1: slovo,
                2: kmen + "y",
                3: kmen + "e",
                4: kmen + "u",
                5: kmen + "o",
                6: kmen + "e",
                7: kmen + "ou",
            }
            varianty = {
                1: [slovo],
                2: [kmen + "y", kmen + "i"],
                3: [kmen + "e", kmen + "i"],
                4: [kmen + "u"],
                5: [kmen + "o"],
                6: [kmen + "e", kmen + "i"],
                7: [kmen + "ou"],
            }
            return VysledekSlova(
                slovo=slovo,
                pohlavi="F",
                typ=typ,
                pady=pady,
                varianty=varianty,
                rodina=None,
                rodina_varianty=[],
                vzor="žena/idea (-ea)",
                jistota="jisté" if v_slovniku else "odhad",
                duvod_jistoty="pravidlo pro ženská jména na -ea",
            )
        # Podtyp -ia (Mia, Pia, Julia, Maria, Lucia, Sofia, Klara)
        if low.endswith("ia"):
            p2_var = [kmen + "e", kmen + "i"] if len(slovo) > 3 else [kmen + "i"]
            pady = {
                1: slovo,
                2: p2_var[0],
                3: kmen + "i",
                4: kmen + "u",
                5: kmen + "o",
                6: kmen + "i",
                7: kmen + "ou",
            }
            varianty = {
                1: [slovo],
                2: p2_var,
                3: [kmen + "i"],
                4: [kmen + "u", kmen + "i"],
                5: [kmen + "o", kmen + "e", slovo],
                6: [kmen + "i"],
                7: [kmen + "ou", kmen + "í"],
            }
            return VysledekSlova(
                slovo=slovo,
                pohlavi="F",
                typ=typ,
                pady=pady,
                varianty=varianty,
                rodina=None,
                rodina_varianty=[],
                vzor="žena/růže (-ia)",
                jistota="jisté" if v_slovniku else "odhad",
                duvod_jistoty="pravidlo pro ženská jména na -ia",
            )

        # Standardní vzor žena (včetně palatalizace v 3./6. pádě)
        nejiste_a = ""
        if low.endswith("ca") and low not in {x.lower() for x in vyjimky["zeny_na_ca_mekke"]}:
            # Jessica, Bianca, Monica: v písmu c, ve výslovnosti k
            p2 = kmen + "y"
            p2_var = [p2]
            nejiste_a = "cizí jméno na -ca, tvar záleží na výslovnosti"
        elif kmen[-1].lower() in "yí":
            p2 = kmen + "i"
            p2_var = [p2]
            nejiste_a = "cizí jméno na -ya nebo -ía, tvar záleží na výslovnosti"
        elif kmen[-1].lower() in MEKKE_SOUHLASKY:
            if kmen[-1].lower() == "ň":
                p2 = kmen[:-1] + "ni"
            elif kmen[-1].lower() == "ď":
                p2 = kmen[:-1] + "di"
            elif kmen[-1].lower() == "ť":
                p2 = kmen[:-1] + "ti"
            else:
                p2 = kmen + "i"
            p2_var = [p2]
        else:
            p2 = kmen + "y"
            p2_var = [p2]

        p36, p36_var = _dative_lokal_zena(slovo)
        pady = {
            1: slovo,
            2: p2,
            3: p36,
            4: kmen + "u",
            5: kmen + "o",
            6: p36,
            7: kmen + "ou",
        }
        varianty = {
            1: [slovo],
            2: p2_var,
            3: p36_var,
            4: [kmen + "u"],
            5: [kmen + "o"],
            6: p36_var,
            7: [kmen + "ou"],
        }
        # Nepřechýlená ženská příjmení na -a (např. Jana Svoboda / cizí) bývají nesklonná nebo vzor žena
        if typ == "prijmeni":
            # U ženského příjmení na krátké -a (např. Svoboda u ženy bez -ová) jde o okrajový případ
            jist = "odhad"
            duvod = "ženské příjmení na krátké -a (vzor žena, může zůstat i nesklonné)"
            rod = [kmen + "ovi"]
            varianty = {i: _dedup([*varianty[i], slovo]) for i in range(1, 8)}
        else:
            cizi = bool(_CIZI_ZNAKY_RE.search(slovo))
            jist = "jisté" if (v_slovniku or not cizi) else "odhad"
            if nejiste_a or kmen[-1].lower() in SAMOHLASKY:
                jist = "odhad"
            duvod = "pravidelný vzor žena" if jist == "jisté" else (nejiste_a or "odhad podle vzoru žena (cizí jméno)")
            rod = []
        return VysledekSlova(
            slovo=slovo,
            pohlavi="F",
            typ=typ,
            pady=pady,
            varianty=varianty,
            rodina=rod[0] if rod else None,
            rodina_varianty=rod,
            vzor="žena",
            jistota=jist,
            duvod_jistoty=duvod,
        )

    # 9. Ženská jména na -e / -ě (Marie, Lucie, Alice, Beatrice, Libuše -> vzor růže)
    if low.endswith(("e", "ě")) and len(slovo) >= 3:
        if typ == "prijmeni":
            return _nesklonne_vysledek(
                slovo, "F", typ, "nesklonné (nepřechýlené ž. příjmení na -e)", "odhad",
                "nepřechýlené ženské příjmení na -e", [slovo]
            )
        if low.endswith(("ssie", "bbie", "nnie", "ggie", "ddie", "llie", "ttie", "ckie", "xie", "rlie", "katie")):
            return _nesklonne_vysledek(
                slovo, "F", typ, "nesklonné (anglické -ie)", "odhad", "anglické jméno na -ie vyslovované na -i se neskloňuje"
            )
        kmen = slovo[:-1]
        # Typ -ie (Marie, Lucie, Sofie, Natálie, Viktorie, Amálie, Julie, Valerie)
        # a české/latinské -ce, -še, -že, -če, -ře (Alice, Beatrice, Libuše, Miluše, Danuše)
        if low.endswith(("ie", "ce", "še", "že", "če", "ře", "je")):
            pady = {
                1: slovo,
                2: slovo,
                3: kmen + "i",
                4: kmen + "i",
                5: slovo,
                6: kmen + "i",
                7: kmen + "í",
            }
            jist = "jisté" if v_slovniku or low.endswith(("ie", "še")) else "odhad"
            return VysledekSlova(
                slovo=slovo,
                pohlavi="F",
                typ=typ,
                pady=pady,
                varianty={i: [pady[i]] for i in range(1, 8)},
                rodina=None,
                rodina_varianty=[],
                vzor="růže",
                jistota=jist,
                duvod_jistoty="pravidelný vzor růže" if jist == "jisté" else "odhad podle vzoru růže",
            )
        # Ostatní cizí ženská jména na -e (Claire, Kate, Michelle, Simone, Denise...) jsou v češtině převážně nesklonná
        return _nesklonne_vysledek(
            slovo, "F", typ, "nesklonné (cizí ž. jméno na -e)", "odhad",
            "cizí ženské jméno na -e (často s němým -e) ponecháno nesklonné"
        )

    # 10. Ženská křestní jména na souhlásku, -y, -i, -o, -é -> nesklonná
    if low[-1] not in ("u", "ú"):
        jist = "jisté" if v_slovniku else "odhad"
        return _nesklonne_vysledek(
            slovo, "F", typ, "nesklonné (ž. jméno)", jist,
            "ženská jména zakončená na souhlásku nebo -i/-y/-o se v češtině zpravidla neskloňují"
        )

    return _nevim_vysledek(slovo, "F", typ, "neobvyklé zakončení ženského jména")


def _vypust_vkladne_e_ek(slovo: str) -> str:
    """Vypustí pohyblivé e/ě před koncovým -k (Zdeněk -> Zdeňk, Vaněk -> Vaňk, Marek -> Mark)."""
    low = slovo.lower()
    if low.endswith("něk"):
        return slovo[:-3] + "ňk"
    if low.endswith("děk"):
        return slovo[:-3] + "ďk"
    if low.endswith("těk"):
        return slovo[:-3] + "ťk"
    if low.endswith(("ěk", "ek")):
        return slovo[:-2] + "k"
    return slovo


def _vypust_vkladne_e_ec(slovo: str) -> str:
    """Vypustí pohyblivé e/ě před koncovým -c (Němec -> Němc, Adamec -> Adamc)."""
    low = slovo.lower()
    if low.endswith("něc"):
        return slovo[:-3] + "ňc"
    if low.endswith("děc"):
        return slovo[:-3] + "ďc"
    if low.endswith("těc"):
        return slovo[:-3] + "ťc"
    if low.endswith(("ěc", "ec")):
        return slovo[:-2] + "c"
    return slovo


def _sklonuj_jedno_slovo_muzske(
    slovo: str, typ: str, vyjimky: dict, v_slovniku: bool
) -> VysledekSlova:
    low = slovo.lower()
    je_krestni = typ == "krestni"

    # 1. Výjimky v externí tabulce
    for klic, zaznam in vyjimky["tvarove_vyjimky_m"].items():
        if klic.lower() == low:
            return _vyjimka_vysledek(slovo, "M", typ, zaznam)

    # 2. Příjmení na -ů (Janů, Pavlů, Petrů, Janků, Karásků) -> nesklonné
    if low.endswith("ů"):
        return _nesklonne_vysledek(
            slovo, "M", typ, "nesklonné (-ů)", "jisté", "české příjmení na -ů je nesklonné", [slovo]
        )

    # 2b. Příjmení ve formě přídavného jména na -ých, -ův, -ůj (Šerých, Jakubův, Petrůj)
    if typ == "prijmeni" and low.endswith(("ých", "ův", "ůj")) and len(slovo) >= 5:
        return _nesklonne_vysledek(
            slovo, "M", typ, "nesklonné (-ých/-ův/-ůj)", "odhad",
            "příjmení na -ých, -ův a -ůj zůstávají většinou nesklonná, rozhoduje zvyk v rodině", [slovo],
        )

    # 2c. Ruská a ukrajinská příjmení na -skyj, -ckij, -nyj, -skoj (Zelenskyj, Dostojevskij, Trubeckoj)
    if typ == "prijmeni" and len(slovo) >= 5 and low.endswith(("yj", "kij", "skoj", "ckoj")):
        kmen = slovo[:-2]
        pady = {
            1: slovo, 2: kmen + "ého", 3: kmen + "ému", 4: kmen + "ého",
            5: slovo, 6: kmen + "ém", 7: kmen + "ým",
        }
        varianty = {i: [pady[i]] for i in range(1, 8)}
        varianty[5] = [slovo, kmen + "ý"]
        rod = [_rodina_pridavne_mnoz_m(kmen)]
        jist = "jisté" if low.endswith(("skyj", "ckyj", "skij", "ckij")) else "odhad"
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
            rodina=rod[0], rodina_varianty=rod, vzor="mladý (-yj/-ij)", jistota=jist,
            duvod_jistoty="slovanské příjmení ve formě přídavného jména",
        )

    # 2d. Slovanská příjmení ve formě přídavného jména na -ski, -cki, -sky, -cky, -ny, -ly bez čárky
    # (Lewandowski, Vranitzky, Duchovny, Čierny): Lewandowského, 5. pád beze změny (ÚJČ, id=323)
    if typ == "prijmeni" and len(slovo) >= 4 and (
        low.endswith(("ski", "cki", "sky", "cky", "tzky"))
        or (
            low.endswith(("ny", "ly")) and not low.endswith(("nny", "lly", "tony"))
            # Slovenské Čierny, Krásny a Biely; maďarské Kodály a Batthyány sem nepatří
            and (slovo.isascii() or low[-3] not in SAMOHLASKY or low.endswith("iely"))
        )
    ):
        kmen = slovo[:-1]
        pridavne = [kmen + k for k in ("ého", "ému", "ého", "ý", "ém", "ým")]
        zajmenne = [slovo + k for k in ("ho", "mu", "ho", "", "m", "m")]
        varianty = {1: [slovo], **{i: _dedup([a, b]) for i, a, b in zip(range(2, 8), pridavne, zajmenne)}}
        varianty[5] = [slovo, kmen + "ý"]
        rod = _dedup([_rodina_pridavne_mnoz_m(kmen), slovo + "ovi"])
        jist = "jisté" if low.endswith(("ski", "cki")) else "odhad"
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady={i: varianty[i][0] for i in range(1, 8)}, varianty=varianty,
            rodina=rod[0], rodina_varianty=rod, vzor="mladý (-ski/-sky)", jistota=jist,
            duvod_jistoty="slovanské příjmení ve formě přídavného jména",
        )

    # 3. Přídavná mužská příjmení tvrdá na -ý (Novotný, Černý, Kopecký, Malý...)
    if low.endswith("ý") and len(slovo) >= 3:
        kmen = slovo[:-1]
        pady = {
            1: slovo,
            2: kmen + "ého",
            3: kmen + "ému",
            4: kmen + "ého",
            5: slovo,
            6: kmen + "ém",
            7: kmen + "ým",
        }
        rod = [_rodina_pridavne_mnoz_m(kmen)] if typ == "prijmeni" else []
        return VysledekSlova(
            slovo=slovo,
            pohlavi="M",
            typ=typ,
            pady=pady,
            varianty={i: [pady[i]] for i in range(1, 8)},
            rodina=rod[0] if rod else None,
            rodina_varianty=rod,
            vzor="mladý (přídavné -ý)",
            jistota="jisté",
            duvod_jistoty="pravidelné přídavné jméno na -ý",
        )

    # 4. Přídavná/měkká na -í, -é, -i (Jiří, René, Pellegrini, Kowalski, Verdi)
    if low.endswith(("í", "é", "i")) and len(slovo) >= 3:
        # Vyčlenit cizí dvojhlásky (-ai, -ei, -oi, -ui -> nejisté / nevím)
        if len(low) >= 3 and low[-1] == "i" and low[-2] in SAMOHLASKY:
            return _nevim_vysledek(slovo, "M", typ, "cizí zakončení na samohlásku + i vyžaduje znalost výslovnosti")
        pady = {
            1: slovo,
            2: slovo + "ho",
            3: slovo + "mu",
            4: slovo + "ho",
            5: slovo,
            6: slovo + "m",
            7: slovo + "m",
        }
        if typ == "prijmeni":
            rod = [slovo + "ovi"] if low.endswith("i") else [slovo, slovo[:-1] + "ovi"]
        else:
            rod = []
        jist = "jisté" if (v_slovniku or low.endswith(("í", "é")) or low.endswith(("ni", "ti", "di", "li"))) else "odhad"
        return VysledekSlova(
            slovo=slovo,
            pohlavi="M",
            typ=typ,
            pady=pady,
            varianty={i: [pady[i]] for i in range(1, 8)},
            rodina=rod[0] if rod else None,
            rodina_varianty=rod,
            vzor="jarní (-í/-é/-i)",
            jistota=jist,
            duvod_jistoty="pravidelný vzor jarní" if jist == "jisté" else "odhad vzoru jarní pro zakončení na -i",
        )

    # 5. Mužská jména a příjmení na -y (Henry, Tony, Kennedy, Murphy; maďarské -gy/-ny/-ly)
    if low.endswith("y") and len(slovo) >= 3:
        if low.endswith(("gy", "ny", "ly")) and not low.endswith(("tony", "danny", "benny", "lenny", "kenny", "sonny", "vinny", "manny", "johnny", "anthony", "billy", "willy", "kelly", "holly", "sully")):
            # Maďarské měkké souhlásky (Nagy, Kodály, Károly) -> vzor muž
            pady = {
                1: slovo, 2: slovo + "e", 3: slovo + "ovi", 4: slovo + "e",
                5: slovo + "i", 6: slovo + "ovi", 7: slovo + "em",
            }
            rod = [slovo + "ovi"] if typ == "prijmeni" else []
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady,
                varianty={i: [pady[i]] for i in range(1, 8)},
                rodina=rod[0] if rod else None, rodina_varianty=rod,
                vzor="muž (cizí -gy/-ny/-ly)", jistota="odhad",
                duvod_jistoty="odhad podle výslovnosti maďarských jmen na -gy/-ny/-ly",
            )
        if low[-2] in set("aou"):
            # Zakončení vyslovované na j (May, Hemingway, Roy) -> vzor muž
            pady = {
                1: slovo, 2: slovo + "e", 3: slovo + "ovi", 4: slovo + "e",
                5: slovo + "i", 6: slovo + "ovi", 7: slovo + "em",
            }
            rod = [slovo + "ovi"] if typ == "prijmeni" else []
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady,
                varianty={i: [pady[i]] for i in range(1, 8)},
                rodina=rod[0] if rod else None, rodina_varianty=rod,
                vzor="muž (cizí -ay/-oy)", jistota="odhad",
                duvod_jistoty="cizí jméno na -ay/-oy podle výslovnosti na j",
            )
        if low[-2] == "e":
            # Anglické -ey (Stanley, Harvey, Disney) -> muž/jarní
            pady = {
                1: slovo, 2: slovo + "ho", 3: slovo + "mu", 4: slovo + "ho",
                5: slovo, 6: slovo + "m", 7: slovo + "m",
            }
            varianty = {
                1: [slovo], 2: [slovo + "ho", slovo + "e"], 3: [slovo + "mu", slovo + "ovi"],
                4: [slovo + "ho", slovo + "e"], 5: [slovo, slovo + "i"],
                6: [slovo + "m", slovo + "ovi"], 7: [slovo + "m", slovo + "em"],
            }
            rod = [slovo + "ovi"] if typ == "prijmeni" else []
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
                rodina=rod[0] if rod else None, rodina_varianty=rod,
                vzor="jarní/muž (cizí -ey)", jistota="odhad",
                duvod_jistoty="cizí jméno na -ey (dubleta jarní/muž)",
            )
        # Standardní cizí -y (Henry, Tony, Kennedy, Murphy) -> jarní (-ho/-mu/-m)
        pady = {
            1: slovo, 2: slovo + "ho", 3: slovo + "mu", 4: slovo + "ho",
            5: slovo, 6: slovo + "m", 7: slovo + "m",
        }
        rod = [slovo + "ovi"] if typ == "prijmeni" else []
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady,
            varianty={i: [pady[i]] for i in range(1, 8)},
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="jarní (cizí -y)", jistota="odhad",
            duvod_jistoty="cizí mužské jméno zakončené na -y",
        )

    # 6. Mužská jména a příjmení na -a (vzor předseda: Svoboda, Procházka, Kučera, Honza, Nikola, Varga)
    if low.endswith("a") and len(slovo) >= 3:
        kmen = slovo[:-1]
        if kmen[-1].lower() in MEKKE_SOUHLASKY:
            tvrda = {"ň": "n", "ď": "d", "ť": "t"}.get(kmen[-1].lower())
            p2 = (kmen[:-1] + tvrda if tvrda else kmen) + "i"
            p2_var = [p2] if tvrda else [p2, kmen + "y"]
        elif low.endswith(("ia", "ya")):
            p2 = kmen + "i"
            p2_var = [p2]
        else:
            p2 = kmen + "y"
            p2_var = [p2]
        pady = {
            1: slovo,
            2: p2,
            3: kmen + "ovi",
            4: kmen + "u",
            5: kmen + "o",
            6: kmen + "ovi",
            7: kmen + "ou",
        }
        varianty = {
            1: [slovo], 2: p2_var, 3: [kmen + "ovi"], 4: [kmen + "u"],
            5: [kmen + "o"], 6: [kmen + "ovi"], 7: [kmen + "ou"],
        }
        rod = [kmen + "ovi"] if typ == "prijmeni" else []
        cizi = bool(_CIZI_ZNAKY_RE.search(slovo))
        jist = "jisté" if (v_slovniku or not cizi) else "odhad"
        if low.endswith(("ca", "ya")) or low[-2] in SAMOHLASKY:
            jist = "odhad"
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="předseda",
            jistota=jist,
            duvod_jistoty="pravidelný vzor předseda" if jist == "jisté" else "odhad podle vzoru předseda",
        )

    # 7. Mužská jména a příjmení na -ó (Szabó, László)
    if low.endswith("ó") and len(slovo) >= 3:
        pady = {
            1: slovo, 2: slovo + "a", 3: slovo + "ovi", 4: slovo + "a",
            5: slovo, 6: slovo + "ovi", 7: slovo + "em",
        }
        rod = [slovo + "ovi"] if typ == "prijmeni" else []
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady,
            varianty={i: [pady[i]] for i in range(1, 8)},
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="pán (cizí -ó)", jistota="jisté" if v_slovniku else "odhad",
            duvod_jistoty="pravidlo ÚJČ pro cizí jména na dlouhé -ó",
        )

    # 7b. Vietnamská a čínská příjmení na -o (Dao, Ngo): koncovky se přidávají za celé jméno (ÚJČ, id=324)
    if typ == "prijmeni" and low.endswith("o") and len(slovo) >= 3 and low in {x.lower() for x in vyjimky["vietnamska_prijmeni"]}:
        pady = {
            1: slovo, 2: slovo + "a", 3: slovo + "ovi", 4: slovo + "a",
            5: slovo, 6: slovo + "ovi", 7: slovo + "em",
        }
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty={i: _dedup([pady[i], slovo]) for i in range(1, 8)},
            rodina=slovo + "ovi", rodina_varianty=[slovo + "ovi"], vzor="pán (asijské -o)", jistota="odhad",
            duvod_jistoty="asijské příjmení na -o, může zůstat i nesklonné",
        )

    # 8. Mužská jména a příjmení na krátké -o (Ivo, Bruno, Hugo, Leo, Mario, Marco, Mateo, Palko, Fico, Baško, Šimko)
    if low.endswith("o") and len(slovo) >= 3:
        kmen = slovo[:-1]
        p36 = kmen + "ovi"
        p36_var = [p36]
        if je_krestni and kmen[-1].lower() not in SAMOHLASKY and kmen[-1].lower() not in set("c"):
            p36_var.append(kmen + "u")
        pady = {
            1: slovo,
            2: kmen + "a",
            3: p36,
            4: kmen + "a",
            5: slovo,
            6: p36,
            7: kmen + "em",
        }
        varianty = {
            1: [slovo], 2: [kmen + "a"], 3: p36_var, 4: [kmen + "a"],
            5: [slovo], 6: p36_var, 7: [kmen + "em"],
        }
        rod = [kmen + "ovi"] if typ == "prijmeni" else []
        jist = "jisté" if (v_slovniku or low.endswith(("ko", "lo", "no", "ro", "to", "do", "vo", "go", "co", "io", "eo"))) else "odhad"
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="pán (-o)",
            jistota=jist,
            duvod_jistoty="pravidlo pro mužská jména na -o" if jist == "jisté" else "odhad pro zakončení na -o",
        )

    # 9. Mužská jména na -e / -ě (cizí -ie, české -ce, cizí -e: Goethe, Dante, Heine, Rilke)
    if low.endswith(("e", "ě")) and len(slovo) >= 3:
        if low in {x.lower() for x in vyjimky["muzi_vzor_kure"]}:
            kmen = slovo + "t"
            pady = {
                1: slovo, 2: kmen + "e", 3: kmen + "ovi", 4: kmen + "e",
                5: slovo, 6: kmen + "ovi", 7: kmen + "em",
            }
            varianty = {i: [pady[i]] for i in range(1, 8)}
            varianty[2] = varianty[4] = [kmen + "e", slovo]
            varianty[3] = varianty[6] = [kmen + "ovi", kmen + "i"]
            rod = [kmen + "ovi"] if typ == "prijmeni" else []
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
                rodina=rod[0] if rod else None, rodina_varianty=rod,
                vzor="kuře (Hrabě)", jistota="odhad",
                duvod_jistoty="příjmení typu Hrabě má dvojí skloňování (Hrabě i Hraběte), rozhoduje zvyk v rodině",
            )
        # Domácí -ě a -e po měkké souhlásce (Purkyně, Osolsobě, Kaše): vzor soudce, dnes i Purkyněho (ÚJČ, id=322)
        if low.endswith(("ě", "še", "že", "če", "ře", "je")):
            kmen = slovo[:-2] + "ň" if low.endswith("ně") else slovo[:-1]
            p36 = kmen + "ovi"
            pady = {1: slovo, 2: slovo, 3: p36, 4: slovo, 5: slovo, 6: p36, 7: slovo + "m"}
            varianty = {
                1: [slovo], 2: [slovo, slovo + "ho"], 3: [p36, slovo + "mu"], 4: [slovo, slovo + "ho"],
                5: [slovo], 6: [p36, slovo + "m"], 7: [slovo + "m"],
            }
            rod = [p36] if typ == "prijmeni" else []
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
                rodina=rod[0] if rod else None, rodina_varianty=rod,
                vzor="soudce (Purkyně)", jistota="odhad",
                duvod_jistoty="příjmení na -e/-ě podle vzoru soudce, stejně správně je i Purkyněho",
            )
        # Anglická/cizí mužská jména na -ie (Charlie, Eddie, Willie, Jamie, Robbie) -> jarní
        if low.endswith("ie") and len(slovo) >= 4:
            pady = {
                1: slovo, 2: slovo + "ho", 3: slovo + "mu", 4: slovo + "ho",
                5: slovo, 6: slovo + "m", 7: slovo + "m",
            }
            rod = [slovo + "ovi"] if typ == "prijmeni" else []
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady,
                varianty={i: [pady[i]] for i in range(1, 8)},
                rodina=rod[0] if rod else None, rodina_varianty=rod,
                vzor="jarní (cizí -ie)", jistota="odhad",
                duvod_jistoty="cizí mužské jméno na -ie (vzor jarní)",
            )
        # Vzor soudce (-ce, např. Kytlice, Průvodce)
        if low.endswith("ce") and len(slovo) >= 5:
            kmen = slovo[:-1]
            pady = {
                1: slovo, 2: slovo, 3: kmen + "ovi", 4: slovo,
                5: slovo, 6: kmen + "ovi", 7: kmen + "em",
            }
            varianty = {
                1: [slovo], 2: [slovo], 3: [kmen + "ovi", kmen + "i"], 4: [slovo],
                5: [slovo, kmen + "i"], 6: [kmen + "ovi", kmen + "i"], 7: [kmen + "em"],
            }
            rod = [kmen + "ovi"] if typ == "prijmeni" else []
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
                rodina=rod[0] if rod else None, rodina_varianty=rod,
                vzor="soudce (-ce)", jistota="odhad",
                duvod_jistoty="mužské příjmení na -ce podle vzoru soudce",
            )
        if low[-2] in SAMOHLASKY:
            return _nevim_vysledek(slovo, "M", typ, "zakončení na dvě samohlásky končící -e vyžaduje znalost výslovnosti")
        if typ == "prijmeni" and (low.endswith(("che", "se", "ze")) or not _CIZI_ZNAKY_RE.search(slovo)):
            # Nietzsche, Veronese, Nevole: zájmenné koncovky jsou správně u domácích i cizích jmen
            pady = {
                1: slovo, 2: slovo + "ho", 3: slovo + "mu", 4: slovo + "ho",
                5: slovo, 6: slovo + "m", 7: slovo + "m",
            }
            varianty = {i: [pady[i]] for i in range(1, 8)}
            if low.endswith(("che", "se", "ze")):
                varianty[2] = varianty[4] = [slovo + "ho", slovo]
            else:
                kmen = slovo[:-1]
                varianty[2] = varianty[4] = [slovo + "ho", slovo, kmen + "a"]
                varianty[3] = [slovo + "mu", kmen + "ovi"]
                varianty[6] = [slovo + "m", kmen + "ovi"]
            rod = [slovo[:-1] + "ovi", slovo + "ovi"]
            return VysledekSlova(
                slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
                rodina=rod[0], rodina_varianty=rod, vzor="jarní (-e)", jistota="odhad",
                duvod_jistoty="příjmení na -e se zájmennými koncovkami, v rodině se může říkat jinak",
            )
        kmen = slovo[:-1]
        pady = {
            1: slovo,
            2: kmen + "a",
            3: kmen + "ovi",
            4: kmen + "a",
            5: slovo,
            6: kmen + "ovi",
            7: kmen + "em",
        }
        varianty = {
            1: [slovo],
            2: [kmen + "a", slovo + "ho"],
            3: [kmen + "ovi", slovo + "mu"],
            4: [kmen + "a", slovo + "ho"],
            5: [slovo],
            6: [kmen + "ovi", slovo + "m"],
            7: [kmen + "em", slovo + "m"],
        }
        rod = [kmen + "ovi", slovo + "ovi"] if typ == "prijmeni" else []
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="pán/jarní (cizí -e)", jistota="odhad",
            duvod_jistoty="mužské jméno na -e může mít němé či vyslovované -e",
        )

    # 10. Zakončení na -u / -ú / -á / -ä / -ö / -ü -> nejisté / nevím
    if typ == "prijmeni" and low.endswith("ac"):
        return _nevim_vysledek(slovo, "M", typ, "příjmení na -ac se podle výslovnosti skloňuje různě (Chirac, Kovac)")
    if low[-1] in SAMOHLASKY:
        return _nevim_vysledek(slovo, "M", typ, f"neobvyklé samohláskové zakončení -{low[-1]} u mužského jména")

    # === SOUHLÁSKOVÁ ZAKONČENÍ (vzor muž / vzor pán) ===
    mekke_l = {x.lower() for x in vyjimky["muzi_mekke_l"]}
    mekke_szc = {x.lower() for x in vyjimky["muzi_mekke_s_z_c"]}
    vkladne_el = {x.lower() for x in vyjimky["muzi_vkladne_e_el"]}
    nevkladne_ek = {x.lower() for x in vyjimky["muzi_nevkladne_ek"]}
    nevkladne_ec = {x.lower() for x in vyjimky["muzi_nevkladne_ec"]}
    r_vok_re = {x.lower() for x in vyjimky["muzi_r_tvrde_vokativ_re"]}
    el_dubl = {x.lower() for x in vyjimky["muzi_el_dubleta_vokativ"]}

    # 11. Podtyp -ec (Němec, Moravec, Adamec, Jakubec, Samec, Vavřinec) -> pohyblivé e + vzor muž
    if low.endswith(("ec", "ěc")) and len(slovo) >= 5 and low not in nevkladne_ec:
        kmen = _vypust_vkladne_e_ec(slovo)
        p5_a = kmen[:-1] + "če"
        p5_b = kmen + "i"
        p36 = kmen + "ovi"
        p36_var = [p36, kmen + "i"] if (je_krestni or low == "němec") else [p36]
        pady = {
            1: slovo,
            2: kmen + "e",
            3: p36,
            4: kmen + "e",
            5: p5_a,
            6: p36,
            7: kmen + "em",
        }
        varianty = {
            1: [slovo], 2: [kmen + "e"], 3: p36_var, 4: [kmen + "e"],
            5: [p5_a, p5_b], 6: p36_var, 7: [kmen + "em"],
        }
        rod = [kmen + "ovi"] if typ == "prijmeni" else []
        jist = "jisté" if v_slovniku else "odhad"
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="muž (-ec s pohyblivým e)",
            jistota=jist,
            duvod_jistoty="český typ -ec s pohyblivým -e-" if jist == "jisté" else "odhad pohyblivého -e- u neznámého -ec",
        )

    # 12. Vzor muž (měkké souhlásky ž, š, č, ř, c, j, ď, ť, ň, ľ, ć, ś, ź, ń; měkké -l Král; -x; cizí -sch/-sh/-s/-tz/-cz/-cs/-sz)
    je_mekky = (
        low[-1] in MEKKE_SOUHLASKY
        or low in mekke_l
        or low in mekke_szc
        or low.endswith(("x", "z", "sch", "sh", "cs"))
        or (low.endswith("s") and len(slovo) >= 4 and not low.endswith(("ss", "us", "aus")))
    )
    if je_mekky:
        if low[-1] == "ň":
            kmen_e = slovo[:-1] + "ně"
            kmen_i = slovo[:-1] + "ni"
            kmen_em = slovo[:-1] + "něm"
            kmen_ovi = slovo + "ovi"
        elif low[-1] == "ď":
            kmen_e = slovo[:-1] + "dě"
            kmen_i = slovo[:-1] + "di"
            kmen_em = slovo[:-1] + "děm"
            kmen_ovi = slovo + "ovi"
        elif low[-1] == "ť":
            kmen_e = slovo[:-1] + "tě"
            kmen_i = slovo[:-1] + "ti"
            kmen_em = slovo[:-1] + "těm"
            kmen_ovi = slovo + "ovi"
        else:
            kmen_e = slovo + "e"
            kmen_i = slovo + "i"
            kmen_em = slovo + "em"
            kmen_ovi = slovo + "ovi"

        p36_var = [kmen_ovi, kmen_i] if je_krestni else [kmen_ovi]
        pady = {
            1: slovo,
            2: kmen_e,
            3: kmen_ovi,
            4: kmen_e,
            5: kmen_i,
            6: kmen_ovi,
            7: kmen_em,
        }
        varianty = {
            1: [slovo], 2: [kmen_e], 3: p36_var, 4: [kmen_e],
            5: [kmen_i], 6: p36_var, 7: [kmen_em],
        }
        rod = [kmen_ovi] if typ == "prijmeni" else []
        cizi = bool(_CIZI_ZNAKY_RE.search(slovo)) and not low.endswith(("x", "s"))
        # České měkké souhlásky -š/-ž/-č/-ř/-j/-c jsou vysoce spolehlivé
        if typ == "prijmeni" and low.endswith(("eň", "ij")):
            jist = "odhad"
            duvod = "příjmení na -eň a -ij se neskloňují jednotně, rozhoduje zvyk v rodině"
        elif low in mekke_l or low in mekke_szc or (not cizi and (v_slovniku or low[-1] in set("žščřjďťň"))):
            jist = "jisté"
            duvod = "pravidelný vzor muž"
        else:
            jist = "odhad"
            duvod = "odhad vzoru muž" + (" (cizí zakončení)" if cizi else "")
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="muž",
            jistota=jist,
            duvod_jistoty=duvod,
        )

    # 13. Cizí -us / -aus / -ss (Klaus, Kraus, Strauss, Markus, Julius, Marius)
    if low.endswith(("aus", "us", "ss")) and len(slovo) >= 4:
        # Kraus/Klaus/Strauss: muž s variantou pán
        pady = {
            1: slovo, 2: slovo + "e", 3: slovo + "ovi", 4: slovo + "e",
            5: slovo + "i", 6: slovo + "ovi", 7: slovo + "em",
        }
        p36_var = [slovo + "ovi", slovo + "i", slovo + "u"] if je_krestni else [slovo + "ovi"]
        varianty = {
            1: [slovo], 2: [slovo + "e", slovo + "a"], 3: p36_var,
            4: [slovo + "e", slovo + "a"], 5: [slovo + "i", slovo + "e"],
            6: p36_var, 7: [slovo + "em"],
        }
        rod = [slovo + "ovi"] if typ == "prijmeni" else []
        return VysledekSlova(
            slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
            rodina=rod[0] if rod else None, rodina_varianty=rod,
            vzor="muž/pán (-us/-aus/-ss)",
            jistota="jisté" if v_slovniku else "odhad",
            duvod_jistoty="pravidlo pro jména na -us/-aus/-ss (dubleta muž/pán)",
        )

    # 14. Vzor pán (tvrdé a obojetné souhlásky)
    kmen = slovo
    vkladne_pouzito = False
    nejiste_vkladne = False

    # Pohyblivé -e- u -ek / -ěk (Marek, Hájek, Jelínek, Vaněk, Zdeněk, Sedláček...)
    if low.endswith(("ek", "ěk")) and len(slovo) >= 4 and low not in nevkladne_ek:
        # Vlek, Křek: bez -e- by nezbyla slabika, takže zůstává (Vleka); Vlček a Srnek ho vypouštějí
        zbyva_slabika = _SLABIKA_RE.search(low[:-2]) is not None
        if low[-3] not in SAMOHLASKY and zbyva_slabika:
            kmen = _vypust_vkladne_e_ek(slovo)
            vkladne_pouzito = True
            if not v_slovniku:
                nejiste_vkladne = True
    # Pohyblivé -e- u vybraných -el (Havel, Karel, Pavel)
    elif low in vkladne_el:
        kmen = slovo[:-2] + "l"
        vkladne_pouzito = True

    kmen_low = kmen.lower()

    # 5. pád (vokativ) u vzoru pán
    if low in el_dubl:
        p5 = kmen + "e"
        p5_var = [kmen + "e", kmen + "i"]
    elif low in r_vok_re:
        p5 = kmen[:-1] + "ře"
        p5_var = [p5]
    elif kmen_low.endswith("th"):
        # Horváth, Tóth -> koncovka -e (nikoli -u!)
        p5 = kmen + "e"
        p5_var = [p5]
    elif kmen_low.endswith(("k", "g", "h", "ch")):
        p5 = kmen + "u"
        p5_var = [p5]
    elif kmen_low.endswith("r") and len(kmen) >= 3 and kmen_low[-2] not in SAMOHLASKY and kmen_low[-2] != "h" and not _CIZI_ZNAKY_RE.search(slovo):
        # České souhláskové shluky před -r (např. Vondr, Šustr, Prágr; nikoli německé -hr jako Pehr/Bohr)
        p5 = kmen[:-1] + "ře"
        p5_var = [p5, kmen + "e"]
    else:
        p5 = kmen + "e"
        p5_var = [p5]

    p36 = kmen + "ovi"
    p36_var = [p36, kmen + "u"] if je_krestni else [p36]

    pady = {
        1: slovo,
        2: kmen + "a",
        3: p36,
        4: kmen + "a",
        5: p5,
        6: p36,
        7: kmen + "em",
    }
    varianty = {
        1: [slovo], 2: [kmen + "a"], 3: p36_var, 4: [kmen + "a"],
        5: p5_var, 6: p36_var, 7: [kmen + "em"],
    }
    rod = [kmen + "ovi"] if typ == "prijmeni" else []

    cizi = bool(_CIZI_ZNAKY_RE.search(slovo))
    # Jasné české přípony (i u slov mimo slovník) -> jisté
    jasna_ceska_pripona = low.endswith((
        "ák", "ík", "ek", "ěk", "an", "ín", "án", "ál", "il", "yl", "al",
        "ub", "up", "at", "át", "ov", "ev", "slav", "mír", "mil",
    )) and not cizi

    if typ == "prijmeni" and not vkladne_pouzito and low.endswith(("el", "ěl", "en")) and not low.endswith(("iel", "ael", "uel")):
        jist = "odhad"
        duvod = "u příjmení na -el a -en rozhoduje zvyk v rodině, jestli se -e- vypouští (Kozla i Kozela)"
    elif low.endswith("ł"):
        jist = "odhad"
        duvod = "polské jméno na -ł, český tvar je jen odhad"
    elif v_slovniku and not (typ == "prijmeni" and cizi):
        jist = "jisté"
        duvod = "pravidelný vzor pán" + (" (pohyblivé -e-)" if vkladne_pouzito else "")
    elif nejiste_vkladne:
        jist = "odhad"
        duvod = "neznámé jméno na -ek (předpokládané pohyblivé -e-)"
    elif jasna_ceska_pripona:
        jist = "jisté"
        duvod = "pravidelný český vzor pán"
    elif cizi or low.endswith(("er", "el", "en")):
        jist = "odhad"
        duvod = "cizí nebo mimo-slovníkový tvar skloňovaný podle vzoru pán"
    else:
        jist = "odhad"
        duvod = "mimo slovník, odhad podle vzoru pán"

    return VysledekSlova(
        slovo=slovo, pohlavi="M", typ=typ, pady=pady, varianty=varianty,
        rodina=rod[0] if rod else None, rodina_varianty=rod,
        vzor="pán" + (" (pohyblivé e)" if vkladne_pouzito else ""),
        jistota=jist,
        duvod_jistoty=duvod,
    )


def _min_jistota(a: str, b: str) -> str:
    poradi = {"nevím": 0, "odhad": 1, "jisté": 2}
    return a if poradi.get(a, 0) <= poradi.get(b, 0) else b


def sklonuj_slovo(
    slovo: str,
    pohlavi: str,
    typ: str = "prijmeni",
    v_slovniku: bool = False,
) -> VysledekSlova:
    """Vyskloňuje jedno jméno nebo dvojité (spojovníkové) příjmení."""
    s = unicodedata.normalize("NFC", slovo or "").strip()
    ok, duvod = _je_platne_jmeno(s)
    if not ok:
        return _nevim_vysledek(s, pohlavi, typ, duvod)

    if pohlavi not in ("M", "F"):
        return _nevim_vysledek(s, pohlavi, typ, "nejasné pohlaví brání bezpečnému skloňování")

    # Dvojité (spojovníkové) příjmení nebo jméno (např. Novák-Dvořák, Svoboda-Novotný, Krátká-Malá)
    if "-" in s and not s.startswith("-") and not s.endswith("-"):
        casti = [c for c in s.split("-") if c]
        if len(casti) >= 2:
            vysledky = [sklonuj_slovo(c, pohlavi, typ, v_slovniku) for c in casti]
            pady = {i: "-".join(v.pady[i] for v in vysledky) for i in range(1, 8)}
            varianty: dict[int, list[str]] = {}
            for i in range(1, 8):
                prim = pady[i]
                # Základní kombinace primárních tvarů (případně 2. varianta poslední části)
                vars_i = [prim]
                if len(vysledky[-1].varianty[i]) > 1:
                    prefix = "-".join(v.pady[i] for v in vysledky[:-1])
                    for alt in vysledky[-1].varianty[i][1:]:
                        vars_i.append(f"{prefix}-{alt}")
                varianty[i] = _dedup(vars_i)
            rod_list: list[str] = []
            if typ == "prijmeni" and all(v.rodina for v in vysledky):
                rod_list = ["-".join(v.rodina or v.slovo for v in vysledky)]
            jist = "jisté"
            for v in vysledky:
                jist = _min_jistota(jist, v.jistota)
            return VysledekSlova(
                slovo=s,
                pohlavi=pohlavi,
                typ=typ,
                pady=pady,
                varianty=varianty,
                rodina=rod_list[0] if rod_list else None,
                rodina_varianty=rod_list,
                vzor=" + ".join(v.vzor for v in vysledky),
                jistota=jist,
                duvod_jistoty="dvojité jméno/příjmení skloňované po částech",
            )

    # Jméno celé velkými písmeny se skloňuje v běžném zápisu a tvary se vrátí zase velké (NOVÁK -> NOVÁKU)
    if s.isupper():
        v = sklonuj_slovo(s[0] + s[1:].lower(), pohlavi, typ, v_slovniku)
        return replace(
            v,
            slovo=s,
            pady={i: x.upper() for i, x in v.pady.items()},
            varianty={i: [x.upper() for x in xs] for i, xs in v.varianty.items()},
            rodina=v.rodina.upper() if v.rodina else v.rodina,
            rodina_varianty=[x.upper() for x in v.rodina_varianty],
        )

    vyjimky = nacti_vyjimky()
    if pohlavi == "F":
        return _sklonuj_jedno_slovo_zenske(s, typ, vyjimky, v_slovniku)
    return _sklonuj_jedno_slovo_muzske(s, typ, vyjimky, v_slovniku)

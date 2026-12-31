"""Příkazová řádka (CLI) pro balíček sedm-padu."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from typing import Sequence

from sedm_padu import __version__
from sedm_padu.export import exportuj_databazi
from sedm_padu.motor import osloveni, sklonuj, urci_pohlavi


def _spoj_jmeno(casti: Sequence[str]) -> str:
    return " ".join(c.strip() for c in casti if c.strip())


def _zajisti_kodovani() -> None:
    """Roura nebo stará konzole bez českých znaků by jinak skončila chybou; pak se píše v UTF-8."""
    for proud in (sys.stdout, sys.stderr):
        try:
            "ěščřžýáíéúůňťďľĺŕ".encode(getattr(proud, "encoding", None) or "utf-8")
        except (LookupError, UnicodeEncodeError):
            if hasattr(proud, "reconfigure"):
                proud.reconfigure(encoding="utf-8")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sedm-padu",
        description="Skloňování českých jmen a příjmení do všech 7 pádů, oslovení a určení pohlaví.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="prikaz", required=True)

    p_skl = sub.add_parser("sklonuj", help="Vyskloňuje jméno nebo celé jméno do 1. až 7. pádu.")
    p_skl.add_argument("jmeno", nargs="+", help="Jméno, příjmení nebo celé jméno včetně titulů.")
    p_skl.add_argument("-p", "--pad", type=int, choices=range(1, 8), help="Vypíše pouze zvolený pád (1 až 7).")
    p_skl.add_argument("-g", "--pohlavi", choices=["M", "F"], help="Volitelné vynucení pohlaví (M nebo F).")
    p_skl.add_argument("--json", action="store_true", help="Výstup ve formátu JSON.")

    p_osl = sub.add_parser("osloveni", help="Vytvoří e-mailové nebo formální oslovení s bezpečnou náhradou.")
    p_osl.add_argument("jmeno", nargs="+", help="Jméno, příjmení nebo celé jméno včetně titulů.")
    p_osl.add_argument(
        "-s",
        "--styl",
        default="dobry_den",
        choices=["tykani", "pane_pani", "dobry_den", "formalni", "formalni_titul"],
        help="Styl oslovení (výchozí: dobry_den).",
    )
    p_osl.add_argument("-g", "--pohlavi", choices=["M", "F"], help="Volitelné vynucení pohlaví (M nebo F).")
    p_osl.add_argument("--pozdrav", help="Vlastní pozdrav (např. 'Zdravím' nebo 'Milý').")
    p_osl.add_argument("--nahrada", help="Bezpečná náhrada při nízké jistotě nebo nejasném pohlaví.")
    p_osl.add_argument(
        "--min-jistota",
        default="odhad",
        choices=["jisté", "odhad", "nevím"],
        help="Minimální jistota pro použití vyskloňovaného tvaru (výchozí: odhad).",
    )
    p_osl.add_argument("--json", action="store_true", help="Výstup ve formátu JSON.")

    p_poh = sub.add_parser("pohlavi", help="Určí pohlaví (M, F, nejasne) ze jména a příjmení.")
    p_poh.add_argument("jmeno", nargs="+", help="Jméno, příjmení nebo celé jméno.")
    p_poh.add_argument("--json", action="store_true", help="Výstup ve formátu JSON.")

    p_exp = sub.add_parser("export", help="Vygeneruje tabulku všech přiložených jmen do CSV nebo SQLite.")
    p_exp.add_argument("--csv", dest="csv_cesta", help="Cesta pro uložení UTF-8 CSV souboru.")
    p_exp.add_argument("--sqlite", dest="sqlite_cesta", help="Cesta pro uložení SQLite databáze.")
    p_exp.add_argument("--prepsat", action="store_true", help="Přepíše soubory, které už existují.")
    p_exp.add_argument("--json", action="store_true", help="Výstup statistik ve formátu JSON.")

    p_ver = sub.add_parser("zkontroluj-verzi", help="Zkontroluje, zda na GitHubu vyšla novější verze.")
    p_ver.add_argument("--json", action="store_true", help="Výstup ve formátu JSON.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _zajisti_kodovani()
    parser = _build_parser()
    args = parser.parse_args(argv)
    if hasattr(args, "jmeno") and not _spoj_jmeno(args.jmeno):
        parser.error("Zadejte jméno.")

    if args.prikaz == "zkontroluj-verzi":
        from sedm_padu.verze import je_povolena, zkontroluj_verzi

        chyby: list[str] = []
        vysledek = zkontroluj_verzi(__version__, vynutit=True, pri_chybe=chyby.append)
        if args.json:
            payload = (
                {
                    "aktualni": vysledek.aktualni,
                    "nova": vysledek.nova,
                    "novejsi": True,
                    "odkaz": vysledek.odkaz,
                    "aktualizace": vysledek.aktualizace,
                }
                if vysledek is not None
                else {"aktualni": __version__, "nova": None, "novejsi": False}
            )
            if chyby:
                payload["chyba"] = chyby[0]
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        if vysledek is not None:
            print(vysledek.zprava())
        elif not je_povolena(vychozi=True):
            print("Kontrola verze je vypnutá.")
        elif chyby:
            print(f"Kontrola se nepovedla ({chyby[0]}), zkuste to později.", file=sys.stderr)
            return 1
        else:
            print(f"Novější verze nenalezena (máte {__version__}).")
        return 0

    pripominka = None
    if not getattr(args, "json", False):
        from sedm_padu.verze import spust_pripominku_na_pozadi

        pripominka = spust_pripominku_na_pozadi(__version__)

    rc = 1
    if args.prikaz == "sklonuj":
        res = sklonuj(_spoj_jmeno(args.jmeno), pohlavi=args.pohlavi)
        if args.json:
            print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
            return 0
        if args.pad is not None:
            print(res.pady[args.pad])
            rc = 0
        else:
            for i in range(1, 8):
                print(f"{i}. pád: {res.pady[i]}")
            if res.rodina:
                print(f"Rodina: {res.rodina}")
            print(f"Pohlaví: {res.pohlavi} ({res.pohlavi_jistota})")
            print(f"Jistota: {res.jistota} ({res.duvod_jistoty})")
            rc = 0

    elif args.prikaz == "osloveni":
        res = osloveni(
            _spoj_jmeno(args.jmeno),
            pohlavi=args.pohlavi,
            styl=args.styl,
            pozdrav=args.pozdrav,
            bezpecna_nahrada=args.nahrada,
            min_jistota=args.min_jistota,
        )
        if args.json:
            print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
            return 0
        print(res.text)
        rc = 0

    elif args.prikaz == "pohlavi":
        res = urci_pohlavi(_spoj_jmeno(args.jmeno))
        if args.json:
            print(
                json.dumps(
                    {"pohlavi": res.pohlavi, "jistota": res.jistota, "duvod": res.duvod},
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        print(f"{res.pohlavi} ({res.jistota}): {res.duvod}")
        rc = 0

    elif args.prikaz == "export":
        if not args.csv_cesta and not args.sqlite_cesta:
            parser.error("Zadejte alespoň --csv nebo --sqlite.")
        try:
            stats = exportuj_databazi(csv_cesta=args.csv_cesta, sqlite_cesta=args.sqlite_cesta, prepsat=args.prepsat)
        except FileExistsError as e:
            print(f"Nic se nezapsalo: {e}. Zadejte jiné jméno, nebo přidejte --prepsat.", file=sys.stderr)
            return 1
        except (OSError, ValueError, sqlite3.Error) as e:
            print(f"Export se nepovedl, původní soubory zůstaly beze změny: {e}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(stats, ensure_ascii=False, indent=2))
            return 0
        print(f"Exportováno {stats['celkem']} záznamů ({stats['krestni']} křestních jmen, {stats['prijmeni']} příjmení).")
        rc = 0

    if pripominka is not None:
        pripominka.join(timeout=3.2)
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

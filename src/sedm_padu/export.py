"""Export kompletní vyskloňované databáze jmen a příjmení do UTF-8 CSV a SQLite."""

from __future__ import annotations

import csv
from datetime import date
import json
import os
import shutil
from pathlib import Path
import sqlite3
import tempfile

from sedm_padu.data.slovnik import DEFAULT_CORPUS_CSV
from sedm_padu.pravidla import sklonuj_slovo

CITACE_CSU = (
    "Zdroj části seznamu křestních jmen a jejich novorozeneckých četností: "
    "Český statistický úřad (https://csu.gov.cz/nejoblibenejsi_detska_jmena), "
    "licence CC BY 4.0 "
    "(https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu). "
    "Údaje jsou upravené a odvozené a nepředstavují nezměněnou oficiální statistiku ČSÚ."
)
CITACE_WIKIDATA = (
    "Wikidata strukturovaná data hlavního jmenného prostoru, "
    "licence CC0 1.0 Universal (https://www.wikidata.org/wiki/Wikidata:Copyright)."
)


def _bezpecna_bunka(hodnota: object) -> object:
    """Text, který by Excel vyhodnotil jako vzorec, dostane na začátek apostrof."""
    if isinstance(hodnota, str) and hodnota.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + hodnota
    return hodnota


def _docasny_vedle(cil: Path) -> Path:
    cil.parent.mkdir(parents=True, exist_ok=True)
    fd, jmeno = tempfile.mkstemp(prefix=f".{cil.name}.", suffix=".tmp", dir=cil.parent)
    os.close(fd)
    return Path(jmeno)


def _prava_souboru(cil: Path) -> int:
    if cil.exists():
        return cil.stat().st_mode & 0o777
    maska = os.umask(0)
    os.umask(maska)
    return 0o666 & ~maska


def exportuj_databazi(
    csv_cesta: Path | str | None = None,
    sqlite_cesta: Path | str | None = None,
    *,
    korpus_cesta: Path | str | None = None,
    prepsat: bool = False,
) -> dict[str, int]:
    """Vygeneruje vyskloňovanou tabulku jmen a příjmení do CSV a/nebo SQLite a vrátí statistiky.

    Existující soubor přepíše jen s ``prepsat=True``, jinak vyvolá ``FileExistsError``.
    """
    src = Path(korpus_cesta) if korpus_cesta is not None else DEFAULT_CORPUS_CSV
    if not src.exists():
        raise FileNotFoundError(f"Chybí zdrojový korpus jmen: {src}")

    out_csv = Path(csv_cesta) if csv_cesta is not None else None
    out_sqlite = Path(sqlite_cesta) if sqlite_cesta is not None else None
    # Odkaz (symlink) zůstane odkazem, vymění se až soubor, na který vede
    out_csv = out_csv.resolve() if out_csv else None
    out_sqlite = out_sqlite.resolve() if out_sqlite else None
    if out_csv is None and out_sqlite is None:
        raise ValueError("Zadejte alespoň jednu výstupní cestu (csv_cesta nebo sqlite_cesta).")

    if out_csv == out_sqlite or src.resolve() in (out_csv, out_sqlite):
        raise ValueError("Zdrojový korpus, CSV a SQLite musí být tři různé soubory.")
    for cil in (out_csv, out_sqlite):
        if cil is not None and cil.is_dir():
            raise IsADirectoryError(f"{cil} je složka, zadejte jméno souboru.")
        if cil is not None and cil.exists() and not prepsat:
            raise FileExistsError(f"soubor {cil} už existuje")
    if out_sqlite is not None and any(Path(f"{out_sqlite}{p}").exists() for p in ("-wal", "-journal")):
        raise OSError(f"databázi {out_sqlite} má otevřenou jiný program, nejdřív ho zavřete")

    with src.open(encoding="utf-8-sig", newline="") as f:
        radky = list(csv.DictReader(f))

    stats = {
        "celkem": 0,
        "krestni": 0,
        "prijmeni": 0,
        "krestni_m": 0,
        "krestni_f": 0,
        "krestni_obourodne": 0,
        "prijmeni_m": 0,
        "prijmeni_f": 0,
        "jistota_jiste": 0,
        "jistota_odhad": 0,
        "jistota_nevim": 0,
    }

    zpracovane: list[tuple] = []
    for r in radky:
        jmeno = r["jmeno"].strip()
        typ = r["typ"].strip()
        pohlavi = r["pohlavi"].strip()
        obourodne = int(r["obourodne"]) if r.get("obourodne") else 0
        zdroj = r.get("zdroj", "").strip()
        cetnost_csu = int(r["cetnost_csu"]) if r.get("cetnost_csu") else 0
        poradi_csu = int(r["poradi_csu"]) if r.get("poradi_csu") else None
        cetnost_wd = int(r["cetnost_wd"]) if r.get("cetnost_wd") else 0

        res = sklonuj_slovo(jmeno, pohlavi, typ, v_slovniku=True)
        var_p5 = "|".join(res.varianty[5])
        rodina = res.rodina or None

        zpracovane.append((
            jmeno, jmeno.lower(), typ, pohlavi, obourodne,
            zdroj, cetnost_csu, poradi_csu, cetnost_wd,
            res.vzor, res.jistota, res.duvod_jistoty,
            res.pady[1], res.pady[2], res.pady[3], res.pady[4],
            res.pady[5], res.pady[6], res.pady[7],
            var_p5, rodina,
        ))

        stats["celkem"] += 1
        stats[typ] += 1
        if typ == "krestni":
            stats["krestni_m" if pohlavi == "M" else "krestni_f"] += 1
            if obourodne:
                stats["krestni_obourodne"] += 1
        else:
            stats["prijmeni_m" if pohlavi == "M" else "prijmeni_f"] += 1

        if res.jistota == "jisté":
            stats["jistota_jiste"] += 1
        elif res.jistota == "odhad":
            stats["jistota_odhad"] += 1
        else:
            stats["jistota_nevim"] += 1

    # Obojí se nejdřív celé zapíše vedle a teprve pak vymění, takže chyba nesmaže starý soubor
    hotove: list[tuple[Path, Path]] = []
    try:
        if out_csv is not None:
            tmp = _docasny_vedle(out_csv)
            hotove.append((tmp, out_csv))
            _zapis_csv(tmp, zpracovane)
        if out_sqlite is not None:
            tmp = _docasny_vedle(out_sqlite)
            hotove.append((tmp, out_sqlite))
            _zapis_sqlite(tmp, zpracovane, stats)
        for tmp, cil in hotove:
            os.chmod(tmp, _prava_souboru(cil))
        _vymen_vse(hotove)
    finally:
        for tmp, _ in hotove:
            tmp.unlink(missing_ok=True)

    return stats


def _vymen_vse(hotove: list[tuple[Path, Path]]) -> None:
    """Vymění všechny cíle, nebo žádný: když druhá výměna selže, první se vrátí zpátky."""
    zalohy: dict[Path, Path] = {}
    vymenene: list[Path] = []
    try:
        for _, cil in hotove:
            if cil.exists():
                zalohy[cil] = _docasny_vedle(cil)
                shutil.copy2(cil, zalohy[cil])
        for tmp, cil in hotove:
            os.replace(tmp, cil)
            vymenene.append(cil)
    except BaseException:
        for cil in vymenene:
            if cil in zalohy:
                shutil.copy2(zalohy[cil], cil)
            else:
                cil.unlink(missing_ok=True)
        raise
    finally:
        for zaloha in zalohy.values():
            zaloha.unlink(missing_ok=True)


def _zapis_csv(cesta: Path, zpracovane: list[tuple]) -> None:
    # utf-8-sig: bez téhle značky otevře Excel háčky a čárky rozbité
    with cesta.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "jmeno", "typ", "pohlavi", "obourodne", "zdroj",
            "cetnost_csu", "poradi_csu", "cetnost_wd",
            "vzor", "jistota", "duvod_jistoty",
            "p1", "p2", "p3", "p4", "p5", "p6", "p7",
            "varianty_p5", "rodina",
        ])
        for row in zpracovane:
            # druhý sloupec (jméno malými písmeny) je jen pro vyhledávání v SQLite
            w.writerow([_bezpecna_bunka("" if x is None else x) for x in (row[0], *row[2:])])


def _zapis_sqlite(cesta: Path, zpracovane: list[tuple], stats: dict[str, int]) -> None:
    con = sqlite3.connect(str(cesta))
    try:
        cur = con.cursor()
        cur.execute(
            """
            CREATE TABLE jmena (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                jmeno TEXT NOT NULL,
                jmeno_lower TEXT NOT NULL,
                typ TEXT NOT NULL,
                pohlavi TEXT NOT NULL,
                obourodne INTEGER NOT NULL DEFAULT 0,
                zdroj TEXT NOT NULL,
                cetnost_csu INTEGER NOT NULL DEFAULT 0,
                poradi_csu INTEGER,
                cetnost_wd INTEGER NOT NULL DEFAULT 0,
                vzor TEXT NOT NULL,
                jistota TEXT NOT NULL,
                duvod_jistoty TEXT NOT NULL,
                p1 TEXT NOT NULL,
                p2 TEXT NOT NULL,
                p3 TEXT NOT NULL,
                p4 TEXT NOT NULL,
                p5 TEXT NOT NULL,
                p6 TEXT NOT NULL,
                p7 TEXT NOT NULL,
                varianty_p5 TEXT NOT NULL,
                rodina TEXT
            )
            """
        )
        cur.execute("CREATE INDEX idx_jmena_lookup ON jmena (jmeno_lower, typ, pohlavi)")
        cur.execute("CREATE INDEX idx_jmena_typ_jistota ON jmena (typ, jistota)")
        cur.execute("CREATE TABLE meta (klic TEXT PRIMARY KEY, hodnota TEXT NOT NULL)")
        cur.executemany(
            """
            INSERT INTO jmena (
                jmeno, jmeno_lower, typ, pohlavi, obourodne, zdroj,
                cetnost_csu, poradi_csu, cetnost_wd, vzor, jistota, duvod_jistoty,
                p1, p2, p3, p4, p5, p6, p7, varianty_p5, rodina
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            zpracovane,
        )
        cur.executemany(
            "INSERT INTO meta (klic, hodnota) VALUES (?, ?)",
            [
                ("datum_exportu", date.today().isoformat()),
                ("zdroj_csu", CITACE_CSU),
                ("zdroj_wikidata", CITACE_WIKIDATA),
                ("statistiky_json", json.dumps(stats, ensure_ascii=False)),
            ],
        )
        con.commit()
    finally:
        con.close()

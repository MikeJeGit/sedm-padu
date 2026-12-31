"""Dvě další sady jmen mimo zlatou sadu. Tvar označený „jisté“ nebo „odhad“ musí být správně."""

from __future__ import annotations

import csv
from pathlib import Path
import unittest

from sedm_padu.data.slovnik import nacti_slovnik
from sedm_padu.pravidla import sklonuj_slovo

SLOZKA = Path(__file__).resolve().parent


def zmer(soubor: str) -> dict:
    sl = nacti_slovnik()
    v = {"jmen": 0, "p5": 0, "vse": 0, "jiste": 0, "nevim": 0, "chyby": []}
    with (SLOZKA / soubor).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            res = sklonuj_slovo(r["jmeno"], r["pohlavi"], r["typ"], (sl.ma_krestni if r["typ"] == "krestni" else sl.ma_prijmeni)(r["jmeno"]))
            spatne = [i for i in range(1, 8) if res.pady[i] not in r[f"p{i}"].split("|")]
            v["jmen"] += 1
            v["p5"] += 5 not in spatne
            v["vse"] += not spatne
            v["jiste"] += res.jistota == "jisté"
            v["nevim"] += res.jistota == "nevím"
            if res.jistota != "nevím":
                v["chyby"] += [f"{r['jmeno']} {r['pohlavi']} {i}. pád: {res.pady[i]!r}, čekáno {r[f'p{i}']}" for i in spatne]
                if r["rodina"] and res.rodina and res.rodina not in r["rodina"].split("|"):
                    v["chyby"].append(f"{r['jmeno']} rodina: {res.rodina!r}, čekáno {r['rodina']}")
    return v


class TestSady(unittest.TestCase):
    def test_dalsi_sady(self):
        for soubor, jmen in (("sada-2.csv", 268), ("sada-3.csv", 182)):
            with self.subTest(soubor):
                v = zmer(soubor)
                print(f"\n[{soubor}] jmen {v['jmen']}, 5. pád {v['p5']}, všech sedm pádů {v['vse']}, jisté {v['jiste']}, nevím {v['nevim']}")
                self.assertEqual(v["jmen"], jmen)
                self.assertEqual(v["chyby"], [])
                self.assertEqual(v["p5"], jmen)

    def test_sady_se_neprekryvaji(self):
        jmena = []
        for soubor in ("zlata-sada.csv", "sada-2.csv", "sada-3.csv"):
            with (SLOZKA / soubor).open(encoding="utf-8", newline="") as f:
                jmena.append({(r["jmeno"], r["typ"], r["pohlavi"]) for r in csv.DictReader(f)})
        self.assertFalse(jmena[0] & jmena[1] or jmena[0] & jmena[2] or jmena[1] & jmena[2])


if __name__ == "__main__":
    unittest.main()

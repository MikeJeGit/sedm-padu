"""Automatické testy balíčku sedm_padu (zlatá sada, pohlaví, tituly, oslovení, CLI, export)."""

from __future__ import annotations

import csv
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from sedm_padu import (
    exportuj_databazi,
    osloveni,
    sklonuj,
    sklonuj_pad,
    sklonuj_slovo,
    urci_pohlavi,
)
from sedm_padu.cli import main as cli_main

TESTS_DIR = Path(__file__).resolve().parent


class TestZlataSada(unittest.TestCase):
    """Porovnání kódu s nezávislou ruční sadou tests/zlata-sada.csv."""

    def test_presnost_na_zlate_sade(self) -> None:
        cesta = TESTS_DIR / "zlata-sada.csv"
        self.assertTrue(cesta.exists(), "Chybí tests/zlata-sada.csv")
        with cesta.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 400, "Zlatá sada musí mít aspoň 400 jmen")

        celkem_padu = 0
        spravne_padu = 0
        celkem_p5 = 0
        spravne_p5 = 0
        celkem_rodina = 0
        spravne_rodina = 0
        chyby: list[str] = []

        for r in rows:
            res = sklonuj_slovo(r["jmeno"], r["pohlavi"], r["typ"], v_slovniku=True)
            for i in range(1, 8):
                ocekavano = [x.strip() for x in r[f"p{i}"].split("|") if x.strip()]
                ziskano = res.pady[i]
                celkem_padu += 1
                if i == 5:
                    celkem_p5 += 1
                if ziskano in ocekavano:
                    spravne_padu += 1
                    if i == 5:
                        spravne_p5 += 1
                else:
                    chyby.append(
                        f"{r['jmeno']} ({r['typ']}/{r['pohlavi']}) p{i}: "
                        f"očekáváno {ocekavano}, vráceno {ziskano!r} [{res.vzor}]"
                    )
            if r["rodina"].strip():
                ocek_rod = [x.strip() for x in r["rodina"].split("|") if x.strip()]
                celkem_rodina += 1
                if res.rodina in ocek_rod:
                    spravne_rodina += 1
                else:
                    chyby.append(
                        f"{r['jmeno']} ({r['typ']}/{r['pohlavi']}) rodina: "
                        f"očekáváno {ocek_rod}, vráceno {res.rodina!r}"
                    )

        uspesnost_p5 = 100.0 * spravne_p5 / celkem_p5
        uspesnost_vse = 100.0 * spravne_padu / celkem_padu
        uspesnost_rod = 100.0 * spravne_rodina / celkem_rodina

        print(
            f"\n[ZLATÁ SADA ({len(rows)} jmen)] "
            f"5. pád: {spravne_p5}/{celkem_p5} ({uspesnost_p5:.2f}%), "
            f"všechny pády: {spravne_padu}/{celkem_padu} ({uspesnost_vse:.2f}%), "
            f"rodina: {spravne_rodina}/{celkem_rodina} ({uspesnost_rod:.2f}%)"
        )
        if chyby:
            print("Chyby na zlaté sadě:")
            for ch in chyby:
                print("  -", ch)

        self.assertGreaterEqual(uspesnost_p5, 99.0, f"5. pád pod 99 %: {uspesnost_p5:.2f}%")
        self.assertGreaterEqual(uspesnost_vse, 98.0, f"Všechny pády pod 98 %: {uspesnost_vse:.2f}%")


class TestPohlavi(unittest.TestCase):
    def test_jednoznacna_jmena(self) -> None:
        self.assertEqual(urci_pohlavi("Petr", "Novák").pohlavi, "M")
        self.assertEqual(urci_pohlavi("Jana", "Nováková").pohlavi, "F")
        self.assertEqual(urci_pohlavi("Jana", "Novák").pohlavi, "F")
        self.assertEqual(urci_pohlavi("Petr", "Janů").pohlavi, "M")
        self.assertEqual(urci_pohlavi("Eva", "Krejčí").pohlavi, "F")
        self.assertEqual(urci_pohlavi("Marie").pohlavi, "F")
        self.assertEqual(urci_pohlavi("Milan").pohlavi, "M")

    def test_obourodna_jmena(self) -> None:
        self.assertEqual(urci_pohlavi("Nikola").pohlavi, "nejasne")
        self.assertEqual(urci_pohlavi("Saša").pohlavi, "nejasne")
        self.assertEqual(urci_pohlavi("Alex").pohlavi, "nejasne")
        self.assertEqual(urci_pohlavi("René").pohlavi, "nejasne")
        self.assertEqual(urci_pohlavi("Nikola", "Nováková").pohlavi, "F")
        self.assertEqual(urci_pohlavi("Nikola", "Novák").pohlavi, "M")
        self.assertEqual(urci_pohlavi("Saša", "Dvořáková").pohlavi, "F")


class TestCelaJmenaATituly(unittest.TestCase):
    def test_tituly_pred_a_za(self) -> None:
        r = sklonuj("doc. Ing. Petr Novák, Ph.D.")
        self.assertEqual(r.tituly_pred, ("doc.", "Ing."))
        self.assertEqual(r.tituly_za, ("Ph.D.",))
        self.assertEqual(r.jmeno, "Petr")
        self.assertEqual(r.prijmeni, "Novák")
        self.assertEqual(r.pady[2], "doc. Ing. Petra Nováka, Ph.D.")
        self.assertEqual(r.pad(5), "doc. Ing. Petře Nováku, Ph.D.")
        self.assertEqual(r.rodina, "Novákovi")

        r2 = sklonuj("Mgr. et Mgr. Marie Svobodová, MBA")
        self.assertEqual(r2.tituly_pred, ("Mgr.", "et", "Mgr."))
        self.assertEqual(r2.tituly_za, ("MBA",))
        self.assertEqual(r2.pohlavi, "F")
        self.assertEqual(r2.pady[3], "Mgr. et Mgr. Marii Svobodové, MBA")
        self.assertEqual(r2.pady[5], "Mgr. et Mgr. Marie Svobodová, MBA")

    def test_sklonuj_pad(self) -> None:
        self.assertEqual(sklonuj_pad("Petr Novák", 5), "Petře Nováku")
        self.assertEqual(sklonuj_pad("Jana", 3, "Nováková"), "Janě Novákové")
        with self.assertRaises(ValueError):
            sklonuj_pad("Petr Novák", 8)
        with self.assertRaises(ValueError):
            sklonuj("Petr Novák").pad(0)

    def test_dvojite_prijmeni(self) -> None:
        r = sklonuj("Jan", "Novák-Dvořák")
        self.assertEqual(r.pady[2], "Jana Nováka-Dvořáka")
        self.assertEqual(r.pady[5], "Jane Nováku-Dvořáku")
        self.assertEqual(r.rodina, "Novákovi-Dvořákovi")

        rf = sklonuj("Eva", "Krátká-Malá")
        self.assertEqual(rf.pady[4], "Evu Krátkou-Malou")
        self.assertEqual(rf.rodina, "Krátcí-Malí")


class TestJistotaANeznama(unittest.TestCase):
    def test_neplatna_a_neznama_nejsou_jiste(self) -> None:
        for vstup in ("", "J.", "info@example.com", "Admin", "12345", "Иван", "Xyzqwu"):
            r = sklonuj(vstup)
            self.assertNotEqual(r.jistota, "jisté", f"Neplatný vstup {vstup!r} nesmí mít jistotu 'jisté'")
            self.assertEqual(r.jistota, "nevím", f"Očekáváno 'nevím' pro {vstup!r}, bylo {r.jistota!r}")

    def test_neznamy_cizi_tvar_neni_jiste(self) -> None:
        r = sklonuj("Krzysztof", "Wyszomirski-Kowalew", pohlavi="M")
        self.assertIn(r.jistota, ("odhad", "nevím"))


class TestOsloveni(unittest.TestCase):
    def test_tykani(self) -> None:
        self.assertEqual(osloveni("Petr", "Novák", styl="tykani").text, "Ahoj Petře")
        self.assertEqual(osloveni("Jana", "Nováková", styl="tykani").text, "Ahoj Jano")
        self.assertEqual(osloveni("Marek", "Svoboda", styl="tykani").text, "Ahoj Marku")
        self.assertEqual(osloveni("Jiří", "Krejčí", styl="tykani").text, "Ahoj Jiří")
        self.assertEqual(osloveni("Mike", "Smith", styl="tykani").text, "Ahoj Miku")

    def test_vykani_a_tituly(self) -> None:
        self.assertEqual(osloveni("Petr", "Novák", styl="pane_pani").text, "pane Nováku")
        self.assertEqual(osloveni("Jana", "Nováková", styl="pane_pani").text, "paní Nováková")
        self.assertEqual(osloveni("Eva", "Krejčí", styl="pane_pani").text, "paní Krejčí")
        self.assertEqual(osloveni("Petr", "Janů", styl="pane_pani").text, "pane Janů")
        self.assertEqual(osloveni("Anna", "Petrosjan", styl="pane_pani").text, "paní Petrosjan")
        self.assertEqual(osloveni("Petr", "Novák", styl="dobry_den").text, "Dobrý den, pane Nováku")
        self.assertEqual(osloveni("Jana", "Nováková", styl="formalni").text, "Vážená paní Nováková")
        self.assertEqual(
            osloveni("Mgr. Petr Novák, Ph.D.", styl="formalni_titul").text,
            "Vážený pane doktore",
        )
        self.assertEqual(
            osloveni("prof. Ing. Jana Nováková, CSc.", styl="formalni_titul").text,
            "Vážená paní profesorko",
        )

    def test_bezpecna_nahrada(self) -> None:
        o1 = osloveni("Nikola", styl="tykani")
        self.assertTrue(o1.pouzita_nahrada)
        self.assertEqual(o1.text, "Ahoj")

        o2 = osloveni("Admin", styl="dobry_den")
        self.assertTrue(o2.pouzita_nahrada)
        self.assertEqual(o2.text, "Dobrý den")

        o3 = osloveni("Saša", "Janů", styl="formalni", bezpecna_nahrada="Vážený zákazníku")
        self.assertTrue(o3.pouzita_nahrada)
        self.assertEqual(o3.text, "Vážený zákazníku")


class TestCLI(unittest.TestCase):
    def _run_cli(self, argv: list[str]) -> tuple[int, str]:
        buf = StringIO()
        with patch("sys.stdout", buf):
            code = cli_main(argv)
        return code, buf.getvalue().strip()

    def test_cli_sklonuj_pad(self) -> None:
        code, out = self._run_cli(["sklonuj", "Petr", "Novák", "--pad", "5"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "Petře Nováku")

    def test_cli_osloveni(self) -> None:
        code, out = self._run_cli(["osloveni", "Mgr. Jana Nováková", "--styl", "formalni_titul"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "Vážená paní magistro")

    def test_cli_pohlavi_json(self) -> None:
        code, out = self._run_cli(["pohlavi", "Nikola", "Nováková", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["pohlavi"], "F")
        self.assertEqual(data["jistota"], "jisté")


class TestExportDatabaze(unittest.TestCase):
    def test_sqlite_a_csv_integrita(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "jmena_prijmeni.csv"
            db_path = Path(tmp) / "jmena_prijmeni.sqlite"
            stats = exportuj_databazi(csv_cesta=csv_path, sqlite_cesta=db_path)

            self.assertTrue(csv_path.exists())
            self.assertTrue(db_path.exists())

            with csv_path.open(encoding="utf-8", newline="") as f:
                csv_rows = sum(1 for _ in csv.DictReader(f))

            con = sqlite3.connect(str(db_path))
            db_rows = con.execute("SELECT COUNT(*) FROM jmena").fetchone()[0]
            novak = con.execute(
                "SELECT p5, rodina FROM jmena WHERE jmeno_lower='novák' AND typ='prijmeni' AND pohlavi='M'"
            ).fetchone()
            meta = dict(con.execute("SELECT klic, hodnota FROM meta").fetchall())
            con.close()

            self.assertEqual(csv_rows, db_rows)
            self.assertEqual(stats["celkem"], db_rows)
            self.assertGreater(db_rows, 15000)
            self.assertEqual(novak, ("Nováku", "Novákovi"))
            self.assertIn("CC BY 4.0", meta.get("zdroj_csu", ""))
            self.assertIn("CC0 1.0", meta.get("zdroj_wikidata", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)

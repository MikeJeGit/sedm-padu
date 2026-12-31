"""Testy k chybám nalezeným před první veřejnou verzí. Každý bez příslušné opravy spadne."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unicodedata
import unittest
from unittest import mock

from sedm_padu import exportuj_databazi, osloveni, sklonuj, sklonuj_pad, urci_pohlavi
from sedm_padu import cli, export, verze
from sedm_padu.data.slovnik import DEFAULT_CORPUS_CSV
from sedm_padu.pravidla import sklonuj_slovo

SRC = Path(__file__).resolve().parent.parent / "src"


def pady(jmeno: str) -> list[str]:
    r = sklonuj(jmeno)
    return [r.pady[i] for i in (2, 3, 5, 7)]


def dobry_den(jmeno: str) -> str:
    return osloveni(jmeno, styl="dobry_den").text


def spust(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(list(argv))
        except SystemExit as e:
            rc = int(e.code or 0)
    return rc, out.getvalue().strip(), err.getvalue().strip()


class TestPravidla(unittest.TestCase):
    def test_velka_pismena(self):
        self.assertEqual(pady("TOMÁŠ NĚMEC"), ["TOMÁŠE NĚMCE", "TOMÁŠOVI NĚMCOVI", "TOMÁŠI NĚMČE", "TOMÁŠEM NĚMCEM"])
        self.assertEqual(sklonuj("JANA NOVÁKOVÁ").pady[2], "JANY NOVÁKOVÉ")
        self.assertEqual(sklonuj("ZDENĚK HAVRÁNEK").rodina, "HAVRÁNKOVI")
        self.assertEqual(sklonuj("LUKÁŠ ŠVEC").pady[5], "LUKÁŠI ŠEVČE")
        self.assertEqual(sklonuj("EVA KRÁTKÁ-MALÁ").pady[4], "EVU KRÁTKOU-MALOU")

    def test_rozlozeny_unicode_z_macu(self):
        self.assertEqual(sklonuj(unicodedata.normalize("NFD", "Zdeněk Dvořák")).pady[5], "Zdeňku Dvořáku")
        self.assertEqual(sklonuj_slovo(unicodedata.normalize("NFD", "Dvořák"), "M").pady[5], "Dvořáku")

    def test_slovanska_pridavna_prijmeni(self):
        self.assertEqual(pady("Volodymyr Zelenskyj")[0], "Volodymyra Zelenského")
        self.assertEqual(pady("Fjodor Dostojevskij")[1], "Fjodorovi Dostojevskému")
        self.assertEqual(pady("Maxim Gorkij")[0], "Maxima Gorkého")
        self.assertEqual(sklonuj_slovo("Tolstoj", "M").pady[2], "Tolstého")
        self.assertEqual(sklonuj_slovo("Navalnyj", "M").pady[7], "Navalným")

    def test_polska_a_nemecky_psana(self):
        r = sklonuj_slovo("Lewandowski", "M")
        self.assertEqual((r.pady[2], r.pady[5], r.rodina), ("Lewandowského", "Lewandowski", "Lewandowští"))
        r = sklonuj_slovo("Vranitzky", "M")
        self.assertEqual((r.pady[2], r.pady[5]), ("Vranitzkého", "Vranitzky"))

    def test_slovenska_na_y(self):
        self.assertEqual(sklonuj_slovo("Čierny", "M").pady[2], "Čierného")
        self.assertEqual(sklonuj_slovo("Kodály", "M").pady[2], "Kodálye")

    def test_asijska_na_o(self):
        self.assertEqual(sklonuj_slovo("Dao", "M").pady[2], "Daoa")

    def test_domacka_na_ta_da(self):
        self.assertEqual([sklonuj(j).pady[2] for j in ("Tomáš Baťa", "Láďa", "Péťa")], ["Tomáše Bati", "Ládi", "Péti"])
        self.assertEqual(sklonuj_slovo("Borgia", "M").pady[2], "Borgii")

    def test_prijmeni_na_z(self):
        self.assertEqual(pady("Jan Kněz")[::2], ["Jana Kněze", "Jane Knězi"])
        self.assertEqual(sklonuj_slovo("Francouz", "M").pady[5], "Francouzi")
        # Pojistka: jednoslabičný Hus se podle vzoru muž neskloňuje
        self.assertEqual(pady("Jan Hus")[::2], ["Jana Husa", "Jane Huse"])

    def test_pohyblive_e(self):
        for jmeno, druhy in (("Kozel", "Kozla"), ("Orel", "Orla"), ("Buben", "Bubna"), ("Lev", "Lva"), ("Kůň", "Koně")):
            r = sklonuj_slovo(jmeno, "M", "prijmeni", True)
            self.assertEqual((r.pady[2], r.jistota), (druhy, "odhad"), jmeno)
            self.assertGreater(len(r.varianty[2]), 1, jmeno)
        for jmeno, druhy in (("Vlek", "Vleka"), ("Křek", "Křeka"), ("Člověk", "Člověka"), ("Smrek", "Smreka"), ("Vlček", "Vlčka"), ("Srnek", "Srnka")):
            self.assertEqual(sklonuj_slovo(jmeno, "M").pady[2], druhy)
        self.assertEqual(sklonuj_slovo("Derek", "M", "krestni", True).pady[5], "Dereku")
        self.assertEqual(sklonuj_slovo("Fogel", "M", "prijmeni", True).jistota, "odhad")

    def test_prijmeni_na_e(self):
        r = sklonuj_slovo("Hrabě", "M")
        self.assertEqual((r.pady[2], r.varianty[2], r.pady[5]), ("Hraběte", ["Hraběte", "Hrabě"], "Hrabě"))
        r = sklonuj_slovo("Purkyně", "M")
        self.assertEqual([r.pady[i] for i in (2, 3, 7)], ["Purkyně", "Purkyňovi", "Purkyněm"])
        self.assertIn("Purkyněho", r.varianty[2])
        self.assertEqual(sklonuj_slovo("Kaše", "M").pady[2], "Kaše")
        self.assertEqual(sklonuj_slovo("Nevole", "M").varianty[2][:2], ["Nevoleho", "Nevole"])
        self.assertEqual(sklonuj_slovo("Nietzsche", "M").pady[2], "Nietzscheho")
        for j in ("Hrabě", "Purkyně", "Kaše", "Nevole", "Nietzsche"):
            self.assertEqual((sklonuj_slovo(j, "M").pady[5], sklonuj_slovo(j, "M").jistota), (j, "odhad"))

    def test_rodina_u_pridavnych_na_i(self):
        self.assertEqual([sklonuj_slovo(j, "M").rodina for j in ("Hořejší", "Zimní")], ["Hořejší", "Zimní"])
        self.assertEqual(sklonuj_slovo("Dolejší", "F").rodina, "Dolejší")

    def test_zenska_krestni(self):
        self.assertEqual([sklonuj(j).pady[3] for j in ("Dáša", "Nataša")], ["Dáše", "Nataše"])
        self.assertEqual(sklonuj("Lucia").pady[2], "Lucie")
        self.assertEqual([sklonuj_slovo(j, "F", "krestni", True).pady[3] for j in ("Jessie", "Leonie")], ["Jessie", "Leonii"])
        self.assertNotIn("Luciy", sklonuj("Lucia").varianty[2])
        self.assertIn("Lucii", sklonuj("Lucia").varianty[4])
        for j, p3 in (("Ewa", "Ewě"), ("Martha", "Martě"), ("Natasha", "Natashe"), ("Moa", "Moi")):
            self.assertEqual(sklonuj_slovo(j, "F", "krestni").pady[3], p3)
        self.assertEqual(sklonuj_slovo("María", "F", "krestni").pady[2], "Maríi")

    def test_nejiste_vyslovnosti(self):
        self.assertEqual(sklonuj_slovo("Chirac", "M").jistota, "nevím")
        self.assertEqual(sklonuj_slovo("Jessica", "F", "krestni", True).jistota, "odhad")
        self.assertEqual(sklonuj_slovo("Schwarzenegger", "M", "prijmeni", True).jistota, "odhad")

    def test_nesklonna_prijmeni(self):
        for j in ("Šerých", "Jakubův", "Petrůj"):
            r = sklonuj_slovo(j, "M")
            self.assertEqual((r.pady[2], r.jistota), (j, "odhad"))


class TestCelaJmena(unittest.TestCase):
    def test_castice_se_nesklonuji(self):
        self.assertEqual(sklonuj("Ludwig van Beethoven").pady[2], "Ludwiga van Beethovena")
        self.assertEqual(sklonuj("Jan von Neumann").pady[5], "Jane von Neumanne")
        self.assertEqual(sklonuj("Jan Žižka z Trocnova").pady[3], "Janovi Žižkovi z Trocnova")

    def test_viceslovne_prijmeni(self):
        self.assertEqual(sklonuj("Jana", "Nováková Dvořáková").pady[2], "Jany Novákové Dvořákové")
        self.assertEqual(sklonuj("Jana Nováková Dvořáková").prijmeni, "Nováková Dvořáková")
        self.assertEqual(sklonuj("Charles", "de Gaulle").pady[1], "Charles de Gaulle")
        self.assertNotEqual(sklonuj("Charles", "de Gaulle").jistota, "nevím")

    def test_obracene_poradi(self):
        for j in ("Nováková Jana", "Novák Petr", "Novák, Jan"):
            self.assertEqual((sklonuj(j).jistota, dobry_den(j)), ("nevím", "Dobrý den"), j)
        self.assertEqual(urci_pohlavi("Nováková Jana").pohlavi, "F")

    def test_vietnamska_jmena(self):
        for j in ("Linh Nguyen", "Thi Lan Nguyen", "Tran Thi Linh", "Anh Tran", "Nikola Nguyen", "Nguyen Van Nam"):
            self.assertEqual((sklonuj(j).jistota, dobry_den(j)), ("nevím", "Dobrý den"), j)

    def test_nezname_cizi_jmeno_neni_muz(self):
        for j in ("Hillary Clinton", "Meryl Streep", "Taylor Swift", "Meryl Novák", "Hillary Svoboda", "Олена Novák", "J. Novák"):
            self.assertEqual((urci_pohlavi(j).pohlavi, dobry_den(j)), ("nejasne", "Dobrý den"), j)

    def test_pan_a_pani(self):
        self.assertEqual(dobry_den("pan Novák"), "Dobrý den, pane Nováku")
        self.assertEqual(dobry_den("paní Novák"), "Dobrý den, paní Novák")

    def test_rozpor_jmena_a_prijmeni(self):
        for j in ("Simona Novotný", "Petr Nováková"):
            self.assertEqual((urci_pohlavi(j).pohlavi, dobry_den(j)), ("nejasne", "Dobrý den"), j)
        self.assertEqual(dobry_den("Vlasta Burian"), "Dobrý den")

    def test_bez_diakritiky(self):
        self.assertEqual(dobry_den("Jana Novakova"), "Dobrý den, paní Novakova")
        self.assertEqual(dobry_den("Karel Novotny"), "Dobrý den, pane Novotny")
        self.assertEqual(sklonuj("Karel Novotny").jistota, "odhad")
        self.assertEqual(sklonuj("Zdenek Havranek").jistota, "odhad")
        for j in ("Stepan Kral", "Lukas Svec", "Ruzena Mala", "Katerina Cerna", "Eva Kratka"):
            self.assertEqual(dobry_den(j), "Dobrý den", j)

    def test_samotna_prijmeni(self):
        for j, osl in (("Svoboda", "pane Svobodo"), ("Dvořák", "pane Dvořáku")):
            r = sklonuj(j)
            self.assertEqual((r.jmeno, r.prijmeni, r.pohlavi), ("", j, "M"))
            self.assertEqual(osloveni(j, styl="pane_pani").text, osl)
            self.assertEqual(osloveni(j, styl="tykani").text, "Ahoj")
        self.assertEqual(urci_pohlavi("Krejčí").pohlavi, "nejasne")
        self.assertEqual(osloveni("Ing. Svoboda", styl="formalni_titul").text, "Vážený pane inženýre")

    def test_samostatna_ceska_jmena_maji_jedno_pohlavi(self):
        for j in ("Daniela", "Olga", "Radka", "Dana", "Jiřina", "Žaneta", "Stanislava", "Rita"):
            self.assertEqual(urci_pohlavi(j).pohlavi, "F", j)
        self.assertEqual(urci_pohlavi("Sebastian").pohlavi, "M")
        self.assertEqual(dobry_den("Olga Svoboda"), "Dobrý den, paní Svobodo")
        self.assertEqual(urci_pohlavi("", "Casanova").pohlavi, "M")
        self.assertEqual(dobry_den("Giacomo Casanova"), "Dobrý den")

    def test_nejmena(self):
        for j in ("Nezjištěno", "Neuvedeno"):
            self.assertEqual(sklonuj(j).jistota, "nevím")
        with DEFAULT_CORPUS_CSV.open(encoding="utf-8-sig", newline="") as f:
            self.assertNotIn("Nezjištěno", {r["jmeno"] for r in csv.DictReader(f)})


class TestJmenaSOpacnymPohlavimJinde(unittest.TestCase):
    def test_cizi_prijmeni_se_nehada(self):
        for jmeno in ("Andrea Bocelli", "Andrea Rossi", "Simone Inzaghi", "Simone de Beauvoir", "Karen Chačanov"):
            with self.subTest(jmeno):
                self.assertEqual(urci_pohlavi(jmeno).pohlavi, "nejasne")
                self.assertEqual(osloveni(jmeno, styl="dobry_den").text, "Dobrý den")

    def test_ceske_prijmeni_zustava(self):
        self.assertEqual(urci_pohlavi("Andrea Nováková").jistota, "jisté")
        for jmeno in ("Andrea Novák", "Andrea Krejčí", "Andrea Svoboda"):
            with self.subTest(jmeno):
                v = urci_pohlavi(jmeno)
                self.assertEqual((v.pohlavi, v.jistota), ("F", "odhad"))

    def test_marian_jurecka(self):
        self.assertEqual(osloveni("Marian Jurečka", styl="dobry_den").text, "Dobrý den, pane Jurečko")
        self.assertEqual(urci_pohlavi("Marian Jurečka").jistota, "jisté")

    def test_nezname_jmeno_s_muzskym_prijmenim_neni_zena(self):
        for jmeno in ("Akira Kurosawa", "Lance Novák", "Lance Armstrong", "Zoltara Láska"):
            with self.subTest(jmeno):
                self.assertEqual(osloveni(jmeno, styl="dobry_den").text, "Dobrý den")
        for jmeno in ("Olda Novák", "Zbyňa Novák", "Kosťa Novák"):
            with self.subTest(jmeno):
                self.assertEqual(osloveni(jmeno, styl="dobry_den").text, "Dobrý den, pane Nováku")
        self.assertEqual(urci_pohlavi("Agnieszka Radwańska").pohlavi, "F")
        self.assertEqual(urci_pohlavi("Zoltara Nováková").pohlavi, "F")

    def test_ukrajinska_zenska_jmena(self):
        for jmeno in ("Oksana Bajul", "Svitlana Kovalčuk", "Tetjana Bondar"):
            with self.subTest(jmeno):
                self.assertEqual((urci_pohlavi(jmeno).pohlavi, urci_pohlavi(jmeno).jistota), ("F", "jisté"))

    def test_vietnamske_bao_a_hai_se_nehada(self):
        for jmeno in ("Bao Tran", "Hai Nguyen"):
            with self.subTest(jmeno):
                self.assertEqual(osloveni(jmeno, styl="dobry_den").text, "Dobrý den")

    def test_polske_l_neni_jiste(self):
        self.assertEqual(sklonuj("Michał Zieliński").jistota, "odhad")

    def test_grace_je_nesklonna(self):
        for jmeno in ("Grace", "Joyce", "Florence"):
            with self.subTest(jmeno):
                self.assertEqual({sklonuj_pad(jmeno, pad=p, pohlavi="F") for p in range(1, 8)}, {jmeno})
        self.assertEqual(sklonuj_pad("Alice", pad=3, pohlavi="F"), "Alici")

    def test_junior_bez_carky(self):
        self.assertEqual(sklonuj_pad("Jan Novák jr.", pad=2), "Jana Nováka jr.")

    def test_muzska_jmena_na_a_nejsou_zeny(self):
        for jmeno in ("Luca Toni", "Siniša Mihajlović", "Sascha Lobo", "Ezra Pound", "Luca Novák", "Vanja Novák"):
            with self.subTest(jmeno):
                self.assertNotEqual(urci_pohlavi(jmeno).pohlavi, "F")
                self.assertNotIn("paní", osloveni(jmeno, styl="dobry_den").text)
        self.assertEqual(urci_pohlavi("Luca Novák").pohlavi, "M")


class TestTituly(unittest.TestCase):
    def test_carka_pred_ml(self):
        self.assertEqual(sklonuj("Jan Novák ml.").pady[2], "Jana Nováka ml.")
        self.assertEqual(sklonuj("Jan Novák ml., CSc.").pady[5], "Jane Nováku ml., CSc.")

    def test_volny_zapis(self):
        for vstup, cekam in (
            ("Ing.Petr Novák", "Ing. Petra Nováka"),
            ("Ing Petr Novák", "Ing. Petra Nováka"),
            ("Petr Novák PhD", "Petra Nováka, Ph.D."),
            ("Petr Novák, Ph. D.", "Petra Nováka, Ph.D."),
            ("gen. Petr Pavel", "gen. Petra Pavla"),
            ("pplk. Jan Novák", "pplk. Jana Nováka"),
            ("plk. gšt. Jan Novák", "plk. gšt. Jana Nováka"),
        ):
            self.assertEqual(sklonuj(vstup).pady[2], cekam)
            self.assertEqual(sklonuj(vstup).jistota, "jisté", vstup)

    def test_pomlcka_misto_spojovniku(self):
        for znak in (" - ", "\u2013", " \u2014 "):
            self.assertEqual(sklonuj(f"Jan Novák{znak}Dvořák").pady[2], "Jana Nováka-Dvořáka")

    def test_dlouhy_vstup_nezdrzuje(self):
        zacatek = time.perf_counter()
        r = sklonuj("Petr Novák, " + "Ph.D., " * 10000)
        self.assertEqual(r.jistota, "nevím")
        self.assertEqual(urci_pohlavi("Ph.D. " * 10000).pohlavi, "nejasne")
        self.assertLess(time.perf_counter() - zacatek, 1.0)


class TestOsloveniAParametry(unittest.TestCase):
    def test_jistota_pohlavi_se_pocita(self):
        o = osloveni("Ing. Svoboda", styl="formalni_titul", min_jistota="jisté")
        self.assertEqual((o.text, o.pouzita_nahrada), ("Dobrý den", True))
        self.assertEqual(osloveni("Nikola Novák", styl="tykani", min_jistota="jisté").text, "Ahoj")

    def test_spatne_parametry(self):
        with self.assertRaises(ValueError):
            osloveni("Petr", styl="neexistuje")
        with self.assertRaises(ValueError):
            osloveni("Petr", min_jistota="spatne")
        with self.assertRaises(TypeError):
            sklonuj(123)
        with self.assertRaises(ValueError):
            sklonuj_pad("Petr Novák", True)

    def test_prazdny_pozdrav(self):
        self.assertEqual(osloveni("Jan Novák", styl="dobry_den", pozdrav="").text, "pane Nováku")


MALY_KORPUS = (
    "jmeno,typ,pohlavi,obourodne,zdroj,cetnost_csu,poradi_csu,cetnost_wd\n"
    "Novák,prijmeni,M,0,test,0,,1\n=1+1,prijmeni,M,0,test,0,,1\n"
)


class TestExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s = Path(tmp.name)
        self.korpus = self.s / "korpus.csv"
        self.korpus.write_text(MALY_KORPUS, encoding="utf-8")

    def _databaze(self, cesta: Path) -> None:
        con = sqlite3.connect(cesta)
        con.execute("CREATE TABLE zakaznici (id INT)")
        con.commit()
        con.close()

    def _tabulky(self, cesta: Path) -> set[str]:
        con = sqlite3.connect(cesta)
        try:
            return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            con.close()

    def test_bez_prepsat_existujici_soubor_zustane(self):
        db, tab = self.s / "moje.sqlite", self.s / "moje.csv"
        self._databaze(db)
        tab.write_text("moje data", encoding="utf-8")
        for argy in ({"sqlite_cesta": db}, {"csv_cesta": tab}):
            with self.assertRaises(FileExistsError):
                exportuj_databazi(korpus_cesta=self.korpus, **argy)
        rc, _, err = spust("export", "--csv", str(self.s / "nova.csv"), "--sqlite", str(db))
        self.assertEqual(rc, 1)
        self.assertIn("--prepsat", err)
        self.assertEqual(self._tabulky(db), {"zakaznici"})
        self.assertEqual(tab.read_text(encoding="utf-8"), "moje data")
        self.assertFalse((self.s / "nova.csv").exists())

    def test_s_prepsat_se_vymeni(self):
        db = self.s / "moje.sqlite"
        self._databaze(db)
        exportuj_databazi(sqlite_cesta=db, korpus_cesta=self.korpus, prepsat=True)
        self.assertIn("jmena", self._tabulky(db))

    def test_pad_uprostred_nesmaze_stary(self):
        db, tab = self.s / "moje.sqlite", self.s / "moje.csv"
        self._databaze(db)
        tab.write_text("moje data", encoding="utf-8")
        with mock.patch.object(export, "_zapis_sqlite", side_effect=sqlite3.OperationalError("plný disk")):
            with self.assertRaises(sqlite3.OperationalError):
                exportuj_databazi(tab, db, korpus_cesta=self.korpus, prepsat=True)
        self.assertEqual(self._tabulky(db), {"zakaznici"})
        self.assertEqual(tab.read_text(encoding="utf-8"), "moje data")
        self.assertEqual({p.name for p in self.s.iterdir()}, {"korpus.csv", "moje.csv", "moje.sqlite"})

    def test_stejna_cesta_a_slozka(self):
        with self.assertRaises(ValueError):
            exportuj_databazi(self.s / "x", self.s / "x", korpus_cesta=self.korpus)
        with self.assertRaises(ValueError):
            exportuj_databazi(self.korpus, korpus_cesta=self.korpus, prepsat=True)
        rc, _, err = spust("export", "--sqlite", str(self.s))
        self.assertEqual(rc, 1)
        self.assertIn("složka", err)

    def test_otevrena_databaze_se_neprepise(self):
        db = self.s / "moje.sqlite"
        self._databaze(db)
        Path(f"{db}-wal").write_bytes(b"x")
        with self.assertRaises(OSError):
            exportuj_databazi(sqlite_cesta=db, korpus_cesta=self.korpus, prepsat=True)
        self.assertEqual(self._tabulky(db), {"zakaznici"})

    def test_csv_pro_excel(self):
        tab = self.s / "ven.csv"
        exportuj_databazi(tab, korpus_cesta=self.korpus)
        self.assertTrue(tab.read_bytes().startswith(b"\xef\xbb\xbf"))
        with tab.open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual([r["jmeno"] for r in csv.DictReader(f)], ["Novák", "'=1+1"])

    @unittest.skipIf(os.name == "nt", "práva a odkazy souborů se na Windows chovají jinak")
    def test_prava_a_odkaz_zustanou(self):
        cil, odkaz = self.s / "cil.csv", self.s / "odkaz.csv"
        cil.write_text("x", encoding="utf-8")
        cil.chmod(0o600)
        odkaz.symlink_to(cil)
        exportuj_databazi(odkaz, korpus_cesta=self.korpus, prepsat=True)
        self.assertTrue(odkaz.is_symlink())
        self.assertEqual(cil.stat().st_mode & 0o777, 0o600)
        self.assertIn("Novák", cil.read_text(encoding="utf-8-sig"))


class TestExportObojiNeboNic(unittest.TestCase):
    def _spadni_pri_druhe_vymene(self, slozka: Path) -> None:
        puvodni, volani = os.replace, []

        def nahrad(odkud, kam):
            volani.append(kam)
            if len(volani) == 2:
                raise OSError("výpadek při druhé výměně")
            puvodni(odkud, kam)

        with mock.patch.object(export.os, "replace", nahrad), self.assertRaises(OSError):
            exportuj_databazi(slozka / "a.csv", slozka / "b.sqlite", prepsat=True)

    def test_stare_soubory_zustanou_oba(self):
        with tempfile.TemporaryDirectory() as d:
            slozka = Path(d)
            (slozka / "a.csv").write_text("STARE CSV")
            (slozka / "b.sqlite").write_text("STARE SQL")
            self._spadni_pri_druhe_vymene(slozka)
            self.assertEqual((slozka / "a.csv").read_text(), "STARE CSV")
            self.assertEqual((slozka / "b.sqlite").read_text(), "STARE SQL")
            self.assertEqual(sorted(p.name for p in slozka.iterdir()), ["a.csv", "b.sqlite"])

    def test_novy_soubor_nezbyde_napul(self):
        with tempfile.TemporaryDirectory() as d:
            self._spadni_pri_druhe_vymene(Path(d))
            self.assertEqual(list(Path(d).iterdir()), [])


class TestPrikazovaRadka(unittest.TestCase):
    def test_version_a_prazdne_jmeno(self):
        self.assertEqual(spust("--version")[:2], (0, f"sedm-padu {cli.__version__}"))
        self.assertEqual(spust("sklonuj", "")[0], 2)

    def test_roura_bez_cestiny(self):
        env = dict(os.environ, PYTHONPATH=str(SRC), PYTHONIOENCODING="ascii")
        r = subprocess.run([sys.executable, "-m", "sedm_padu", "sklonuj", "Jiří Dvořák", "--pad", "5"], env=env, capture_output=True)
        self.assertEqual((r.returncode, r.stdout.decode("utf-8").strip()), (0, "Jiří Dvořáku"))


class TestVerze(unittest.TestCase):
    ZNAME = {"checked_at": 1.0, "etag": '"a"', "latest_version": "9.0.0",
             "url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v9.0.0"}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s = Path(tmp.name)
        self.cache = self.s / "kontrola.json"

    def test_vypadek_site(self):
        self.cache.write_text(json.dumps(self.ZNAME), encoding="utf-8")
        chyby: list[str] = []
        v = verze.zkontroluj_verzi("0.1.0", api_url="http://127.0.0.1:9/", timeout=0.5, cache_cesta=self.cache, pri_chybe=chyby.append)
        self.assertEqual(v.nova if v else None, "9.0.0")
        self.assertEqual(len(chyby), 1)
        self.assertEqual(json.loads(self.cache.read_text(encoding="utf-8")), self.ZNAME)

    def test_prikaz_prizna_neuspech(self):
        with mock.patch.object(verze, "API_URL", "http://127.0.0.1:9/"), mock.patch.dict(
            os.environ, {"XDG_CACHE_HOME": str(self.s), "XDG_CONFIG_HOME": str(self.s), "KONTROLA_VERZE": "1"}
        ):
            rc, out, err = spust("zkontroluj-verzi")
        self.assertEqual((rc, out), (1, ""))
        self.assertIn("nepovedla", err)

    def test_docasny_soubor_nejde_podstrcit(self):
        cizi = self.s / "cizi.txt"
        cizi.write_text("cizí", encoding="utf-8")
        (self.s / "kontrola.json.tmp").symlink_to(cizi)
        verze._uloz_cache(self.cache, {"checked_at": 1.0})
        self.assertEqual(cizi.read_text(encoding="utf-8"), "cizí")
        self.assertTrue(self.cache.exists())

    def test_jen_https(self):
        for url in ("file:///etc/hosts", "http://example.com/"):
            with self.assertRaises(ValueError):
                verze.zkontroluj_verzi("0.1.0", api_url=url, cache_cesta=self.cache)

    def test_relativni_xdg_se_ignoruje(self):
        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": "rel", "XDG_CONFIG_HOME": "rel"}):
            self.assertTrue(verze.vychozi_cache_cesta().is_absolute())
            self.assertTrue(verze.vychozi_config_cesta().is_absolute())


if __name__ == "__main__":
    unittest.main()

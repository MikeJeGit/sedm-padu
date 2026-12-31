from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import pathlib
import unittest

from sedm_padu import VysledekOsloveni, osloveni, sklonuj, urci_pohlavi
from sedm_padu.cli import main as cli_main

VYJIMKY_CESTA = (
    pathlib.Path(__file__).resolve().parent.parent
    / "src"
    / "sedm_padu"
    / "data"
    / "vyjimky.json"
)


class RegreseSklonovani(unittest.TestCase):
    def test_vysledek_osloveni_nema_rozbitou_metodu_pad(self):
        vysledek = osloveni("Nikola", styl="tykani")
        self.assertIsInstance(vysledek, VysledekOsloveni)
        self.assertFalse(hasattr(vysledek, "pad"))

    def test_vyjimky_nemaji_duplicitni_tituly(self):
        data = json.loads(VYJIMKY_CESTA.read_text(encoding="utf-8"))
        for klic in ("tituly_pred", "tituly_za"):
            seznam = data[klic]
            self.assertEqual(len(seznam), len(set(seznam)), f"Duplicita v {klic}")

    def test_samotne_prijmeni_jednim_slovem(self):
        res = sklonuj("Nováková")
        self.assertEqual((res.jmeno, res.prijmeni, res.pohlavi), ("", "Nováková", "F"))
        self.assertEqual(res.pady[2], "Novákové")
        self.assertEqual(res.pady[7], "Novákovou")
        self.assertEqual(res.rodina, "Novákovi")
        self.assertEqual(res.jistota, "jisté")

        self.assertEqual(sklonuj("Tichá").pady[4], "Tichou")
        self.assertEqual(sklonuj("Novotný").pady[3], "Novotnému")
        self.assertEqual(sklonuj("Novotný").rodina, "Novotní")
        self.assertEqual(sklonuj("Ing. Nováková").pady[2], "Ing. Novákové")

        self.assertEqual(urci_pohlavi("Nováková").pohlavi, "F")
        self.assertEqual(urci_pohlavi("Novotný").pohlavi, "M")
        self.assertEqual(osloveni("Nováková", styl="formalni").text, "Vážená paní Nováková")
        self.assertEqual(osloveni("Nováková", styl="tykani").text, "Ahoj")

        # Křestní jména zadaná jedním slovem zůstávají křestními jmény
        self.assertEqual((sklonuj("Jana").jmeno, sklonuj("Jana").prijmeni), ("Jana", ""))
        self.assertEqual(sklonuj("Jiří").pady[2], "Jiřího")
        self.assertEqual(osloveni("Petr", styl="tykani").text, "Ahoj Petře")

        buf = io.StringIO()
        with redirect_stdout(buf):
            kod = cli_main(["sklonuj", "Nováková", "--pad", "3"])
        self.assertEqual((kod, buf.getvalue().strip()), (0, "Novákové"))


if __name__ == "__main__":
    unittest.main()

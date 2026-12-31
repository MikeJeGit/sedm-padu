from __future__ import annotations

import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from sedm_padu import cli, osloveni, sklonuj, urci_pohlavi, verze


class _FalesnyGitHub:
    def __init__(self) -> None:
        self.pozadavky: list[dict[str, str]] = []
        self.odpoved: tuple[int, dict[str, str], bytes] = (404, {}, b'{"message":"Not Found"}')
        self.zpozdeni = 0.0
        self.etag_k_shode: str | None = None
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                hlavicky = {k.lower(): v for k, v in self.headers.items()}
                parent.pozadavky.append({"path": self.path, **hlavicky})
                if parent.zpozdeni > 0:
                    time.sleep(parent.zpozdeni)
                if parent.etag_k_shode and hlavicky.get("if-none-match") == parent.etag_k_shode:
                    self.send_response(304)
                    self.send_header("ETag", parent.etag_k_shode)
                    self.end_headers()
                    return
                kod, hdr, telo = parent.odpoved
                self.send_response(kod)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(telo)))
                for k, v in hdr.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(telo)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_port}/repos/MikeJeGit/sedm-padu/releases/latest"

    def nastav_json(self, data: dict, *, kod: int = 200, etag: str | None = None, extra: dict | None = None) -> None:
        hdr = dict(extra or {})
        if etag:
            hdr["ETag"] = etag
        self.odpoved = (kod, hdr, json.dumps(data).encode("utf-8"))

    def zavri(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


class TestKontrolaVerze(unittest.TestCase):
    def setUp(self) -> None:
        self.gh = _FalesnyGitHub()
        self.slozka = tempfile.TemporaryDirectory()
        self.cache = pathlib.Path(self.slozka.name) / "cache.json"
        self.config = pathlib.Path(self.slozka.name) / "config.json"

    def tearDown(self) -> None:
        self.gh.zavri()
        self.slozka.cleanup()

    def test_import_a_volani_knihovny_nikdy_nejdou_na_sit(self) -> None:
        koren_src = str(pathlib.Path(__file__).resolve().parent.parent / "src")
        kod = (
            "import socket, sys\n"
            "def _zakaz(*a, **kw): raise AssertionError('sit zakazana')\n"
            "socket.create_connection = _zakaz\n"
            "import sedm_padu\n"
            "assert 'sedm_padu.verze' not in sys.modules\n"
            "assert sedm_padu.sklonuj_pad('Petr Novák', 5) == 'Petře Nováku'\n"
            "assert sedm_padu.osloveni('Jana', 'Nováková').text\n"
            "assert sedm_padu.urci_pohlavi('Jana', 'Nováková').pohlavi == 'F'\n"
        )
        env = dict(os.environ, PYTHONPATH=koren_src, KONTROLA_VERZE="1")
        res = subprocess.run([sys.executable, "-c", kod], env=env, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
        # Přímé volání v procesu také bez sítě
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("sit zakazana")):
            self.assertEqual(sklonuj("Petr Novák").pady[5], "Petře Nováku")
            self.assertTrue(osloveni("Petr", "Novák").text)
            self.assertEqual(urci_pohlavi("Petr", "Novák").pohlavi, "M")

    def test_novejsi_verze_a_ciselne_porovnani(self) -> None:
        self.gh.nastav_json(
            {
                "tag_name": "v0.2.0",
                "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0",
                "draft": False,
                "prerelease": False,
            },
            etag='"tag-020"',
        )
        v = verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config)
        self.assertIsNotNone(v)
        assert v is not None
        self.assertIn("Vyšla nová verze 0.2.0 (máte 0.1.0)", v.zprava())
        self.assertIn("https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0", v.zprava())
        self.assertEqual(self.gh.pozadavky[0]["user-agent"], "sedm-padu/0.1.0")
        self.assertNotIn("authorization", self.gh.pozadavky[0])

        self.gh.nastav_json(
            {
                "tag_name": "0.10.0",
                "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.10.0",
                "draft": False,
                "prerelease": False,
            }
        )
        v10 = verze.zkontroluj_verzi("0.9.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, vynutit=True)
        self.assertIsNotNone(v10)
        assert v10 is not None
        self.assertEqual(v10.nova, "0.10.0")

    def test_stejna_starsi_a_predbezna(self) -> None:
        self.gh.nastav_json(
            {
                "tag_name": "v0.1.0",
                "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.1.0",
            }
        )
        self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config))
        self.assertIsNone(verze.zkontroluj_verzi("0.2.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, vynutit=True))

        for payload in (
            {"tag_name": "v0.2.0", "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0", "prerelease": True},
            {"tag_name": "v0.2.0", "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0", "draft": True},
            {"tag_name": "v0.2.0-beta.1", "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0-beta.1"},
        ):
            self.gh.nastav_json(payload)
            self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, vynutit=True))

    def test_404_limit_pomala_a_podvrzeny_odkaz(self) -> None:
        self.gh.nastav_json({"message": "Not Found"}, kod=404)
        self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config))

        self.gh.nastav_json({"message": "rate limit"}, kod=403, extra={"X-RateLimit-Remaining": "0"})
        self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, vynutit=True))

        self.gh.nastav_json(
            {
                "tag_name": "v0.2.0",
                "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0",
            }
        )
        self.gh.zpozdeni = 0.6
        t0 = time.monotonic()
        self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, timeout=0.15, cache_cesta=self.cache, config_cesta=self.config, vynutit=True))
        self.assertLess(time.monotonic() - t0, 0.5)
        self.gh.zpozdeni = 0.0

        for spatny in (
            "https://evil.example/sedm-padu/releases/tag/v0.2.0",
            "https://github.com/cizi/sedm-padu/releases/tag/v0.2.0",
            "https://github.com/MikeJeGit/sedm-padu/releases/../../evil",
            "javascript:alert(1)",
        ):
            self.gh.nastav_json({"tag_name": "v0.2.0", "html_url": spatny})
            self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, vynutit=True))

    def test_vypnuto_a_cache_24h_s_etag(self) -> None:
        self.gh.nastav_json(
            {
                "tag_name": "v0.2.0",
                "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0",
            },
            etag='"sj-1"',
        )
        with mock.patch.dict(os.environ, {"KONTROLA_VERZE": "0"}):
            self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config))
        self.assertEqual(len(self.gh.pozadavky), 0)

        self.config.write_text(json.dumps({"kontrola_verze": False}), encoding="utf-8")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("KONTROLA_VERZE", None)
            self.assertIsNone(verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config))
        self.assertEqual(len(self.gh.pozadavky), 0)
        self.config.unlink()

        hodiny = [1_700_000_000.0]
        v1 = verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, casovac=lambda: hodiny[0])
        self.assertIsNotNone(v1)
        hodiny[0] += 3600
        v2 = verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, casovac=lambda: hodiny[0])
        self.assertEqual(v2, v1)
        self.assertEqual(len(self.gh.pozadavky), 1)

        hodiny[0] += 86401
        self.gh.etag_k_shode = '"sj-1"'
        v3 = verze.zkontroluj_verzi("0.1.0", api_url=self.gh.url, cache_cesta=self.cache, config_cesta=self.config, casovac=lambda: hodiny[0])
        self.assertEqual(v3, v1)
        self.assertEqual(len(self.gh.pozadavky), 2)
        self.assertEqual(self.gh.pozadavky[1].get("if-none-match"), '"sj-1"')

    def test_cli_prikaz_a_volitelna_pripominka(self) -> None:
        self.gh.nastav_json(
            {
                "tag_name": "v0.2.0",
                "html_url": "https://github.com/MikeJeGit/sedm-padu/releases/tag/v0.2.0",
            }
        )
        # Běžný příkaz CLI ve výchozím stavu nejde na síť
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(verze, "API_URL", self.gh.url), mock.patch.dict(
            os.environ, {"XDG_CACHE_HOME": self.slozka.name, "XDG_CONFIG_HOME": self.slozka.name}
        ), redirect_stdout(out), redirect_stderr(err):
            os.environ.pop("KONTROLA_VERZE", None)
            rc = cli.main(["sklonuj", "Petr Novák", "--pad", "5"])
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue().strip(), "Petře Nováku")
        self.assertEqual(err.getvalue(), "")
        self.assertEqual(len(self.gh.pozadavky), 0)

        # Samostatný příkaz zkontroluj-verzi vypíše upozornění
        out = io.StringIO()
        with mock.patch.object(verze, "API_URL", self.gh.url), mock.patch.dict(
            os.environ, {"XDG_CACHE_HOME": self.slozka.name, "XDG_CONFIG_HOME": self.slozka.name}
        ), redirect_stdout(out):
            os.environ.pop("KONTROLA_VERZE", None)
            rc = cli.main(["zkontroluj-verzi"])
        self.assertEqual(rc, 0)
        self.assertIn("Vyšla nová verze 0.2.0 (máte 0.1.0)", out.getvalue())
        self.assertEqual(len(self.gh.pozadavky), 1)

        # Se zapnutou připomínkou (KONTROLA_VERZE=1) jde upozornění do stderr (z cache bez dalšího dotazu)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(verze, "API_URL", self.gh.url), mock.patch.dict(
            os.environ, {"KONTROLA_VERZE": "1", "XDG_CACHE_HOME": self.slozka.name, "XDG_CONFIG_HOME": self.slozka.name}
        ), redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["sklonuj", "Petr Novák", "--pad", "5"])
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue().strip(), "Petře Nováku")
        self.assertIn("Vyšla nová verze 0.2.0 (máte 0.1.0)", err.getvalue())
        self.assertEqual(len(self.gh.pozadavky), 1)

    def test_cli_prikaz_bez_novejsi_verze_neco_vypise(self) -> None:
        # Výchozí odpověď falešného GitHubu je 404 (žádné vydání)
        prostredi = {"XDG_CACHE_HOME": self.slozka.name, "XDG_CONFIG_HOME": self.slozka.name}
        out = io.StringIO()
        with mock.patch.object(verze, "API_URL", self.gh.url), mock.patch.dict(os.environ, prostredi), redirect_stdout(out):
            os.environ.pop("KONTROLA_VERZE", None)
            rc = cli.main(["zkontroluj-verzi"])
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue().strip(), f"Novější verze nenalezena (máte {cli.__version__}).")
        self.assertEqual(len(self.gh.pozadavky), 1)

        # Vypnutá kontrola se neptá sítě a řekne to
        out = io.StringIO()
        with mock.patch.object(verze, "API_URL", self.gh.url), mock.patch.dict(
            os.environ, {**prostredi, "KONTROLA_VERZE": "0"}
        ), redirect_stdout(out):
            rc = cli.main(["zkontroluj-verzi"])
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue().strip(), "Kontrola verze je vypnutá.")
        self.assertEqual(len(self.gh.pozadavky), 1)


if __name__ == "__main__":
    unittest.main()

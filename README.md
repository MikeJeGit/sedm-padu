![sedm pádů: vážený pane Cimbále. České jméno ve všech sedmi pádech i v oslovení.](docs/hlavicka.png)

# Skloňování jmen (sedm-padu)

<!-- HVEZDY odznak cs sedm-padu -->
<!-- /HVEZDY -->

**Otevřená alternativa ke službě sklonovani-jmen.cz: běží u vás bez internetu, zdarma bez denního limitu a umí i tvar pro celou rodinu.**

Dá české jméno do všech sedmi pádů a udělá z něj oslovení. Když si knihovna není jistá, řekne to.

[Česky](#příběh) | [English](#english)

## Příběh

**Co mě sralo.** Rozbitý pád v oslovení. „Vážený pane Novák“ a člověk hned pozná, že mu píše stroj. Většina otevřených knihoven, které jsem našel, umí jen 5. pád, nebo má slovník jen pro nekomerční použití.

**Co jsem s tím udělal.** Napsal jsem knihovnu na všech sedm pádů, i s tituly a tvarem pro celou rodinu.

**Co z toho máte vy.** „Vážený pane Nováku.“ A když nejde poznat, jestli je Nikola muž, nebo žena, dostanete radši „Dobrý den“ než nesmysl.

![V terminálu se zadá jméno Zdeněk Havránek, příkaz vypíše všech sedm pádů a druhý příkaz oslovení „Dobrý den, pane Havránku“.](docs/ukazka.gif)

## Spuštění na Macu, když neprogramujete

1. Nahoře na stránce klikněte na zelené **Code**, pak **Download ZIP**, a stažený soubor rozbalte.
2. Otevřete Terminál (najdete ho přes Spotlight) a napište `sh` a mezeru.
3. Do okna přetáhněte soubor `vysklonuj.sh` z rozbalené složky a stiskněte Enter. Pak už jen píšete jména.

Ke každému jménu uvidíte sedm pádů, tvar pro rodinu a oslovení. Nic dalšího se nestahuje a jména zůstanou ve vašem počítači. Když v Macu chybí Python, skript napíše, odkud ho stáhnout.

## Co umí

- **Všech sedm pádů** pro křestní jména, příjmení i celá jména s tituly a hodnostmi (`doc. Ing. Petr Novák, Ph.D.`). Zvládne dvojitá příjmení, JMÉNA VELKÝMI PÍSMENY i `Ludwig van Beethoven`.
- **Tvar pro rodinu:** `Novákovi`, `Kopečtí`, `Krátcí-Malí`.
- **Pohlaví** (`M`, `F`, `nejasne`). U jmen jako `Nikola`, `Saša` nebo `Vlasta` rozhodne až příjmení.
- **Oslovení** v pěti stylech, od `Ahoj Petře` po `Vážený pane doktore`.
- **Jistota** u každého výsledku: `jisté`, `odhad`, `nevím`. Při „nevím“ přijde místo jména neutrální pozdrav.

Uvnitř je 20 155 jmen a příjmení z otevřených dat Českého statistického úřadu a Wikidat. Jména, která tam nejsou, se skloňují podle pravidel. U cizího křestního jména je k tomu potřeba zadat pohlaví.

## Srovnání se službou sklonovani-jmen.cz

| | sedm-padu | sklonovani-jmen.cz |
|---|---|---|
| Navíc u nás | Tvar pro celou rodinu (`Novákovi`) a u každého výsledku míra jistoty | V [dokumentaci](https://www.sklonovani-jmen.cz/dokumentace) jsem je nenašel |
| Navíc u nás | Otevřený kód (MIT), běží bez internetu, jména neopustí váš počítač, zdarma bez denního limitu | Webová služba, [osobní údaje podle svého webu neukládá](https://www.sklonovani-jmen.cz/). Přes API je podle [dokumentace](https://www.sklonovani-jmen.cz/dokumentace) malý denní kredit zdarma, další kredit se kupuje [od 499 Kč za 3 300 zpracování](https://www.sklonovani-jmen.cz/cenik), ve velkém vyjde jedno na 0,03 Kč |
| Stejné | Všech sedm pádů, tituly, určení pohlaví, oslovení, nepřechýlená příjmení | [Totéž](https://www.sklonovani-jmen.cz/dokumentace) |
| Tady zatím zaostáváme | Čeká jméno zapsané správně a v pořadí jméno, příjmení. Názvy firem nepozná | [Poradí si](https://www.sklonovani-jmen.cz/co-sklonovani-umi) s překlepy, rozbitým kódováním, názvy firem i ukrajinskou cyrilicí |
| Tady zatím zaostáváme | Potřebujete Python | Jde zkusit [rovnou na webu](https://www.sklonovani-jmen.cz/) a přes API volat z jakéhokoli jazyka, umí i [přivlastňovací tvary](https://www.sklonovani-jmen.cz/dokumentace) (`Novákův`) |

Kde zaostáváme, to se dá změnit: kód je tady na GitHubu. Napište do [Issues](https://github.com/MikeJeGit/sedm-padu/issues), nebo rovnou pošlete úpravu.

Údaje o službě jsou z jejího webu, ověřené 24. 12. 2026, ceník 25. 12. 2026. Přesnost jsem proti sobě neměřil.

## Rychlý start

Potřebujete Python 3.10 nebo novější (`python3 --version`), jiné knihovny ne.

```bash
git clone https://github.com/MikeJeGit/sedm-padu.git && cd sedm-padu
python3 -m venv .venv && .venv/bin/pip install .
.venv/bin/sedm-padu sklonuj "doc. Ing. Petr Novák, Ph.D."
```

```text
1. pád: doc. Ing. Petr Novák, Ph.D.
2. pád: doc. Ing. Petra Nováka, Ph.D.
3. pád: doc. Ing. Petrovi Novákovi, Ph.D.
4. pád: doc. Ing. Petra Nováka, Ph.D.
5. pád: doc. Ing. Petře Nováku, Ph.D.
6. pád: doc. Ing. Petrovi Novákovi, Ph.D.
7. pád: doc. Ing. Petrem Novákem, Ph.D.
Rodina: Novákovi
Pohlaví: M (jisté)
Jistota: jisté (všechny části ověřeny s jistotou)
```

Na PyPI knihovna není, instalujte ji z GitHubu.

### V terminálu

```bash
.venv/bin/sedm-padu sklonuj "Petr Novák" --pad 5                               # Petře Nováku
.venv/bin/sedm-padu osloveni "Petr Novák"                                      # Dobrý den, pane Nováku
.venv/bin/sedm-padu osloveni "Mgr. Jana Nováková" --styl formalni_titul        # Vážená paní magistro
.venv/bin/sedm-padu pohlavi "Nikola Nováková" --json
.venv/bin/sedm-padu export --csv jmena.csv --sqlite jmena.sqlite               # celá tabulka jmen ve všech pádech
```

Soubor, který už existuje, export nepřepíše, dokud nepřidáte `--prepsat`.

### Z Pythonu

```python
from sedm_padu import osloveni, sklonuj, sklonuj_pad, urci_pohlavi

sklonuj_pad("Petr Novák", 5)                         # "Petře Nováku"

res = sklonuj("doc. Ing. Petr Novák, Ph.D.")
res.pady[2]                                          # "doc. Ing. Petra Nováka, Ph.D."
res.rodina                                           # "Novákovi"
res.jistota                                          # "jisté"

osloveni("Petr", "Novák", styl="tykani").text        # "Ahoj Petře"
osloveni("Mgr. Petr Novák, Ph.D.", styl="formalni_titul").text  # "Vážený pane doktore"
osloveni("Nikola", styl="tykani").text               # "Ahoj"

urci_pohlavi("Jana", "Novák").pohlavi                # "F"
urci_pohlavi("Nikola").pohlavi                       # "nejasne"
```

Když chcete jen jisté tvary, přidejte `min_jistota="jisté"`. Všechny spisovné dublety, které knihovna zná, jsou v `res.varianty`.

## Naměřená úspěšnost

Měřeno 31. 12. 2026. Tvary v sadách jsou podle Internetové jazykové příručky a sady jsou ve složce `tests`.

| Sada | Jmen | 5. pád správně | Všech sedm pádů správně |
|---|---|---|---|
| Jména, na která jsem pravidla neladil, první měření (`sada-3.csv`) | 182 | 181 | 178 |
| Totéž po opravě nalezených chyb | 182 | 182 | 180 |
| Druhá sada, pravidla jsem podle ní ladil (`sada-2.csv`) | 268 | 268 | 268 |
| Zlatá sada, pravidla jsem podle ní ladil (`zlata-sada.csv`) | 494 | 494 | 494 |

Nejvíc říká první řádek. Tvarů s jistotou `jisté` bylo při tom prvním měření 145 a všechny seděly. Chybné byly Čierny, Dao, Le a Thai: první dvě knihovna označila jako odhad, u zbylých dvou řekla „nevím“. V sadách jsou samotná jména se zadaným pohlavím. Celá jména z ostrého adresáře dopadnou hůř, když v nich chybí háčky, je prohozené pořadí nebo jde o cizince.

## Než to pustíte na velkou rozesílku

- **Pořadí jméno, příjmení.** Když přijde `Novák Petr` nebo `Novák, Petr`, knihovna to většinou pozná a vrátí „nevím“.
- **Háčky a čárky.** Bez nich je tvar jen odhad. U `Mala` nebo `Cerna` se místo oslovení vrátí „Dobrý den“.
- **Zvyk v rodině.** U příjmení jako `Kozel`, `Lev`, `Hrabě` nebo `Purkyně` jsou správně dvě možnosti. Dostanete obvyklejší s jistotou `odhad`, druhá je v `res.varianty`.
- **Vietnamská jména.** Z přepisu bez vietnamských znamének se pohlaví ani pořadí často poznat nedá, takže přijde „nevím“.
- **Cizí jména podle výslovnosti** (`Chirac`, `Jessica`, polská s ę a ą) dostanou `odhad` nebo „nevím“.
- **Křestní jméno mimo slovník.** U `Elon Musk` se pohlaví poznat nedá, takže přijde „nevím“. Když ho zadáte (`-g M`), jméno se vyskloňuje. Totéž platí pro jména jako `Andrea`, která v jiné zemi nosí opačné pohlaví, když u nich je cizí příjmení.
- **Jistota „jisté“ není záruka.** Znamená, že tvar plyne z pravidla nebo ze slovníku.

## Co Mike plánuje, až bude čas (nebo jej předběhněte)

- **Tabulka na vstupu:** nahrát seznam z Excelu a dostat ho zpátky i s oslovením. Dnes jde jedno jméno po druhém, nebo přes Python.
- **Přivlastňovací tvary:** `Novákův`, `Janin`.
- **Doplnění háčků:** z `Cerna` udělat `Černá`, když je to jednoznačné.
- **Ukrajinská cyrilice** na vstupu.
- **Windows:** `vysklonuj.sh` je pro Mac a Linux. Postup přes Python by měl fungovat i na Windows, vyzkoušený tam ale není.

Chcete něco z toho dřív? Pošlete úpravu, nebo napište do [Issues](https://github.com/MikeJeGit/sedm-padu/issues).

## Kontrola nové verze

Knihovna ani běžné příkazy na internet nechodí. Na novou verzi se zeptáte GitHubu sami:

```bash
.venv/bin/sedm-padu zkontroluj-verzi
```

Příkaz nic nestahuje ani neinstaluje. Kdo chce připomínku při běžné práci, nastaví `KONTROLA_VERZE=1`, pak se program zeptá nejvýš jednou za den. `KONTROLA_VERZE=0` kontrolu vypne úplně. Totéž jde zapsat do `~/.config/sedm-padu/config.json` jako `{"kontrola_verze": true}` nebo `false`.

## Licence a původ dat

- **Kód:** licence [MIT](LICENSE).
- **Seznam jmen** (`src/sedm_padu/data/korpus_jmen.csv`, 20 155 záznamů): shrnutí v [NOTICE](NOTICE), podrobnosti v [DATA_SOURCES.md](DATA_SOURCES.md).
  - Zdroj části seznamu křestních jmen a jejich novorozeneckých četností: Český statistický úřad (https://csu.gov.cz/nejoblibenejsi_detska_jmena), licence CC BY 4.0 (https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu). Údaje jsou upravené a odvozené (sloučené přes více ročníků a doplněné o automaticky generované pádové tvary) a nepředstavují nezměněnou oficiální statistiku ČSÚ.
  - Strukturovaná data z hlavního jmenného prostoru Wikidat: licence CC0 1.0 Universal (https://www.wikidata.org/wiki/Wikidata:Copyright).

Pravidla jsem ověřoval v [Internetové jazykové příručce](https://prirucka.ujc.cas.cz/) Ústavu pro jazyk český.

## Jak přispět

Našli jste jméno, které se skloňuje špatně? Založte [Issue](https://github.com/MikeJeGit/sedm-padu/issues) a napište, jak je to správně. Můžete rovnou poslat i úpravu s testem, testy spustíte takhle:

```bash
.venv/bin/python -m unittest discover -s tests
```

Do seznamu jmen přidávejte jen zdroje s licencí CC0 nebo CC BY 4.0.

Jestli vám to ušetřilo čas nebo nervy, dejte tomu hvězdičku, tlačítko Star je nahoře na stránce. Poznám podle ní, že to někdo používá, a ostatní projekt snáz najdou.

<!-- HVEZDY graf cs sedm-padu -->
<!-- /HVEZDY -->

---

## English

![seven cases: one wrong ending and it's a robot. Czech names in all seven cases, greetings included.](docs/hlavicka-en.png)

<!-- HVEZDY odznak en sedm-padu -->
<!-- /HVEZDY -->

**An open alternative to the sklonovani-jmen.cz service: runs offline on your machine, free with no daily limit, and also knows the form for a whole family.**

It puts a Czech name into all seven grammatical cases and turns it into a greeting. When it isn't sure, it says so.

### The story

**What pissed me off.** Greetings with the wrong ending. In Czech, "Vážený pane Novák" (Dear Mr Novák) is wrong and the reader knows right away that a machine wrote it. Most open libraries I found handle only the vocative, or their word lists are for non-commercial use only.

**What I did about it.** I wrote a library for all seven cases, with academic titles and the form for a whole family.

**What you get.** "Vážený pane Nováku", as it should be. And when there is no telling whether Nikola is a man or a woman, you get a neutral "Dobrý den" (Good day) instead of nonsense.

![The name Zdeněk Havránek is typed into a terminal; one command prints all seven Czech cases, another prints the greeting "Dobrý den, pane Havránku".](docs/ukazka-en.gif)

The names, the output and the command names are Czech. That is the point of the tool.

### On a Mac, if you don't code

1. Click the green **Code** button at the top of the page, then **Download ZIP**, and unpack the file.
2. Open Terminal (Spotlight finds it) and type `sh` and a space.
3. Drag `vysklonuj.sh` from the unpacked folder into the window and press Enter. Then just type names.

For each name you get the seven cases, the family form and a greeting. Nothing else is downloaded and the names stay on your computer. If your Mac has no Python, the script tells you where to get it.

### What it does

- **All seven cases** for given names, surnames and full names with titles (`doc. Ing. Petr Novák, Ph.D.`), including double surnames, NAMES IN CAPITALS and `Ludwig van Beethoven`.
- **The family form:** `Novákovi`, `Kopečtí`, `Krátcí-Malí`.
- **Gender** (`M`, `F`, `nejasne` for unclear). With names like `Nikola` or `Saša` the surname decides.
- **Greetings** in five styles, from `Ahoj Petře` to `Vážený pane doktore`.
- **Certainty** for every result: `jisté` (certain), `odhad` (a guess), `nevím` (don't know). With "nevím" you get a neutral greeting without the name.

It ships with 20,155 names and surnames from open data of the Czech Statistical Office and Wikidata. Other names follow the rules.

### Compared with sklonovani-jmen.cz

| | sedm-padu | sklonovani-jmen.cz |
|---|---|---|
| Extra here | The form for a whole family (`Novákovi`) and a certainty level for every result | I did not find these in the [documentation](https://www.sklonovani-jmen.cz/dokumentace) |
| Extra here | Open source (MIT), works offline, names never leave your computer, free with no daily limit | A web service that [says it stores no personal data](https://www.sklonovani-jmen.cz/). According to the [documentation](https://www.sklonovani-jmen.cz/dokumentace) the API includes a small free daily credit, further credit starts at [CZK 499 for 3,300 lookups](https://www.sklonovani-jmen.cz/cenik), in bulk one costs as little as CZK 0.03 |
| Same | All seven cases, titles, gender detection, greetings, women's surnames without the Czech ending | [The same](https://www.sklonovani-jmen.cz/dokumentace) |
| Where we lag behind | Expects a correctly written name, given name first, and does not recognise company names | [Copes](https://www.sklonovani-jmen.cz/co-sklonovani-umi) with typos, broken encoding, company names and Ukrainian Cyrillic |
| Where we lag behind | You need Python | You can try it [on the website](https://www.sklonovani-jmen.cz/) and call the API from any language; it also makes [possessive forms](https://www.sklonovani-jmen.cz/dokumentace) (`Novákův`) |

These gaps can be fixed: the code is right here on GitHub. Write to [Issues](https://github.com/MikeJeGit/sedm-padu/issues) or send a change.

The facts about the service come from its website, checked on 24 December 2026, the price list on 25 December 2026. I have not measured accuracy side by side.

### Quick start

You need Python 3.10 or newer and no other libraries. The library is not on PyPI, install it from GitHub.

```bash
git clone https://github.com/MikeJeGit/sedm-padu.git && cd sedm-padu
python3 -m venv .venv && .venv/bin/pip install .
.venv/bin/sedm-padu sklonuj "doc. Ing. Petr Novák, Ph.D."
.venv/bin/sedm-padu osloveni "Petr Novák"
```

```python
from sedm_padu import osloveni, sklonuj, sklonuj_pad, urci_pohlavi

sklonuj_pad("Petr Novák", 5)                         # "Petře Nováku"
sklonuj("doc. Ing. Petr Novák, Ph.D.").pady[2]       # "doc. Ing. Petra Nováka, Ph.D."
osloveni("Jana", "Nováková", styl="dobry_den").text  # "Dobrý den, paní Nováková"
urci_pohlavi("Nikola", "Nováková").pohlavi           # "F"
```

Pass `min_jistota="jisté"` to use certain forms only. Accepted alternatives are in `sklonuj(...).varianty`.

### Measured accuracy

Measured on 31 December 2026. The expected forms follow the handbook of the Czech Language Institute and the sets are in the `tests` folder.

| Set | Names | Vocative correct | All seven cases correct |
|---|---|---|---|
| Names the rules were not tuned on, first run (`sada-3.csv`) | 182 | 181 | 178 |
| The same after fixing what it found | 182 | 182 | 180 |
| Second set, used for tuning (`sada-2.csv`) | 268 | 268 | 268 |
| Golden set, used for tuning (`zlata-sada.csv`) | 494 | 494 | 494 |

The first row says the most. In that first run 145 forms were marked `jisté` and all of them were right. The wrong ones were Čierny, Dao, Le and Thai: the first two were marked as a guess, for the other two the answer was "nevím". The sets hold single names with the gender given. Full names from a real address book will do worse when diacritics are missing, the order is swapped or the person is a foreigner.

### Before you use it for a big mailing

- Put the given name first. `Novák Petr` and `Novák, Petr` are mostly recognised and come back as "nevím".
- Keep the diacritics. Without them a form is only a guess, and `Mala` or `Cerna` gives you a plain "Dobrý den".
- For surnames such as `Kozel`, `Lev` or `Purkyně` two forms are correct and the family decides. You get the more usual one marked `odhad`.
- With Vietnamese names written without tone marks, neither gender nor word order can often be told, so the answer is "nevím".
- A given name missing from the word list, as in `Elon Musk`, comes back as "nevím" because the gender is unknown. Give it (`-g M`) and the name is declined. The same goes for names like `Andrea`, given to men in one country and women in another, when the surname is foreign.
- `jisté` is not a guarantee. It means the form follows from a rule or the word list.

### What Mike plans when he finds the time (or beat him to it)

- **A spreadsheet as input:** load a list and get it back with greetings. Today it is one name at a time, or Python.
- **Possessive forms:** `Novákův`, `Janin`.
- **Restoring diacritics:** turn `Cerna` into `Černá` when there is only one option.
- **Ukrainian Cyrillic** as input.
- **Windows:** `vysklonuj.sh` is for Mac and Linux. The Python route should work on Windows too, but nobody has tried it yet.

Want any of it sooner? Send a change or write to [Issues](https://github.com/MikeJeGit/sedm-padu/issues).

### Checking for a new version

The library and the everyday commands never go online. To ask GitHub for a newer release, run `.venv/bin/sedm-padu zkontroluj-verzi`. It downloads and installs nothing. `KONTROLA_VERZE=1` turns on a reminder that asks at most once a day, `KONTROLA_VERZE=0` turns the check off completely.

### Licence and data

- **Code:** [MIT](LICENSE).
- **Name list** (`src/sedm_padu/data/korpus_jmen.csv`, 20,155 entries): summary in [NOTICE](NOTICE), details in [DATA_SOURCES.md](DATA_SOURCES.md).
  - Source of part of the given-name list and newborn frequencies: Czech Statistical Office (https://csu.gov.cz/nejoblibenejsi_detska_jmena), licensed under CC BY 4.0 (https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu). The data is modified and derived (merged across multiple years and enriched with automatically generated grammatical cases) and does not represent unmodified official statistics of the Czech Statistical Office.
  - Wikidata main-namespace structured data: CC0 1.0 Universal (https://www.wikidata.org/wiki/Wikidata:Copyright).

### Contributing

Found a name that declines wrong? Open an [Issue](https://github.com/MikeJeGit/sedm-padu/issues) and write the right forms, or send a change with a test. Run `.venv/bin/python -m unittest discover -s tests` first. Additions to the name list must be CC0 or CC BY 4.0.

If this saved you some time or nerves, give it a star, the button is at the top of the page. It tells me somebody uses it, and it helps others find the project.

<!-- HVEZDY graf en sedm-padu -->
<!-- /HVEZDY -->

Projekt není nijak spojený se službou sklonovani-jmen.cz a její název patří svému vlastníkovi. / This project is not affiliated with sklonovani-jmen.cz; the name belongs to its owner.

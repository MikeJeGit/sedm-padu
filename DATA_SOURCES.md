# Původ dat a licenční podmínky / Data Sources and Licenses

Datum ověření licencí u zdrojů: 22. 12. 2026.

Korpus `src/sedm_padu/data/korpus_jmen.csv` obsahuje výhradně veřejně dostupná data ze zdrojů s výslovným povolením komerčního užití bez licence ShareAlike (copyleft). Neobsahuje žádná soukromá ani zákaznická data. Stručné licenční shrnutí k datům je také v souboru [NOTICE](NOTICE).

Celkový rozsah přiloženého korpusu: **20 155 záznamů** (2 926 křestních jmen a 17 229 příjmení; z toho 630 jen z ČSÚ, 711 z ČSÚ i Wikidat a 18 814 jen z Wikidat).

**Vlastní úpravy (31. 12. 2026):** u křestních jmen, která zdroje vedly pro obě pohlaví nebo pro nesprávné, jsem pohlaví opravil ručně podle české praxe (Daniela, Olga, Sebastian). Smazal jsem položky, které nejsou jména (Nezjištěno), a pár zápisů se špatným pohlavím. Korpus se proto od zdrojů liší.

**Sloupce s četností:** `cetnost_csu` a `cetnost_wd` rovné nule neznamenají, že jméno nikdo nenosí, jen že u něj údaj chybí.

---

## 1. Použité zdroje / Used Sources

### 1.1 Český statistický úřad (ČSÚ): Nejoblíbenější dětská jména

- **Stránka dat:** https://csu.gov.cz/nejoblibenejsi_detska_jmena
- **Podmínky užití:** https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu
- **Licence:** Creative Commons Attribution 4.0 International (**CC BY 4.0**)
- **Použité datové soubory (XLSX, ověřeno 22. 12. 2026):**
  - Top 100 chlapců a dívek ČR za roky 2022, 2023, 2024 a 2025
  - Tabulky s celkovým pořadím jmen (včetně ledna 2016)
- **Shrnutí podmínek ČSÚ:**
  - Statistické informace zveřejněné na `https://csu.gov.cz` jsou licencovány v souladu s CC BY 4.0 a zákonem č. 89/1995 Sb., o státní statistické službě.
  - Při šíření dat je povinné uvést podmínky licence, nejlépe přímým odkazem na stránku podmínek ČSÚ.
  - Upravené nebo odvozené údaje musí být označeny jako upravené nebo odvozené a nesmí být prezentovány jako nezměněné oficiální statistiky ČSÚ.
  - ČSÚ nenese odpovědnost za škody vzniklé používáním těchto údajů.

**Povinná citace (CZ):**
> Zdroj části seznamu křestních jmen a jejich novorozeneckých četností: Český statistický úřad (https://csu.gov.cz/nejoblibenejsi_detska_jmena), licence CC BY 4.0 (https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu). Údaje jsou upravené a odvozené (sloučené přes více ročníků a doplněné o automaticky generované pádové tvary) a nepředstavují nezměněnou oficiální statistiku ČSÚ.

**Required Attribution (EN):**
> Source of part of the given-name list and newborn frequencies: Czech Statistical Office (https://csu.gov.cz/nejoblibenejsi_detska_jmena), licensed under CC BY 4.0 (https://csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu). The data is modified and derived (merged across multiple years and enriched with automatically generated grammatical cases) and does not represent unmodified official statistics of the Czech Statistical Office.

### 1.2 Wikidata (strukturovaná data hlavního jmenného prostoru)

- **Rozhraní:** `https://query.wikidata.org/sparql` a `https://www.wikidata.org/w/api.php`
- **Podmínky užití:** https://www.wikidata.org/wiki/Wikidata:Copyright
- **Licence:** Creative Commons **CC0 1.0 Universal** (Public Domain Dedication)
- **Rozsah stažených údajů:** Výhradně strukturovaná data z hlavního jmenného prostoru (položky `Q*` pro křestní jména a příjmení nositelů s občanstvím ČR `Q213` / ČSR `Q33946` a položky s jazykem čeština `Q9056` / slovenština `Q9058`, jejich štítky `labels` a vlastnosti `P31`, `P407`, `P734`, `P735`, `P1705`).
- **Doslovná podmínka z Wikidata:Copyright (ověřeno 22. 12. 2026):**
  > All structured data from the main, Property, Lexeme, and EntitySchema namespaces is available under the Creative Commons CC0 License.
- **Poznámka k četnostem (`cetnost_wd`):** Číslo vyjadřuje počet encyklopedických osobností na Wikidatech s daným jménem a občanstvím ČR/ČSR, nikoli oficiální počet obyvatel ČR.

---

## 2. Vyřazené zdroje / Excluded Sources

Následující zdroje nebyly do datové tabulky zařazeny z licenčních důvodů:

- **Archiv četnosti jmen MV ČR (2016/2017) a neoficiální GitHub zálohy:** Publikování bylo ukončeno v roce 2018, archivované stránky nesou výhradu „všechna práva vyhrazena“ bez výslovné otevřené licence a v NKOD tato datová sada není publikována.
- **MorfFlex CZ a modely MorphoDiTa (ÚFAL MFF UK):** Slovníky a modely jsou pod nekomerční licencí CC BY-NC-SA 4.0.
- **Česká Wikipedie a Wikislovník (Wiktionary):** Šířeno pod CC BY-SA 4.0 (ShareAlike).
- **Knihovna Faker (`cs_CZ`):** Seznam jmen přebírá z České Wikipedie (CC BY-SA 4.0).

---

## 3. Normativní reference pro pravidla / Linguistic Reference

- **Internetová jazyková příručka ÚJČ AV ČR (https://prirucka.ujc.cas.cz/):** Použita pouze pro jednotlivá ruční ověření sporných pravopisných pravidel a tvarů v testovací sadě `tests/zlata-sada.csv`, bez hromadného stahování.

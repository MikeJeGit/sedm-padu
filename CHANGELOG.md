# Changelog

## [0.1.0] - 2026-12-31

První veřejná verze.

- Skloňování českých jmen a příjmení do sedmi pádů, tvar pro celou rodinu, tituly a hodnosti před jménem i za ním.
- Určení pohlaví a oslovení v pěti stylech. Když si knihovna není jistá, vrátí neutrální pozdrav bez jména.
- Míra jistoty u každého výsledku: `jisté`, `odhad`, `nevím`.
- Přiložený seznam 20 155 jmen a příjmení z otevřených dat ČSÚ (CC BY 4.0) a Wikidat (CC0 1.0), export do CSV a SQLite.
- Příkazy `sklonuj`, `osloveni`, `pohlavi`, `export` a `zkontroluj-verzi`.
- Skript `vysklonuj.sh`, se kterým to na Macu a Linuxu jde i bez programování.

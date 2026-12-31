#!/bin/sh
# Vyskloňuje jména bez znalosti Pythonu: sh vysklonuj.sh, nebo rovnou sh vysklonuj.sh "Petr Novák"
# Nic nestahuje ani neinstaluje a jména nikam neposílá.
set -eu
slozka="$(cd "$(dirname "$0")" && pwd)"
python=""
for jmeno in python3 python3.14 python3.13 python3.12 python3.11 python3.10; do
    if "$jmeno" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
        python="$jmeno"
        break
    fi
done
if [ -z "$python" ]; then
    echo "Chybí Python 3.10 nebo novější. Stáhněte ho z https://www.python.org/downloads/ a zkuste to znovu." >&2
    exit 1
fi
PYTHONPATH="$slozka/src"
PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH PYTHONDONTWRITEBYTECODE

ukaz() {
    "$python" -m sedm_padu sklonuj -- "$1" || return 0
    printf 'Oslovení: '
    "$python" -m sedm_padu osloveni -- "$1"
}

if [ $# -gt 0 ]; then
    ukaz "$*"
    exit 0
fi
echo "Napište jméno a stiskněte Enter. Prázdný řádek skončí."
while printf '\nJméno: ' && IFS= read -r jmeno && [ -n "$jmeno" ]; do
    ukaz "$jmeno"
done

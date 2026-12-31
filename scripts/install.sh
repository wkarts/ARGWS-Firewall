#!/bin/sh
# Execute apenas a partir de um pacote revisado, com backup e janela de manutenção.
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
exec python3 "$DIR/transformer.py" "$@"

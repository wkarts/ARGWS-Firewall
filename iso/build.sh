#!/bin/sh
# Build only inside a disposable and exclusively dedicated FreeBSD builder VM.
set -eu
[ "$(uname -s)" = FreeBSD ] && [ "$(uname -m)" = amd64 ] || { echo "FreeBSD amd64 requerido" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ "${ARGWS_CONFIRM_ISOLATED:-}" = YES ] || { echo "VM isolada, root e confirmação explícita necessários" >&2; exit 1; }
[ "$(uname -r | cut -d- -f1)" = 15.1 ] || { echo "toolkit fixado exige FreeBSD 15.1" >&2; exit 1; }
PROJECT=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
TOOLS=$(realpath "${ARGWS_TOOLS_DIR:?Informe clone dedicado do toolkit}")
CHECKSUMS=$(realpath "${ARGWS_SETS_HASHES:?Informe arquivo de hashes dos conjuntos upstream verificados}")
OUTPUT=$(realpath "${ARGWS_OUTPUT_DIR:?Informe diretório existente e exclusivo para saída}")
PIN=c1f4bcd493064132bd3efa8e0ebc8143de49d4ea
[ "$(git -C "$TOOLS" rev-parse HEAD)" = "$PIN" ] || { echo "Toolkit divergente" >&2; exit 1; }
[ -z "$(git -C "$TOOLS" status --porcelain)" ] || { echo "Toolkit precisa estar limpo" >&2; exit 1; }
VERSION=26.7.11
SETSDIR=/usr/local/opnsense/build/26.7/amd64/sets
IMAGESDIR=/usr/local/opnsense/build/26.7/amd64/images
ISO="$OUTPUT/ARGWS-Firewall-0.2.0-dev-$VERSION-amd64-candidate.iso"
[ ! -e "$ISO" ] && [ ! -e "$ISO.sha256" ] || { echo "Saída já existe" >&2; exit 1; }
# Require independently authenticated hashes for the exact three sets. No
# download, signature bypass or automatic fallback to another version.
python3 "$PROJECT/iso/check_sets.py" "$SETSDIR" "$CHECKSUMS" "$VERSION"
[ ! -d "$IMAGESDIR" ] || [ -z "$(find "$IMAGESDIR" -maxdepth 1 -type f -name '*-dvd-amd64.iso' -print)" ] || { echo "Imagens antigas no builder; use snapshot limpo" >&2; exit 1; }
# Copy all toolkit config files; never edit the upstream checkout.
WORK=$(mktemp -d /tmp/argws-iso.XXXXXXXX)
trap 'rm -rf "$WORK"' EXIT HUP INT TERM
CONFIG="$WORK/26.7"
cp -Rp "$TOOLS/config/26.7" "$CONFIG"
cat >> "$CONFIG/extras.conf" <<'HOOK'

# ARGWS: preserve the upstream loader hook and then apply the validated profile.
dvd_hook()
{
    loader_conf_fixup "$1"
    /bin/sh "$ARGWS_PROJECT/iso/stage.sh" "$1"
}
HOOK
export ARGWS_PROJECT="$PROJECT"
# BARE skips the make dependency on building core. Verified sets supply all packages.
# Internal name and type are intentionally preserved for the installer and boot label.
make -C "$TOOLS" CONFIGDIR="$CONFIG" BARE=1 NAME=OPNsense TYPE=opnsense ARCH=amd64 VERSION="$VERSION" dvd
SOURCE="$IMAGESDIR/OPNsense-$VERSION-dvd-amd64.iso"
[ -s "$SOURCE" ] || { echo "ISO não produzida" >&2; exit 1; }
cp "$SOURCE" "$ISO.partial"
mv "$ISO.partial" "$ISO"
(cd "$OUTPUT" && sha256 -r "$(basename "$ISO")" > "$(basename "$ISO").sha256")
printf '%s\n' "CANDIDATA: $ISO (não homologada; não publicar como estável)"

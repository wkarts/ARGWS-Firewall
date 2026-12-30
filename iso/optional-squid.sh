#!/bin/sh
# Install only into a disposable extracted DVD using its authenticated catalogue.
set -eu
[ "$(uname -s)" = FreeBSD ] && [ "$(id -u)" = 0 ] || exit 1
[ "${ARGWS_CONFIRM_ISOLATED:-}" = YES ] || exit 1
STAGE=$(realpath "${1:?staging root required}")
WORK=$(realpath "${2:?work directory required}")
case "$STAGE" in /var/tmp/argws-remaster.*/stage) ;; *) echo "Unsafe staging root" >&2; exit 1;; esac
[ "$WORK/stage" = "$STAGE" ] || exit 1
pkg() { chroot "$STAGE" /usr/local/sbin/pkg-static "$@"; }
pkg query '%n %v' | sort > "$WORK/pkg-before.txt"
[ "$(pkg query '%v' opnsense)" = 26.7 ] || exit 1
[ ! -e "$WORK/resolv.saved" ] || exit 1
# Use builder DNS only for the package installation, never bake into the ISO.
RESTORE=0
if [ -e "$STAGE/etc/resolv.conf" ] || [ -L "$STAGE/etc/resolv.conf" ]; then
    mv "$STAGE/etc/resolv.conf" "$WORK/resolv.saved"
    RESTORE=1
fi
restore() {
    rm -f "$STAGE/etc/resolv.conf"
    if [ "$RESTORE" = 1 ]; then mv "$WORK/resolv.saved" "$STAGE/etc/resolv.conf"; fi
}
trap restore EXIT
cp -L /etc/resolv.conf "$STAGE/etc/resolv.conf"
# The selected repository is provided by the verified official DVD.
# Never disable pkg's signature validation or add the FreeBSD stock repo.
pkg update -r OPNsense
if pkg install -n -U -r OPNsense os-squid > "$WORK/squid-plan.txt" 2>&1; then
    cat "$WORK/squid-plan.txt"
else
    rc=$?
    cat "$WORK/squid-plan.txt" >&2
    echo "Squid: package plan failed (exit $rc)" >&2
    exit "$rc"
fi
if grep -Eiq 'packages? to be (upgraded|downgraded|reinstalled|removed|deleted)' "$WORK/squid-plan.txt"; then
    echo "Incompatible package plan; refusing to alter the base" >&2; exit 1
fi
pkg install -y -U -r OPNsense os-squid
pkg query '%n %v' | sort > "$WORK/pkg-after.txt"
if [ -n "$(comm -23 "$WORK/pkg-before.txt" "$WORK/pkg-after.txt")" ]; then
    echo "An existing package changed; refusing candidate" >&2; exit 1
fi
pkg info -e os-squid
pkg info -e squid
# The plugin model must actually default to disabled.
python=$(command -v python3 || command -v python3.13)
"$python" - "$STAGE/usr/local/opnsense/mvc/app/models/OPNsense/Proxy/Proxy.xml" <<'PY'
import sys,xml.etree.ElementTree as ET
model=ET.parse(sys.argv[1])
if model.findtext('./items/general/enabled/Default') != '0':
    raise SystemExit('Unexpected Squid default')
PY
# Clear an explicit rc override if the package wrote one. Do not start any service.
# The plugin also remains disabled in its application model.
chroot "$STAGE" /usr/sbin/sysrc squid_enable=NO
pkg clean -ay
# Retain all new package names and versions as build evidence.
comm -13 "$WORK/pkg-before.txt" "$WORK/pkg-after.txt" > "$WORK/squid-packages.txt"

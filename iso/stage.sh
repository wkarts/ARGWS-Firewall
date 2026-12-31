#!/bin/sh
set -eu
ROOT=$(realpath "${1:?Raiz de staging requerida}")
PROJECT=${ARGWS_PROJECT:?}
case "$ROOT" in /usr/obj/*/amd64/work) ;; *) echo "Staging fora do prefixo esperado" >&2; exit 1;; esac
[ -f "$ROOT/usr/local/sbin/pkg-static" ] && [ -d "$ROOT/boot" ] && [ -d "$ROOT/conf" ] || { echo "Staging incompleto" >&2; exit 1; }
VERSION=$(chroot "$ROOT" /usr/local/sbin/pkg-static query '%v' opnsense)
[ "$VERSION" = 26.7.11 ] || { echo "Pacote core incompatível: $VERSION" >&2; exit 1; }
# No broad deletion of packages. The clean image must contain no forbidden/unknown exporters.
PACKAGES=$(chroot "$ROOT" /usr/local/sbin/pkg-static query '%n')
if printf '%s\n' "$PACKAGES" | grep -Eiq 'telemetry|zenarmor|sensei|crowdsec|telegraf|collectd|netdata'; then
    echo "Pacote com potencial de telemetria — build recusado" >&2
    exit 1
fi
[ ! -e "$ROOT/var/db/argws-transformer" ] || { echo "Staging reutilizado" >&2; exit 1; }
python3 "$PROJECT/transformer.py" --root "$ROOT" --confirm apply
python3 "$PROJECT/transformer.py" --root "$ROOT" verify
# Lint the actual PHP code using exactly the staged PHP runtime.
python3 - "$PROJECT/payload/manifest.json" <<'PY' > "$ROOT/tmp/argws-php-list"
import json,sys
for e in json.load(open(sys.argv[1]))['files']:
    if e['path'].endswith(('.php','.inc')): print(e['path'])
PY
while IFS= read -r phpfile; do
    chroot "$ROOT" /usr/local/bin/php -l "$phpfile"
done < "$ROOT/tmp/argws-php-list"
rm "$ROOT/tmp/argws-php-list"
# Keep only modified payload and applicable notices, never fixtures/original backups.
install -d -m 0755 "$ROOT/usr/local/share/argws-firewall/payload"
install -m 0644 "$PROJECT/transformer.py" "$ROOT/usr/local/share/argws-firewall/transformer.py"
install -m 0644 "$PROJECT/payload/manifest.json" "$ROOT/usr/local/share/argws-firewall/payload/manifest.json"
install -m 0644 "$PROJECT/docs/OPNsense-LICENSE.txt" "$ROOT/usr/local/share/argws-firewall/OPNsense-LICENSE.txt"
# This is a fresh, disposable staging root, not an installed appliance.
rm -rf "$ROOT/var/db/argws-transformer"

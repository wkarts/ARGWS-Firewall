#!/bin/sh
# Remaster the authenticated upstream DVD. Never run this on a production appliance.
set -eu
set -o pipefail
[ "$(uname -s)" = FreeBSD ] && [ "$(uname -m)" = amd64 ] || { echo "FreeBSD amd64 requerido" >&2; exit 1; }
[ "$(uname -r | cut -d- -f1)" = 15.1 ] || { echo "FreeBSD 15.1 requerido" >&2; exit 1; }
[ "$(id -u)" = 0 ] && [ "${ARGWS_CONFIRM_ISOLATED:-}" = YES ] || { echo "Execute somente em VM descartável, com root e confirmação explícita" >&2; exit 1; }
PROJECT=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
# FreeBSD python313 installs python3.13, not necessarily the python3 metaport link.
PYTHON=$(command -v python3 || command -v python3.13 || true)
[ -n "$PYTHON" ] || { echo "Python 3 não localizado; instale python313 ou python3" >&2; exit 127; }
echo "Python: $PYTHON"
OUTPUT=$(realpath "${1:?Diretório de saída existente requerido}")
[ -d "$OUTPUT" ] || exit 1
[ "$OUTPUT" != / ] || exit 1
NAME=ARGWS-Firewall-Professional-0.3.4-dev-26.7-amd64-candidate.iso
[ ! -e "$OUTPUT/$NAME" ] && [ ! -e "$OUTPUT/$NAME.sha256" ] || { echo "Saída já existente" >&2; exit 1; }
WORK=$(mktemp -d /var/tmp/argws-remaster.XXXXXXXX)
SRC="$WORK/source"
STAGE="$WORK/stage"
CHECK="$WORK/check"
MD_IN=""
MD_OUT=""
DEV_MOUNTED=0
cleanup() {
    if [ "$DEV_MOUNTED" = 1 ]; then umount "$STAGE/dev" || return; fi
    if [ -n "$MD_OUT" ]; then umount "$CHECK" 2>/dev/null || true; mdconfig -d -u "${MD_OUT#md}" || return; fi
    if [ -n "$MD_IN" ]; then umount "$SRC" 2>/dev/null || true; mdconfig -d -u "${MD_IN#md}" || return; fi
    # FreeBSD system immutable flags may survive extraction; remove only disposable work.
    chflags -R noschg,nouchg "$WORK" 2>/dev/null || true
    rm -rf "$WORK"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
mkdir "$SRC" "$STAGE" "$CHECK" "$WORK/efi"
# Download only the published, fixed ISO and signature from the official server.
BASE=https://pkg.opnsense.org/releases/26.7
FILE=OPNsense-26.7-dvd-amd64.iso
fetch -T 180 -o "$WORK/$FILE.bz2" "$BASE/$FILE.bz2"
fetch -T 60 -o "$WORK/$FILE.sig" "$BASE/$FILE.sig"
EXPECTED=$(awk 'NF == 2 {print $1}' "$PROJECT/iso/trust/media-26.7.sha256")
[ "$(sha256 -q "$WORK/$FILE.bz2")" = "$EXPECTED" ] || { echo "SHA-256 da mídia oficial divergente" >&2; exit 1; }
bzip2 -d "$WORK/$FILE.bz2"
openssl base64 -d -in "$WORK/$FILE.sig" -out "$WORK/signature.bin"
openssl dgst -sha256 -verify "$PROJECT/iso/trust/opnsense-26.7.pub" -signature "$WORK/signature.bin" "$WORK/$FILE"
# Direct DVD root (not a package/build tree). Preserve Rock Ridge owners/modes,
# symlinks, flags and original installer boot contracts.
extract_original() {
    MD_IN=$(mdconfig -a -t vnode -f "$WORK/$FILE" -o readonly)
    mount_cd9660 -o ro,nosuid,noexec "/dev/$MD_IN" "$SRC"
    [ -f "$SRC/boot/cdboot" ] && [ -f "$SRC/boot/loader.efi" ] && [ -f "$SRC/etc/installed_filesystem.mtree" ] || { echo "Estrutura de DVD não reconhecida" >&2; exit 1; }
    LABEL=$(awk '$1 ~ /^\/dev\/iso9660\// && $2 == "/" {sub(/^\/dev\/iso9660\//,"",$1);print $1}' "$SRC/etc/fstab")
    [ "$LABEL" = OPNSENSE_INSTALL ] || { echo "Rótulo de boot inesperado: $LABEL" >&2; exit 1; }
    # RR_MOVED is a relocation implementation detail; logical paths already resolve.
    tar -C "$SRC" --exclude './.rr_moved' --exclude './RR_MOVED' --acls --fflags --xattrs -cpf - . | tar -C "$STAGE" --acls --fflags --xattrs -xpf -
    umount "$SRC"
    mdconfig -d -u "${MD_IN#md}"
    MD_IN=""
    [ ! -e "$STAGE/var/db/argws-transformer" ] || { echo "Estado anterior inesperado" >&2; exit 1; }
    mount -t devfs devfs "$STAGE/dev"
    DEV_MOUNTED=1
    VERSION=$(chroot "$STAGE" /usr/local/sbin/pkg-static query '%v' opnsense)
    [ "$VERSION" = 26.7 ] || { echo "Core inesperado: $VERSION" >&2; exit 1; }
}
try_squid() {
    /bin/sh "$PROJECT/iso/optional-squid.sh" "$STAGE" "$WORK"
}
restore_pristine_stage() {
    # Never use the partially modified extraction after a failed package transaction.
    [ "$STAGE" = "$WORK/stage" ] && [ "$DEV_MOUNTED" = 1 ] || return 1
    case "$WORK" in /var/tmp/argws-remaster.*) ;; *) return 1;; esac
    umount "$STAGE/dev" || return 1
    DEV_MOUNTED=0
    chflags -R noschg,nouchg "$STAGE" 2>/dev/null || true
    rm -rf "$STAGE" || return 1
    mkdir "$STAGE" || return 1
    extract_original
}
extract_original
. "$PROJECT/iso/squid-mode.sh"
argws_configure_squid "${ARGWS_INCLUDE_SQUID:-AUTO}"
chroot "$STAGE" /usr/local/sbin/pkg-static query '%n' > "$WORK/packages.txt"
if grep -Eiq 'telemetry|zenarmor|sensei|crowdsec|telegraf|collectd|netdata' "$WORK/packages.txt"; then
    echo "Pacote potencialmente exportador exige revisão; candidata recusada" >&2; exit 1
fi
"$PYTHON" "$PROJECT/transformer.py" --profile 26.7 --root "$STAGE" --confirm apply
"$PYTHON" "$PROJECT/transformer.py" --profile 26.7 --root "$STAGE" verify > "$WORK/privacy.json"
# Factory credentials are public defaults, not production secrets. Hash only inside
# the isolated staging runtime; never change passwords on an installed appliance.
chroot "$STAGE" /usr/local/bin/php -r 'echo password_hash("argws", PASSWORD_BCRYPT, ["cost" => 11]), PHP_EOL;' > "$WORK/factory.hash"
chmod 0600 "$WORK/factory.hash"
"$PYTHON" "$PROJECT/iso/brand_media.py" apply "$STAGE" --hash-file "$WORK/factory.hash" > "$WORK/brand-stage.json"
# Install native local themes and validate the actual staged gettext runtime.
"$PYTHON" "$PROJECT/branding/install_themes.py" install --root "$STAGE" > "$WORK/themes-stage.json"
chroot "$STAGE" /usr/local/bin/php -r '
if (setlocale(LC_ALL, "pt_BR.UTF-8") === false) { fwrite(STDERR, "Locale pt_BR unavailable\n"); exit(1); }
putenv("LANGUAGE=pt_BR.UTF-8");
bindtextdomain("OPNsense", "/usr/local/share/locale");
bind_textdomain_codeset("OPNsense", "UTF-8");
textdomain("OPNsense");
if (gettext("System") === "System" && gettext("Password:") === "Password:" && gettext("Username:") === "Username:") {
    fwrite(STDERR, "Catalogo pt_BR sem traducao dos termos de controle\n"); exit(1);
}
echo "ARGWS PT_BR gettext OK\n";'

LABEL=ARGWS_INSTALL
chroot "$STAGE" /usr/local/bin/php -l /usr/local/etc/rc.subr.d/livemode
chroot "$STAGE" /usr/local/bin/php -l /usr/local/etc/inc/system.inc
for script in "$STAGE"/usr/libexec/bsdinstall/opnsense*; do
    [ -f "$script" ] && /bin/sh -n "$script"
done
[ "$(chroot "$STAGE" /usr/local/sbin/opnsense-version -N)" = 'ARGWS Firewall' ]
[ "$(chroot "$STAGE" /usr/local/sbin/opnsense-version -n)" = 'opnsense' ]
"$PYTHON" - "$PROJECT/payload/manifest-26.7.json" <<'PY' > "$WORK/php-files"
import json,sys
for e in json.load(open(sys.argv[1]))['files']:
    if e['path'].endswith(('.php','.inc')): print(e['path'])
PY
while IFS= read -r file; do chroot "$STAGE" /usr/local/bin/php -l "$file"; done < "$WORK/php-files"
umount "$STAGE/dev"
DEV_MOUNTED=0
# Include runtime Transformer with both version profiles, without source fixtures/backups.
DEST="$STAGE/usr/local/share/argws-firewall"
[ ! -e "$DEST" ] || { echo "Diretório ARGWS já existente" >&2; exit 1; }
install -d -m 0755 "$DEST/payload"
install -m 0644 "$PROJECT/transformer.py" "$DEST/transformer.py"
install -m 0644 "$PROJECT/payload/manifest-26.7.json" "$DEST/payload/manifest-26.7.json"
install -m 0644 "$PROJECT/payload/manifest.json" "$DEST/payload/manifest.json"
install -m 0644 "$PROJECT/docs/OPNsense-LICENSE.txt" "$DEST/OPNsense-LICENSE.txt"
install -m 0755 "$PROJECT/scripts/argws-update.py" "$DEST/argws-update.py"
install -m 0644 "$PROJECT/docs/FIRMWARE.md" "$DEST/FIRMWARE.md"
install -m 0644 "$PROJECT/docs/RECURSOS.md" "$DEST/RECURSOS.md"
install -d -m 0755 "$DEST/branding"
for asset in install_themes.py theme.css palette-light.css palette-dark.css logo-light.svg logo-dark.svg icon.svg; do
    install -m 0644 "$PROJECT/branding/$asset" "$DEST/branding/$asset"
done
install -m 0644 "$PROJECT/docs/TEMAS.md" "$DEST/TEMAS.md"

rm -rf "$STAGE/var/db/argws-transformer"
# Replicate upstream mtree generation, not a stale manifest.
rm "$STAGE/etc/installed_filesystem.mtree"
printf './dev\n./tmp\n' > "$STAGE/tmp/argws-mtree.exclude"
chroot "$STAGE" /usr/sbin/mtree -c -k uid,gid,mode,size,sha256digest -p / -X /tmp/argws-mtree.exclude > "$WORK/installed_filesystem.mtree"
rm "$STAGE/tmp/argws-mtree.exclude"
install -m 0600 "$WORK/installed_filesystem.mtree" "$STAGE/etc/installed_filesystem.mtree"
# Boot generation adapted from the official OPNsense DVD build, preserving both paths.
mkdir -p "$WORK/efi/efi/boot"
cp "$STAGE/boot/loader.efi" "$WORK/efi/efi/boot/bootx64.efi"
makefs -t msdos -o fat_type=12 -o sectors_per_cluster=1 -o volume_label=EFISYS -s 2048k "$WORK/efiboot.img" "$WORK/efi"
makefs -t cd9660 -o "bootimage=i386;$STAGE/boot/cdboot" -o no-emul-boot \
    -o "bootimage=i386;$WORK/efiboot.img" -o no-emul-boot -o platformid=efi -o "label=$LABEL" -o rockridge \
    "$WORK/candidate.iso" "$STAGE"
# Remount actual output; verify every altered file and critical boot files before handing it out.
MD_OUT=$(mdconfig -a -t vnode -f "$WORK/candidate.iso" -o readonly)
mount_cd9660 -o ro,nosuid,noexec "/dev/$MD_OUT" "$CHECK"
"$PYTHON" "$PROJECT/transformer.py" --profile 26.7 --root "$CHECK" verify > "$WORK/output-verify.json"
"$PYTHON" "$PROJECT/iso/brand_media.py" verify "$CHECK" --hash-file "$WORK/factory.hash" > "$WORK/brand-output.json"
cmp "$WORK/brand-stage.json" "$WORK/brand-output.json"
"$PYTHON" "$PROJECT/branding/install_themes.py" verify --root "$CHECK" > "$WORK/themes-output.json"
cmp "$WORK/themes-stage.json" "$WORK/themes-output.json"

for file in boot/cdboot boot/loader.efi etc/fstab etc/installed_filesystem.mtree; do
    cmp "$STAGE/$file" "$CHECK/$file"
done
umount "$CHECK"
mdconfig -d -u "${MD_OUT#md}"
MD_OUT=""
# The mounted content is verified; real boot and post-install verification remain release gates.
install -m 0644 "$WORK/candidate.iso" "$OUTPUT/$NAME"
(cd "$OUTPUT" && sha256 -r "$NAME" > "$NAME.sha256")
install -m 0644 "$WORK/output-verify.json" "$OUTPUT/iso-verify.json"
install -m 0644 "$WORK/packages.txt" "$OUTPUT/iso-packages.txt"
install -m 0644 "$WORK/squid-packages.txt" "$OUTPUT/iso-squid-packages.txt"
install -m 0644 "$WORK/squid-install.log" "$OUTPUT/iso-squid-install.log"
install -m 0644 "$WORK/brand-output.json" "$OUTPUT/iso-brand-verify.json"
install -m 0644 "$WORK/themes-output.json" "$OUTPUT/iso-themes-verify.json"
printf '%s\n' "ISO candidata: $OUTPUT/$NAME" "Instalação em disco limpo, boot BIOS/UEFI e auditoria de tráfego pendentes."


#!/bin/sh
# Optional packages must not make the core image unavailable or contaminate it.
# Caller supplies WORK, try_squid, restore_pristine_stage; called with set -eu.
argws_configure_squid() {
    mode_squid=$1
    case "$mode_squid" in
        NO)
            printf '%s\n' 'status=omitted-by-choice' > "$WORK/squid-packages.txt"
            printf '%s\n' 'Squid omitted by explicit build choice.' > "$WORK/squid-install.log"
            ;;
        YES|AUTO)
            if try_squid > "$WORK/squid-install.log" 2>&1; then
                cat "$WORK/squid-install.log"
                mv "$WORK/squid-packages.txt" "$WORK/squid-added.txt"
                { printf '%s\n' 'status=installed'; cat "$WORK/squid-added.txt"; } > "$WORK/squid-packages.txt"
            else
                squid_rc=$?
                cat "$WORK/squid-install.log" >&2
                printf '%s\n' "Squid optional integration failed (exit $squid_rc)." >&2
                if [ "$mode_squid" = YES ]; then
                    return "$squid_rc"
                fi
                printf '%s\n' 'AUTO: discarding modified staging and restoring authenticated DVD.' >&2
                restore_pristine_stage
                printf 'status=unavailable\nexit_code=%s\n' "$squid_rc" > "$WORK/squid-packages.txt"
            fi
            ;;
        *) echo 'ARGWS_INCLUDE_SQUID must be AUTO, YES or NO' >&2; return 1;;
    esac
    cat "$WORK/squid-packages.txt"
}

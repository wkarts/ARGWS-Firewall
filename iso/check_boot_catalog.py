"""Inspect xorriso's report; refuse DVD candidates missing BIOS/UEFI boot entries."""
import pathlib
import re
import sys

def check(text):
    entries = re.findall(r'^El Torito boot img\s*:\s*\d+\s+(BIOS|UEFI)\s+([yn])\s+', text, re.M)
    bootable = {platform for platform, flag in entries if flag == 'y'}
    if not {'BIOS','UEFI'} <= bootable:
        raise ValueError('Catálogo El Torito precisa conter entradas inicializáveis BIOS e UEFI.')
    return bootable

if __name__ == '__main__':
    try:
        print('Catálogo:', ', '.join(sorted(check(pathlib.Path(sys.argv[1]).read_text()))))
    except (OSError,ValueError,IndexError) as exc:
        sys.exit(str(exc))

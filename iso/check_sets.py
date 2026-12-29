"""Require exact set filenames and operator-authenticated SHA256 digests."""
import hashlib
import pathlib
import re
import sys

def verify(directory, checksums, version):
    required = {f'base-{version}-amd64.txz', f'kernel-{version}-amd64.txz',
                f'packages-{version}-amd64.tar'}
    supplied = {}
    for line in checksums.read_text().splitlines():
        if not line.strip(): continue
        m = re.fullmatch(r'([0-9a-fA-F]{64}) [ *]?([^/\\\s]+)', line.strip())
        if not m or m[2] in supplied:
            raise ValueError('Lista de SHA-256 inválida ou duplicada')
        supplied[m[2]] = m[1].lower()
    if set(supplied) != required:
        raise ValueError('Necessários exatamente os três conjuntos da versão fixada')
    actual = {p.name for p in directory.iterdir() if p.name.startswith(('base-', 'kernel-', 'packages-')) and p.suffix in ('.txz', '.tar')}
    if actual != required: raise ValueError('Conjuntos ausentes ou inesperados')
    for name, wanted in sorted(supplied.items()):
        p = directory / name
        if p.is_symlink() or not p.is_file(): raise ValueError(f'Arquivo inválido: {name}')
        with p.open('rb') as handle:
            got = hashlib.file_digest(handle, 'sha256').hexdigest()
        if got != wanted: raise ValueError(f'Checksum divergente: {name}')
        print(f'OK {name}')

if __name__ == '__main__':
    try:
        verify(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
    except (ValueError, OSError, IndexError) as error:
        sys.exit(str(error))

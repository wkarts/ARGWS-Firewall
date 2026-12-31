#!/usr/bin/env python3
"""Create the native ARGWS web themes using the matching installed build assets."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
THEMES = 'usr/local/opnsense/www/themes'
CATALOG = 'usr/local/share/locale/pt_BR/LC_MESSAGES/OPNsense.mo'
VARIANTS = {
    'argws': ('opnsense', 'palette-light.css', 'logo-light.svg'),
    'argws-dark': ('opnsense-dark', 'palette-dark.css', 'logo-dark.svg'),
}
REQUIRED = ('build/css/main.css', 'build/css/dashboard.css', 'build/images/favicon.png')
MARKER = b'\n/* ARGWS native theme 0.3.4-dev */\n'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe(root, relative):
    """Do not traverse any symbolic link, even a dangling link."""
    path = root
    for part in Path(relative).parts:
        if part in ('/', '..', '.'):
            raise ValueError(f'Unsafe path: {relative}')
        path /= part
        if path.is_symlink():
            raise ValueError(f'Symbolic link refused: {path}')
    return path


def files(root, base):
    if not base.is_dir():
        raise ValueError(f'Missing theme directory: {base}')
    result = {}
    for current, dirs, names in os.walk(base, followlinks=False):
        current = Path(current)
        for name in sorted(dirs + names):
            path = safe(root, (current / name).relative_to(root))
            if path.is_dir():
                continue
            if not path.is_file():
                raise ValueError(f'Unexpected asset: {path}')
            result[path.relative_to(base).as_posix()] = path.read_bytes()
    return result


def expected(root, name):
    base_name, palette, logo = VARIANTS[name]
    # Copy compiled assets only. Preserve font licenses, icons and native CSS
    # supporting plugins, dialogs and dashboards; never copy config or PHP.
    data = {'build/' + key: value for key, value in files(root, safe(root, f'{THEMES}/{base_name}/build')).items()}
    for key in REQUIRED:
        if key not in data or not data[key]:
            raise ValueError(f'Missing original asset: {base_name}/{key}')
    if MARKER in data['build/css/main.css']:
        raise ValueError('Unexpected ARGWS marker in source CSS')
    overlay = MARKER + (HERE / palette).read_bytes() + b'\n' + (HERE / 'theme.css').read_bytes()
    data['build/css/main.css'] += overlay
    # The dashboard loads its own CSS after main.css. Keep chart/status colours
    # from the original; reapply just the visual layer and palette for widgets.
    data['build/css/dashboard.css'] += overlay
    data['build/images/default-logo.svg'] = (HERE / logo).read_bytes()
    data['build/images/icon-logo.svg'] = (HERE / 'icon.svg').read_bytes()
    license_file = safe(root, f'{THEMES}/{base_name}/LICENSE')
    if license_file.is_file():
        data['LICENSE'] = license_file.read_bytes()
    # The native selector discovers directories, not a registry or plugin.
    return data


def verify_locale(root):
    catalog = safe(root, CATALOG)
    if not catalog.is_file() or catalog.stat().st_size < 28:
        raise ValueError('Catálogo gettext pt_BR ausente na instalação')
    with catalog.open('rb') as stream:
        if stream.read(4) not in (b'\xde\x12\x04\x95', b'\x95\x04\x12\xde'):
            raise ValueError('Catálogo gettext pt_BR inválido')
    return digest(catalog.read_bytes())


def verify(root):
    report = {'language': 'pt_BR', 'catalog_sha256': verify_locale(root), 'themes': {}}
    for name in VARIANTS:
        data = expected(root, name)
        actual = files(root, safe(root, f'{THEMES}/{name}'))
        if actual != data:
            raise ValueError(f'Theme missing, changed or incomplete: {name}')
        report['themes'][name] = {key: digest(value) for key, value in sorted(data.items())}
    return report


def install(root):
    verify_locale(root)
    directory = safe(root, THEMES)
    # Validate all inputs and conflicts before creating either theme.
    pending = {}
    for name in VARIANTS:
        data = expected(root, name)
        target = safe(root, f'{THEMES}/{name}')
        if target.exists():
            if files(root, target) != data:
                raise ValueError(f'Tema existente divergente; não sobrescrever: {name}')
        else:
            pending[name] = data
    created = []
    try:
        with tempfile.TemporaryDirectory(prefix='.argws-theme-', dir=directory) as tmp:
            for name, data in pending.items():
                stage = Path(tmp) / name
                stage.mkdir(mode=0o755)
                for relative, value in data.items():
                    path = stage / relative
                    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
                    path.write_bytes(value)
                    path.chmod(0o644)
                # tempfile is private; grant traversal only after rename.
                target = safe(root, f'{THEMES}/{name}')
                if target.exists():
                    raise ValueError(f'Tema criado concorrentemente: {name}')
                stage.rename(target)
                created.append(target)
            return verify(root)
    except Exception:
        for target in reversed(created):
            shutil.rmtree(target)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'verify'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--confirm', action='store_true', help='Exige backup e janela de manutenção para sistema real')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not root.is_dir():
        parser.error('Raiz inválida')
    if root == Path('/'):
        if platform.system() != 'FreeBSD':
            parser.error('Sistema real exige FreeBSD')
        if args.action == 'install' and (os.geteuid() != 0 or not args.confirm):
            parser.error('Instalação real exige root e confirmação explícita')
        version = subprocess.check_output(
            ['/usr/local/sbin/pkg-static', 'query', '%v', 'opnsense'], text=True
        ).strip()
        if version not in ('26.7', '26.7.11'):
            parser.error(f'Versão não homologada: {version}')
    print(json.dumps(install(root) if args.action == 'install' else verify(root), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()

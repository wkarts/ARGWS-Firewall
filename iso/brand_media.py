#!/usr/bin/env python3
"""Brand only an extracted, authenticated DVD; never run on an appliance."""
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

NAME = 'ARGWS Firewall'
PROJECT_URL = 'https://github.com/wkarts/ARGWS-Firewall'
LEGAL_URL = '/ui/core/license'
PRESENTATION_FIELDS = {
    'product_name': NAME, 'product_nickname': NAME,
    'product_website': PROJECT_URL, 'CORE_WWW': PROJECT_URL,
    'product_copyright_url': LEGAL_URL, 'CORE_COPYRIGHT_WWW': LEGAL_URL,
}
REQUIRED_PRESENTATION = ('product_name', 'product_website', 'product_copyright_url')
HOSTNAME = 'argws'
DEFAULT_THEME = 'argws'
DEFAULT_LANGUAGE = 'pt_BR'
OLD_LABEL = 'OPNSENSE_INSTALL'
LABEL = 'ARGWS_INSTALL'
DEFAULT_CONFIG = 'usr/local/etc/config.xml'
CONFIG_PATHS = (DEFAULT_CONFIG, 'usr/local/etc/config.xml.sample', 'conf/config.xml', 'conf.default/config.xml')
LOADER = 'boot/loader.conf'
LOADER_CHUNK = 'usr/local/etc/rc.loader.d/20-brand'
GRAPHICS = 'boot/lua/gfx-argws.lua'
CORE = 'usr/local/opnsense/version/core'
MOTD = 'usr/local/opnsense/service/templates/OPNsense/Auth/motd'
LIVE = 'usr/local/etc/rc.subr.d/livemode'
SYSTEM_INC = 'usr/local/etc/inc/system.inc'
FIRMWARE_LOG_OLD = r"service_log(' ' . preg_replace('/\..*?$/', '', $basename));"
FIRMWARE_LOG_NEW = r"$repository_label = preg_replace('/\..*?$/', '', $basename);" + "\n        service_log(' ' . (strcasecmp($repository_label, 'OPNsense') === 0 ? 'ARGWS Firewall (base repository)' : $repository_label));"
INSTALLER = 'usr/libexec/bsdinstall'
OLD_HASH = '$2y$10$YRVoF4SgskIsrXOvOQjGieB9XqHPRra9R7d80B3BZdbY/j21TwBfS'
BCRYPT = re.compile(r'\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}')
GRAPHIC_TEXT = '''-- SPDX-License-Identifier: BSD-2-Clause
-- ARGWS Firewall original boot artwork.
return {
  brand = { ascii = { image = {
    "      ARGWS FIREWALL",
    "      Network Security",
    "      Professional  |  26.7",
  } } },
  logo = { ascii = { shift = {x = 8, y = 0}, image = {
    "       _____________",
    "      /             \\\\",
    "     /_______________\\\\",
    "     |               |",
    "     |     ARGWS     |",
    "     |   FIREWALL    |",
    "     |               |",
    "      \\\\             /",
    "       \\\\           /",
    "        \\\\_________/",
  } } },
}
'''
MOTD_TEXT = '''------------------------------------------------
  ARGWS Firewall Professional 26.7
  Altere a senha de fabrica antes de conectar a rede.
------------------------------------------------
'''


def fail(message):
    raise ValueError(message)


def path_at(root, relative, required=True):
    path = root / relative
    if not path.exists():
        if path.is_symlink():
            fail(f'Dangling or unsafe media symlink: {relative}')
        if required:
            fail(f'Missing media path: {relative}')
        return None
    # Refuse symlinks out of staging; do not edit host paths through links.
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        fail(f'Unsafe media path: {relative}')
    return resolved


def read(root, relative, required=True):
    path = path_at(root, relative, required)
    return None if path is None else path.read_text(encoding='utf-8')


def one(text, before, after, label):
    if text.count(before) != 1:
        fail(f'Unexpected upstream content: {label}')
    return text.replace(before, after, 1)


def config_hash(text, expected_host):
    xml = ET.fromstring(text)
    system = xml.find('system')
    if system is None or system.findtext('hostname') != expected_host:
        fail('Unexpected factory hostname')
    users = [u for u in system.findall('user') if u.findtext('name') == 'root' and u.findtext('uid') == '0']
    if len(users) != 1 or not users[0].findtext('password'):
        fail('Missing unique root factory account')
    return users[0].findtext('password')


def brand_config(text, password_hash):
    if config_hash(text, 'OPNsense') != OLD_HASH:
        fail('Refusing to modify a non-factory password')
    text = one(text, '<hostname>OPNsense</hostname>', '<hostname>argws</hostname>', 'factory hostname')
    text = one(text, f'<password>{OLD_HASH}</password>', f'<password>{password_hash}</password>', 'factory password')
    assert config_hash(text, HOSTNAME) == password_hash
    # This function only receives verified factory configuration. Existing
    # appliance preferences and network data are not changed by the Transformer.
    text = one(text, '<theme>opnsense</theme>', f'<theme>{DEFAULT_THEME}</theme>', 'factory theme')
    system = ET.fromstring(text).find('system')
    if system.find('language') is None:
        text = one(text, '<hostname>argws</hostname>',
                   f'<hostname>argws</hostname>\n    <language>{DEFAULT_LANGUAGE}</language>', 'factory language')
    else:
        language = system.findtext('language') or ''
        if language not in ('', 'en_US'):
            fail('Unexpected factory language')
        before = f'<language>{language}</language>' if language else '<language/>'
        text = one(text, before, f'<language>{DEFAULT_LANGUAGE}</language>', 'factory language')
    # Only factory configuration is changed. Do not issue DHCP leases or RAs.
    def disable_dnsmasq(match):
        section = match.group(0)
        section = re.sub(r'<enable>1</enable>', '<enable>0</enable>', section, count=1)
        return re.sub(r'<enable_ra>1</enable_ra>', '<enable_ra>0</enable_ra>', section)
    text = re.sub(r'<dnsmasq>.*?</dnsmasq>', disable_dnsmasq, text, flags=re.S)
    # NTP is operational traffic, not telemetry. Avoid branded NTP pool names.
    text = text.replace('.opnsense.pool.ntp.org', '.pool.ntp.org')
    config = ET.fromstring(text)
    verify_safe_defaults(config)
    return text


def verify_safe_defaults(config):
    if config.findtext('theme') != DEFAULT_THEME or config.findtext('system/language') != DEFAULT_LANGUAGE:
        fail('Factory ARGWS theme and pt_BR language required')
    dnsmasq = config.find('dnsmasq')
    if dnsmasq is not None:
        if dnsmasq.findtext('enable') != '0' or dnsmasq.findtext('dhcp/enable_ra') not in (None, '', '0'):
            fail('Factory Dnsmasq/DHCP/RA must be disabled')
    for section in ('dhcpd', 'dhcpdv6'):
        for interface in config.findall(section + '/*'):
            if interface.find('enable') is not None and interface.findtext('enable') != '0':
                fail('Unexpected enabled legacy DHCP server')
    proxy = config.find('OPNsense/proxy/general/enabled')
    if proxy is not None and proxy.text != '0':
        fail('Factory proxy must be disabled')



def brand_loader(text):
    text = one(text, 'loader_brand="opnsense"', 'loader_brand="argws"', 'loader brand')
    text = one(text, 'loader_logo="hourglass"', 'loader_logo="argws"', 'loader logo')
    text = one(text, 'loader_menu_title=""', 'loader_menu_title="ARGWS Firewall"', 'loader menu title')
    if re.search(r'^autoboot_delay=', text, re.M):
        text = re.sub(r'^autoboot_delay=.*$', 'autoboot_delay="15"', text, flags=re.M)
    else:
        text += '\nautoboot_delay="15"\n'
    return text.replace(OLD_LABEL, LABEL)


def brand_core(text):
    data = json.loads(text)
    if data.get('product_name') != 'OPNsense':
        fail('Unexpected upstream core product_name')
    # Only presentation metadata is changed; package identity, update mirrors,
    # signing configuration and real copyright holders remain unmodified.
    for key in REQUIRED_PRESENTATION:
        if key not in data:
            fail(f'Missing product presentation field: {key}')
    for key, value in PRESENTATION_FIELDS.items():
        if key not in data:
            continue
        pattern = r'("' + re.escape(key) + r'"\s*:\s*)"(?:[^"\\]|\\.)*"'
        text, count = re.subn(pattern, lambda m: m.group(1) + json.dumps(value), text)
        if count != 1:
            fail(f'Ambiguous core metadata field: {key}')
    updated = json.loads(text)
    if any(updated[k] != v for k, v in data.items() if k not in PRESENTATION_FIELDS):
        fail('Unexpected core metadata change')
    verify_core(updated)
    return text


def verify_core(data):
    for key in REQUIRED_PRESENTATION:
        if data.get(key) != PRESENTATION_FIELDS[key]:
            fail(f'Incorrect product presentation field: {key}')
    for key, expected in PRESENTATION_FIELDS.items():
        if key in data and data[key] != expected:
            fail(f'Incorrect product presentation field: {key}')


def installer_paths(root):
    base = root / INSTALLER
    if not base.is_dir() or not base.resolve().is_relative_to(root):
        fail('Installer directory missing')
    return [p.relative_to(root).as_posix() for p in sorted(base.iterdir())
            if p.name.startswith('opnsense') and p.is_file()]


def apply(root, password_hash):
    if not BCRYPT.fullmatch(password_hash) or password_hash == OLD_HASH:
        fail('Expected a new bcrypt factory password hash')
    changes = {}
    changes[LOADER] = brand_loader(read(root, LOADER))
    changes[LOADER_CHUNK] = brand_loader(read(root, LOADER_CHUNK))
    if path_at(root, GRAPHICS, False) is not None:
        fail('Unexpected existing ARGWS loader artwork')
    changes[GRAPHICS] = GRAPHIC_TEXT
    changes[CORE] = brand_core(read(root, CORE))
    # The live greeting reads product_name, but a literal here makes the brand
    # unambiguous even if the upstream version descriptor changes.
    live = read(root, LIVE)
    changes[LIVE] = one(live, '$namex = product::getInstance()->name();', '$namex = "ARGWS Firewall";', 'live greeting')
    changes[SYSTEM_INC] = one(read(root, SYSTEM_INC), FIRMWARE_LOG_OLD, FIRMWARE_LOG_NEW, 'firmware repository display label')
    motd = read(root, MOTD)
    if 'Hello, this is OPNsense' not in motd:
        fail('Unexpected MOTD template')
    changes[MOTD] = MOTD_TEXT
    # The DVD label is generated by makefs and must agree with /etc/fstab.
    changes['etc/fstab'] = one(read(root, 'etc/fstab'), '/dev/iso9660/' + OLD_LABEL, '/dev/iso9660/' + LABEL, 'DVD label')
    for relative in CONFIG_PATHS:
        text = read(root, relative, relative == DEFAULT_CONFIG)
        if text is not None:
            changes[relative] = brand_config(text, password_hash)
    installers = installer_paths(root)
    for relative in installers:
        text = read(root, relative)
        if '"OPNsense Installer"' in text:
            changes[relative] = text.replace('"OPNsense Installer"', '"ARGWS Firewall Installer"')
    if not any(p.startswith(INSTALLER + '/') for p in changes):
        fail('No installer UI strings found')
    # Resolve all existing paths before writing; allow an alias to the same config.
    for relative, content in changes.items():
        target = path_at(root, relative, relative != GRAPHICS)
        if target is None:
            target = root / relative
            if target.parent.resolve() != target.parent or not target.parent.is_dir():
                fail('Unsafe artwork path')
        target.write_text(content, encoding='utf-8')
    return verify(root, password_hash)


def verify(root, password_hash=None):
    expected = {LOADER, LOADER_CHUNK, GRAPHICS, CORE, LIVE, MOTD, SYSTEM_INC, 'etc/fstab'}
    for path in (LOADER, LOADER_CHUNK):
        text = read(root, path)
        for setting in ('loader_brand="argws"', 'loader_logo="argws"', 'loader_menu_title="ARGWS Firewall"'):
            if text.count(setting) != 1:
                fail(f'Loader setting missing: {path}: {setting}')
        if 'loader_brand="opnsense"' in text or 'loader_logo="hourglass"' in text:
            fail('Old loader artwork remains selected')
    if read(root, GRAPHICS) != GRAPHIC_TEXT:
        fail('Loader artwork differs')
    verify_core(json.loads(read(root, CORE)))
    if '$namex = "ARGWS Firewall";' not in read(root, LIVE) or read(root, MOTD) != MOTD_TEXT:
        fail('Incorrect greeting')
    if FIRMWARE_LOG_NEW not in read(root, SYSTEM_INC):
        fail('Firmware repository display label differs')
    fstab = read(root, 'etc/fstab')
    if '/dev/iso9660/' + LABEL not in fstab or OLD_LABEL in fstab:
        fail('DVD volume and fstab mismatch')
    for relative in CONFIG_PATHS:
        text = read(root, relative, relative == DEFAULT_CONFIG)
        if text is None:
            continue
        verify_safe_defaults(ET.fromstring(text))
        value = config_hash(text, HOSTNAME)
        if not BCRYPT.fullmatch(value) or value == OLD_HASH or (password_hash is not None and value != password_hash):
            fail('Factory credential mismatch')
        expected.add(relative)
    branded = []
    for relative in installer_paths(root):
        text = read(root, relative)
        if '"OPNsense Installer"' in text:
            fail(f'Old installer title: {relative}')
        if '"ARGWS Firewall Installer"' in text:
            branded.append(relative)
    if not branded:
        fail('No branded installer dialogs')
    expected.update(branded)
    return {'product': NAME, 'hostname': HOSTNAME + '.internal', 'volume': LABEL,
            'files': {p: hashlib.sha256(path_at(root, p).read_bytes()).hexdigest() for p in sorted(expected)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['apply', 'verify'])
    parser.add_argument('root', type=Path)
    parser.add_argument('--hash-file', type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if root == Path('/') or not root.is_dir():
        fail('A disposable staging root is mandatory')
    password_hash = args.hash_file.read_text().strip() if args.hash_file else None
    if args.action == 'apply' and not password_hash:
        fail('A bcrypt hash generated by the staged PHP runtime is required')
    print(json.dumps(apply(root, password_hash) if args.action == 'apply' else verify(root, password_hash), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()


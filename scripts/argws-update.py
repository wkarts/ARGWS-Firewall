#!/usr/bin/env python3
"""ARGWS release client: explicit, signed Transformer artifact discovery/download.
Never runs an installer, starts a service, changes configuration or sends diagnostics.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import tempfile
import urllib.parse
import urllib.request

REPO = 'https://github.com/wkarts/ARGWS-Firewall/releases/download/'
HOSTS = {'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'}
VERSION = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)')
ASSET = re.compile(r'ARGWS-Firewall-Transformer-[0-9]+\.[0-9]+\.[0-9]+(?:-dev)?\.tar\.gz')
HEX = re.compile(r'[a-f0-9]{64}')
MAX_ARTIFACT = 64 * 1024 * 1024
MAX_MANIFEST = 64 * 1024
PROFILES = {'26.7', '26.7.11'}


def version_key(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ValueError('Invalid ARGWS version; expected X.Y.Z')
    return tuple(map(int, value.split('.')))


def url_ok(url):
    parsed = urllib.parse.urlsplit(url)
    return parsed.scheme == 'https' and parsed.hostname in HOSTS and parsed.port in (None, 443) and not parsed.username and not parsed.password


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not url_ok(newurl):
            raise ValueError('Untrusted release redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get_bytes(url, limit):
    if not url.startswith(REPO) or not url_ok(url):
        raise ValueError('Unexpected release URL')
    # No inherited HTTP proxy or credentials; no machine ID, no reporting endpoints.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect(),
                                        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    with opener.open(urllib.request.Request(url, headers={'User-Agent': 'ARGWS-Firewall-Update/1'}), timeout=30) as response:
        if not url_ok(response.geturl()):
            raise ValueError('Unexpected final host')
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Release asset exceeds size limit')
    return data


def verify_signature(manifest, signature, public_key):
    if not public_key.is_file() or public_key.is_symlink():
        raise ValueError('Provision a trusted ARGWS public signing key independently')
    with tempfile.TemporaryDirectory(prefix='argws-update-') as tmp:
        p = Path(tmp)
        (p/'manifest').write_bytes(manifest)
        (p/'signature').write_bytes(signature)
        subprocess.run(['openssl', 'dgst', '-sha256', '-verify', str(public_key),
                        '-signature', str(p/'signature'), str(p/'manifest')],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def validate_manifest(raw, expected_tag, installed, upstream, now=None):
    m = json.loads(raw)
    fields = {'schema','kind','tag','version','profiles','asset','sha256','size','expires_utc'}
    if not isinstance(m, dict) or set(m) != fields or m['schema'] != 1 or m['kind'] != 'transformer':
        raise ValueError('Invalid update manifest schema')
    if m['tag'] != expected_tag or expected_tag != 'argws-update-v' + m['version'] + '-candidate':
        raise ValueError('Unexpected signed release tag')
    if version_key(m['version']) <= version_key(installed):
        raise ValueError('Version not newer than the installed Transformer')
    if not isinstance(m['profiles'], list) or not m['profiles'] or any(x not in PROFILES for x in m['profiles']) or upstream not in m['profiles']:
        raise ValueError('Incompatible base version')
    if not isinstance(m['asset'], str) or not ASSET.fullmatch(m['asset']) or m['asset'] not in (
        'ARGWS-Firewall-Transformer-' + m['version'] + '.tar.gz',
        'ARGWS-Firewall-Transformer-' + m['version'] + '-dev.tar.gz'):
        raise ValueError('Unexpected asset name')
    if not isinstance(m['sha256'], str) or not HEX.fullmatch(m['sha256']):
        raise ValueError('Invalid artifact digest')
    if type(m['size']) is not int or not 0 < m['size'] <= MAX_ARTIFACT:
        raise ValueError('Invalid artifact size')
    if not isinstance(m['expires_utc'], str):
        raise ValueError('Invalid expiration')
    expires = dt.datetime.strptime(m['expires_utc'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
    now = now or dt.datetime.now(dt.timezone.utc)
    if expires <= now or expires > now + dt.timedelta(days=90):
        raise ValueError('Expired or invalid manifest lifetime')
    return m


def download(manifest, output, get=get_bytes):
    path = output / manifest['asset']
    if not output.is_dir():
        raise ValueError('Existing download directory required')
    data = get(REPO + manifest['tag'] + '/' + manifest['asset'], manifest['size'])
    if len(data) != manifest['size'] or hashlib.sha256(data).hexdigest() != manifest['sha256']:
        raise ValueError('Artifact digest/size mismatch')
    # Only expose verified bytes and never overwrite an existing file.
    with tempfile.NamedTemporaryFile(dir=output, prefix='.argws-', delete=False) as f:
        name = f.name
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.link(name, path)
        finally:
            os.unlink(name)
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['check','download'])
    p.add_argument('--tag', required=True, help='Explicit immutable candidate release tag')
    p.add_argument('--installed', required=True, help='Current ARGWS Transformer X.Y.Z')
    p.add_argument('--upstream', choices=sorted(PROFILES), required=True)
    p.add_argument('--key', type=Path, required=True, help='Independently provisioned public key')
    p.add_argument('--output', type=Path, default=Path.cwd())
    a = p.parse_args()
    if not re.fullmatch(r'argws-update-v[0-9]+\.[0-9]+\.[0-9]+-candidate', a.tag):
        p.error('Expected argws-update-vX.Y.Z-candidate')
    if not a.key.is_file() or a.key.is_symlink():
        p.error('Trusted public key required before contacting GitHub')
    try:
        root=REPO+a.tag+'/'
        raw=get_bytes(root+'argws-update.json',MAX_MANIFEST)
        sig=get_bytes(root+'argws-update.sig',8192)
        verify_signature(raw,sig,a.key)
        m=validate_manifest(raw,a.tag,a.installed,a.upstream)
        print(json.dumps(m,ensure_ascii=False,indent=2))
        if a.action=='download':
            print('Verified artifact:',download(m,a.output))
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        p.exit(2,'Update refused: '+str(e)+'\n')


if __name__ == '__main__':
    main()

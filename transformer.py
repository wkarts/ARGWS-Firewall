#!/usr/bin/env python3
"""ARGWS Firewall Transformer — perfil experimental, sem rede ou envio de dados."""
import argparse
import base64
import binascii
import contextlib
import datetime as dt
import hashlib
import json
import os
import platform
import re
import stat
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from pathlib import Path

BASE = Path(__file__).resolve().parent
PKG = '/usr/local/sbin/pkg-static'
ETPRO = 'os-etpro-telemetry'
ETPRO_PATHS = (
    '/usr/local/opnsense/scripts/etpro_telemetry',
    '/usr/local/etc/cron.d/etpro-telemetry.cron',
    '/etc/cron.d/etpro-telemetry.cron',
)
# Installed extensions require independent privacy review; never delete automatically.
REVIEW_PACKAGES = re.compile(r'telemetry|zenarmor|sensei|crowdsec|telegraf|collectd|netdata', re.I)

MANIFEST = BASE / 'payload' / 'manifest.json'
SIG = re.compile(r'^[0-9a-f]{64}$')
TXN = re.compile(r'^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}$')

def digest(data):
    return hashlib.sha256(data).hexdigest()

def safe_path(root, relative):
    parts = Path(relative.lstrip('/')).parts
    if not parts or any(p in ('.', '..') for p in parts):
        raise ValueError('Caminho inválido')
    candidate = root
    for part in parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ValueError(f'Link simbólico recusado: {candidate}')
    return candidate

def payload_bytes(e):
    encoding=e.get('content_encoding','utf-8')
    if encoding=='base64':
        return base64.b64decode(e['content'],validate=True)
    if encoding=='utf-8':
        return e['content'].encode('utf-8')
    raise ValueError('Codificação inválida')

def load_profile(version=None):
    profiles={'26.7.11':MANIFEST,'26.7':BASE/'payload'/'manifest-26.7.json'}
    version=version or '26.7.11'
    if version not in profiles:
        raise ValueError(f'Perfil não suportado: {version}')
    m = json.loads(profiles[version].read_text(encoding="utf-8"))
    if m['upstream_version']!=version:
        raise ValueError('Versão do manifesto incompatível')
    if m['schema'] != 1 or not m['files']:
        raise ValueError('Manifesto inválido')
    paths = set()
    for e in m['files']:
        path = e['path']
        if not path.startswith('/usr/local/') or path in paths or not SIG.fullmatch(e['before']) or not SIG.fullmatch(e['after']):
            raise ValueError('Entrada inválida no manifesto')
        if any(not SIG.fullmatch(h) for h in e.get('previous', [])) or digest(payload_bytes(e)) != e['after']:
            raise ValueError(f'Payload corrompido: {path}')
        paths.add(path)
    return m

def pkg_installed(name):
    r = subprocess.run([PKG, 'info', '-e', name], capture_output=True, check=False)
    if r.returncode not in (0, 1):
        raise RuntimeError('Não foi possível consultar o banco de pacotes')
    return r.returncode == 0

def target_check(root, profile, write=False):
    if root == Path('/'):
        if platform.system() != 'FreeBSD':
            raise ValueError('Sistema real exige FreeBSD / OPNsense')
        if write and os.geteuid() != 0:
            raise PermissionError('A mutação exige root')
        if not Path(PKG).is_file():
            raise ValueError('pkg-static não encontrado')
        actual = subprocess.check_output([PKG, 'query', '%v', 'opnsense'], text=True).strip()
        if actual != profile['upstream_version']:
            raise ValueError(f'Versão incompatível: {actual}; esperado {profile["upstream_version"]}')
    elif not root.is_dir():
        raise ValueError('Raiz de fixture inexistente')

def states(root, profile):
    result = []
    for e in profile['files']:
        f = safe_path(root,e['path'])
        if not f.is_file():
            raise ValueError(f'Arquivo ausente: {e["path"]}')
        h = digest(f.read_bytes())
        state = 'original' if h == e['before'] else 'argws' if h == e['after'] else 'anterior' if h in e.get('previous',[]) else 'divergente'
        result.append((e,f,state))
    return result

def package_names(root):
    if root == Path('/'):
        cmd=[PKG,'query','%n']
    else:
        raise ValueError('Inventário de pacotes depende de sistema real')
    return subprocess.check_output(cmd,text=True).splitlines()

def privacy_status(root, packages=None):
    if packages is None and root == Path('/'):
        packages=package_names(root)
    residues=[p for p in ETPRO_PATHS if safe_path(root,p).exists()]
    return {'etpro_instalado': ETPRO in packages if packages is not None else None,
            'residuos_etpro':residues,
            'extensoes_para_revisao':sorted(p for p in (packages or []) if REVIEW_PACKAGES.search(p) and p!=ETPRO),
            'inventario_real':packages is not None}

def audit(root, profile, strict=False, packages=None):
    status = [{'arquivo': e['path'], 'estado': s} for e,_,s in states(root,profile)]
    privacy=privacy_status(root,packages)
    print(json.dumps({'perfil':profile['upstream_version'],'release':profile['release'],'arquivos':status,**privacy,
                      'nota':'Auditoria dos alvos do perfil, não certifica ausência global de telemetria.'},ensure_ascii=False,indent=2))
    bad=any(x['estado']=='divergente' or (strict and x['estado']!='argws') for x in status)
    bad=bad or privacy['etpro_instalado'] or privacy['residuos_etpro']
    if strict: bad=bad or privacy['extensoes_para_revisao']
    return 1 if bad else 0

def discover(root):
    """Inventário estático de potenciais comunicações. Nunca imprime parâmetros ou dados."""
    roots = ('/usr/local/opnsense','/usr/local/www','/etc/cron.d','/usr/local/etc/cron.d','/usr/local/etc/rc.d','/etc/rc.d','/usr/local/share')
    url_pattern = re.compile(r'https?://[^\s<>"\']+',re.I)
    patterns = re.compile(r'telemetry|analytics|crash_report|send_heartbeat|metrics_export|usage_report|phone_home|sentry|tracking',re.I)
    results=[]; skipped=0; scanned=0
    for item in roots:
        base=safe_path(root,item)
        if not base.is_dir(): continue
        for current,dirs,names in os.walk(base,followlinks=False):
            dirs[:]=[d for d in dirs if not (Path(current)/d).is_symlink()]
            for name in names:
                f=Path(current)/name
                try:
                    if f.is_symlink() or not f.is_file() or f.stat().st_size>2*1024*1024:
                        skipped+=1; continue
                    data=f.read_bytes()
                    if b'\x00' in data:
                        skipped+=1; continue
                    text=data.decode('utf-8')
                    scanned+=1
                except (OSError,UnicodeError):
                    skipped+=1; continue
                terms=sorted(set(x.lower() for x in patterns.findall(text)))
                hosts=set()
                for hit in url_pattern.findall(text):
                    try:
                        host=urlsplit(hit).hostname
                        if host and re.fullmatch(r'[A-Za-z0-9.:-]+',host):
                            hosts.add(host.lower())
                    except ValueError: pass
                if terms or hosts:
                    results.append({'arquivo':'/'+str(f.relative_to(root)),'indicadores':terms,'hosts':sorted(hosts)})
    print(json.dumps({'arquivos_lidos':scanned,'arquivos_ignorados':skipped,'resultados':results,
        'nota':'Indícios estáticos; não comprovam envio, não abrangem binários ou tráfego em execução. Nenhum dado é transmitido.'},
        ensure_ascii=False,indent=2))
    return 0

def atomic_write(path, content, metadata):
    fd, tmp = tempfile.mkstemp(prefix='.argws-', dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as out:
            if os.geteuid()==0:
                os.fchown(out.fileno(),metadata.st_uid,metadata.st_gid)
            os.fchmod(out.fileno(),stat.S_IMODE(metadata.st_mode))
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        if path.is_symlink():
            raise ValueError(f'Link simbólico recusado: {path}')
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

@contextlib.contextmanager
def lock(root):
    directory=safe_path(root,'/var/db/argws-transformer')
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    if directory.stat().st_mode & 0o077:
        raise ValueError('Diretório de estado deve ser privado (0700)')
    f=directory/'lock'
    fd=os.open(f,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    try: yield directory
    finally: f.unlink()

def validate_php(root,changes):
    if root != Path('/'): return
    php = '/usr/local/bin/php'
    for e,_ in changes:
        if not e['path'].endswith(('.php','.inc')): continue
        with tempfile.NamedTemporaryFile(prefix='argws-lint-',suffix='.php') as tmp:
            tmp.write(payload_bytes(e)); tmp.flush()
            subprocess.run([php,'-l',tmp.name],check=True)

def apply(root, profile):
    rows=states(root,profile)
    if any(s=='divergente' for _,_,s in rows):
        raise ValueError('Arquivo divergente; nenhuma alteração realizada')
    if privacy_status(root)['etpro_instalado'] or privacy_status(root)['residuos_etpro']:
        raise ValueError('ET Pro instalado. Migre regras dependentes e execute purge-etpro antes de aplicar.')
    changes=[(e,f) for e,f,s in rows if s in ('original','anterior')]
    if not changes:
        print('Nenhuma alteração: perfil já aplicado.')
        return 0
    validate_php(root,changes)
    with lock(root) as directory:
        txn=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+os.urandom(4).hex()
        folder=directory/txn
        folder.mkdir(mode=0o700)
        journal=[]
        for i,(e,f) in enumerate(changes):
            original=f.read_bytes()
            if digest(original) not in [e['before'],*e.get('previous',[])]:
                raise ValueError('Arquivo mudou após pré-verificação; abortado')
            backup=folder/f'{i}.bak'
            backup.write_bytes(original); backup.chmod(0o600)
            journal.append({'path':e['path'],'before':digest(original),'after':e['after'],'backup':backup.name})
        (folder/'journal.json').write_text(json.dumps(journal,indent=2))
        (folder/'journal.json').chmod(0o600)
        done=[]
        try:
            for (e,f),j in zip(changes,journal):
                if digest(f.read_bytes())!=j['before']:
                    raise ValueError('Alteração concorrente; compensando')
                atomic_write(f,payload_bytes(e),f.stat())
                done.append((f,j))
                if digest(f.read_bytes()) != e['after']:
                    raise RuntimeError('Falha de integridade após gravação')
        except Exception:
            for f,j in reversed(done):
                if digest(f.read_bytes()) == j['after']:
                    atomic_write(f,(folder/j['backup']).read_bytes(),f.stat())
            raise
        print(f'Aplicado. Transação: {txn}. Reinício da interface web e homologação são necessários.')
    return 0

def rollback(root, profile, txn):
    if not TXN.fullmatch(txn):
        raise ValueError('Identificador de transação inválido')
    with lock(root) as directory:
        folder=safe_path(root,f'/var/db/argws-transformer/{txn}')
        journal=json.loads((folder/'journal.json').read_text())
        index={e['path']:e for e in profile['files']}
        rows=[]
        for j in journal:
            e=index[j['path']]
            if j['before'] not in [e['before'],*e.get('previous',[])] or j['after']!=e['after'] or not re.fullmatch(r'\d+\.bak',j['backup']):
                raise ValueError('Registro de rollback inválido')
            f=safe_path(root,j['path'])
            b=folder/j['backup']
            if b.is_symlink() or digest(b.read_bytes())!=j['before'] or digest(f.read_bytes())!=e['after']:
                raise ValueError(f'Rollback recusado por divergência: {j["path"]}')
            rows.append((f,b,e,j))
        done=[]
        try:
            for f,b,e,j in reversed(rows):
                atomic_write(f,b.read_bytes(),f.stat())
                done.append((f,e,j))
        except Exception:
            for f,e,j in reversed(done):
                if digest(f.read_bytes())==j['before']:
                    atomic_write(f,payload_bytes(e),f.stat())
            raise
    print('Rollback concluído. Atenção: o código de diagnóstico externo original foi restaurado; não utilizar em produção sem nova revisão.')
    return 0

def purge_etpro(root):
    if root!=Path('/'):
        raise ValueError('A remoção de pacotes é exclusiva de um ambiente real')
    if not pkg_installed(ETPRO):
        print('ET Pro não instalado.'); return 0
    print('Antes de confirmar, verifique que as regras ET Pro foram migradas e que a lista de remoção não contém dependências críticas.',flush=True)
    subprocess.run([PKG,'delete','-n',ETPRO],check=True)
    # Mantém a confirmação interativa do gerenciador. Sem force, sem -y.
    subprocess.run([PKG,'delete',ETPRO],check=True)
    if pkg_installed(ETPRO):
        raise RuntimeError('ET Pro permanece instalado')
    return 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile',choices=['26.7','26.7.11'],help='Perfil de origem; em sistema real detectado automaticamente')
    parser.add_argument('--root',default='/',help='Raiz alternativa somente para testes de arquivos')
    parser.add_argument('--confirm',action='store_true',help='Confirma mutação local; exige janela de manutenção')
    parser.add_argument('action',choices=['audit','verify','discover','apply','rollback','purge-etpro'])
    parser.add_argument('transaction',nargs='?')
    args=parser.parse_args()
    root=Path(args.root).resolve()
    version=args.profile
    if version is None and root==Path('/') and args.action!='discover' and platform.system()=='FreeBSD':
        version=subprocess.check_output([PKG,'query','%v','opnsense'],text=True).strip()
    m=load_profile(version)
    write=args.action not in ('audit','verify','discover')
    if write and not args.confirm:
        raise ValueError('Use --confirm somente após revisar a auditoria e criar backup/snapshot')
    if args.action=='discover':
        if root==Path('/') and platform.system()!='FreeBSD': raise ValueError('Inventário real exige FreeBSD')
        return discover(root)
    target_check(root,m,write)
    if args.action in ('audit','verify'): return audit(root,m,strict=args.action=='verify')
    if args.action=='apply': return apply(root,m)
    if args.action=='purge-etpro': return purge_etpro(root)
    return rollback(root,m,args.transaction or '')

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,KeyError,RuntimeError,binascii.Error,subprocess.SubprocessError) as exc:
        print(f'ARGWS: {exc}',file=sys.stderr)
        sys.exit(2)

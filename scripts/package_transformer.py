"""Build the standalone local Transformer, with no upstream original fixtures or secrets."""
import gzip
import hashlib
import pathlib
import tarfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'dist'
NAME='ARGWS-Firewall-Transformer-0.3.4-dev.tar.gz'
FILES=['transformer.py','scripts/argws-update.py','docs/FIRMWARE.md','docs/RECURSOS.md','README.md','scripts/install.sh','docs/OPNsense-LICENSE.txt','docs/AUDITORIA.md',
       'payload/manifest.json','payload/manifest-26.7.json','branding/icon.svg','branding/logo-light.svg','branding/logo-dark.svg','branding/theme.css','branding/palette-light.css','branding/palette-dark.css','branding/install_themes.py','branding/preview.html','docs/TEMAS.md','LICENSE']

def package():
    OUT.mkdir(exist_ok=True)
    dest=OUT/NAME
    with dest.open('wb') as stream, gzip.GzipFile(filename='',mode='wb',fileobj=stream,mtime=0) as gz, tarfile.open(mode='w',fileobj=gz) as archive:
        for name in sorted(FILES):
            src=ROOT/name
            info=archive.gettarinfo(str(src),arcname=f'argws-firewall/{name}')
            info.uid=info.gid=0
            info.uname=info.gname='root'
            info.mtime=0
            info.mode=0o755 if name.endswith(('.py','.sh')) else 0o644
            with src.open('rb') as f: archive.addfile(info,f)
    (OUT/(NAME+'.sha256')).write_text(hashlib.sha256(dest.read_bytes()).hexdigest()+'  '+NAME+'\n')
    print(dest)

if __name__=='__main__': package()


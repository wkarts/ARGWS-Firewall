import json
import base64
import hashlib
import pathlib
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

BASE=pathlib.Path(__file__).resolve().parents[1]
PROFILE=json.loads((BASE/'payload/manifest.json').read_text())
FIXTURE=json.loads((BASE/'tests/upstream-fixture.json').read_text())
CLI=BASE/'transformer.py'
def fixture_bytes(c):
    return base64.b64decode(c['content']) if isinstance(c,dict) else c.encode()
def payload_bytes(e):
    return base64.b64decode(e['content']) if e.get('content_encoding')=='base64' else e['content'].encode()


class TestTransformer(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.temp.name)
        for path,content in FIXTURE.items():
            dest=self.root/path.lstrip('/')
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(fixture_bytes(content))
    def tearDown(self): self.temp.cleanup()
    def run_cli(self,*args,expected=0):
        r=subprocess.run([sys.executable,str(CLI),'--root',str(self.root),*args],capture_output=True,text=True)
        self.assertEqual(r.returncode,expected,(r.stdout,r.stderr))
        return r.stdout
    def test_apply_idempotent_and_rollback(self):
        self.run_cli('audit')
        msg=self.run_cli('--confirm','apply')
        txn=msg.split('Transação: ')[1].split('.')[0]
        for e in PROFILE['files']:
            self.assertEqual((self.root/e['path'].lstrip('/')).read_bytes(),payload_bytes(e))
        self.assertIn('já aplicado',self.run_cli('--confirm','apply'))
        self.run_cli('audit')
        self.run_cli('--confirm','rollback',txn)
        for path,c in FIXTURE.items():
            self.assertEqual((self.root/path.lstrip('/')).read_bytes(),fixture_bytes(c))
    def test_drift_blocks_all_writes(self):
        path=next(iter(FIXTURE))
        f=self.root/path.lstrip('/')
        f.write_text('conteudo inesperado')
        self.run_cli('--confirm','apply',expected=2)
        for p,c in FIXTURE.items():
            self.assertEqual((self.root/p.lstrip('/')).read_bytes(),b'conteudo inesperado' if p==path else fixture_bytes(c))
    def test_verify_requires_every_target(self):
        self.run_cli('verify',expected=1)
        self.run_cli('--confirm','apply')
        self.run_cli('verify')
        path=self.root/'usr/local/opnsense/scripts/etpro_telemetry'
        path.mkdir(parents=True)
        self.run_cli('verify',expected=1)
        self.run_cli('--confirm','apply',expected=2)
    def test_upstream_and_payload_integrity(self):
        for e in PROFILE['files']:
            original=fixture_bytes(FIXTURE[e['path']])
            self.assertEqual(hashlib.sha256(original).hexdigest(),e['before'])
            self.assertEqual(hashlib.sha1(b'blob '+str(len(original)).encode()+b'\0'+original).hexdigest(),e['upstream_git_blob'])
            self.assertEqual(hashlib.sha256(payload_bytes(e)).hexdigest(),e['after'])
    def test_captive_portal_authentication_preserved(self):
        e=next(e for e in PROFILE['files'] if e['path'].endswith('htdocs_default/index.html'))
        for route in ('logon','logoff','status'):
            self.assertIn('/api/captiveportal/access/'+route+'/',e['content'])
        self.assertNotIn('https://deciso.com',e['content'])
        self.assertIn('ARGWS Firewall',e['content'])
    def test_binary_favicons(self):
        for e in PROFILE['files']:
            if e['path'].endswith('.png'): self.assertTrue(payload_bytes(e).startswith(b'\x89PNG\r\n\x1a\n'))
            if e['path'].endswith('.ico'): self.assertTrue(payload_bytes(e).startswith(b'\x00\x00\x01\x00'))
    def test_requires_confirmation(self):
        self.run_cli('apply',expected=2)
    def test_crash_uploader_removed_local_diagnostics_remain(self):
        e=next(e for e in PROFILE['files'] if e['path'].endswith('crash_reporter.php'))
        c=e['content']
        for needle in ('upload_crash_report','curl_exec','crash.opnsense.org','value="yes"'):
            self.assertNotIn(needle,c)
        self.assertIn("has_crash_report()",c)
        self.assertIn("PHP Errors",c)
        self.assertIn("dmesg.boot",c)
    def test_discovery_does_not_emit_url_credentials_or_query(self):
        f=self.root/'usr/local/www/example.php'
        f.write_text('https://user:secret@sample.invalid/endpoint?key=private-value telemetry')
        result=self.run_cli('discover')
        self.assertIn('sample.invalid',result)
        self.assertNotIn('secret@',result)
        self.assertNotIn('private-value',result)

    def test_svg_files_well_formed(self):
        for e in PROFILE['files']:
            if e['path'].endswith('.svg'): ET.fromstring(e['content'])
    def test_symlink_refused(self):
        f=self.root/next(iter(FIXTURE)).lstrip('/')
        f.unlink(); f.symlink_to('/etc/passwd')
        self.run_cli('--confirm','apply',expected=2)
    def test_rollback_drift_refused(self):
        msg=self.run_cli('--confirm','apply')
        txn=msg.split('Transação: ')[1].split('.')[0]
        f=self.root/next(iter(FIXTURE)).lstrip('/')
        f.write_text('alterado')
        self.run_cli('--confirm','rollback',txn,expected=2)
        self.assertEqual(f.read_text(),'alterado')

if __name__=='__main__': unittest.main()

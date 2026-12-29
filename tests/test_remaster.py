import base64
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
PROFILE=json.loads((ROOT/'payload/manifest-26.7.json').read_text())
FIXTURE=json.loads((ROOT/'tests/upstream-fixture.json').read_text())
FIXTURE.update(json.loads((ROOT/'tests/upstream-fixture-26.7.json').read_text()))
spec=importlib.util.spec_from_file_location('check_boot_catalog',ROOT/'iso/check_boot_catalog.py')
boot=importlib.util.module_from_spec(spec);spec.loader.exec_module(boot)

class TestRemaster(unittest.TestCase):
    def test_base_profile_integrity(self):
        for entry in PROFILE['files']:
            c=FIXTURE[entry['path']]
            raw=base64.b64decode(c['content']) if isinstance(c,dict) else c.encode()
            p=base64.b64decode(entry['content']) if entry.get('content_encoding')=='base64' else entry['content'].encode()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),entry['before'])
            self.assertEqual(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),entry['upstream_git_blob'])
            self.assertEqual(hashlib.sha256(p).hexdigest(),entry['after'])
    def test_base_apply_verify_and_rollback(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            for path,c in FIXTURE.items():
                dest=root/path.lstrip('/');dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(base64.b64decode(c['content']) if isinstance(c,dict) else c.encode())
            cli=[sys.executable,str(ROOT/'transformer.py'),'--root',t]
            r=subprocess.run(cli+['--profile','26.7.11','--confirm','apply'],capture_output=True)
            self.assertEqual(r.returncode,2)
            r=subprocess.run(cli+['--profile','26.7','--confirm','apply'],capture_output=True,text=True,check=True)
            txn=r.stdout.split('Transação: ')[1].split('.')[0]
            subprocess.run(cli+['--profile','26.7','verify'],capture_output=True,check=True)
            subprocess.run(cli+['--profile','26.7','--confirm','rollback',txn],capture_output=True,check=True)
            for e in PROFILE['files']:
                self.assertEqual(hashlib.sha256((root/e['path'].lstrip('/')).read_bytes()).hexdigest(),e['before'])
    def test_boot_catalog(self):
        good='El Torito boot img :   1  BIOS  y   none  0x0000  0x00  4  22\nEl Torito boot img :   2  UEFI  y   none  0x0000  0x00  4096  48\n'
        self.assertEqual(boot.check(good),{'BIOS','UEFI'})
        with self.assertRaises(ValueError): boot.check(good.splitlines()[0])
        with self.assertRaises(ValueError): boot.check(good.replace('UEFI  y','UEFI  n'))

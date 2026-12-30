import datetime as dt
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('argws_update', ROOT/'scripts/argws-update.py')
update=importlib.util.module_from_spec(spec);spec.loader.exec_module(update)
NOW=dt.datetime(2026,12,29,tzinfo=dt.timezone.utc)
DATA=b'candidate archive fixture'
TAG='argws-update-v0.3.2-candidate'

def manifest():
    return {'schema':1,'kind':'transformer','tag':TAG,'version':'0.3.2','profiles':['26.7','26.7.11'],
            'asset':'ARGWS-Firewall-Transformer-0.3.2-dev.tar.gz','sha256':hashlib.sha256(DATA).hexdigest(),
            'size':len(DATA),'expires_utc':'2027-01-28T00:00:00Z'}

class TestUpdate(unittest.TestCase):
    def validate(self,m,installed='0.3.1',upstream='26.7'):
        return update.validate_manifest(json.dumps(m).encode(),TAG,installed,upstream,NOW)

    def test_compatible_manifest(self):
        self.assertEqual(self.validate(manifest()),manifest())

    def test_reject_replay_downgrade_or_incompatible(self):
        for installed,upstream in [('0.3.2','26.7'),('0.4.0','26.7'),('0.3.1','27.1')]:
            with self.assertRaises(ValueError):self.validate(manifest(),installed,upstream)

    def test_reject_expired_and_path_traversal(self):
        for key,val in [('expires_utc','2026-12-28T00:00:00Z'),('asset','../../etc/passwd'),
                        ('sha256','not-a-hash'),('tag','other'),('size',100*1024*1024)]:
            m=manifest();m[key]=val
            with self.assertRaises(ValueError):self.validate(m)

    def test_download_only_verified_and_no_overwrite(self):
        m=manifest()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with self.assertRaises(ValueError):update.download(m,root,lambda *_:b'corrupt')
            self.assertEqual(list(root.iterdir()),[])
            p=update.download(m,root,lambda *_:DATA)
            self.assertEqual(p.read_bytes(), DATA)
            with self.assertRaises(FileExistsError):update.download(m,root,lambda *_:DATA)

    def test_trusted_redirects_only(self):
        for u in ['http://github.com/','https://github.com.example.org/','https://user@github.com/','https://github.com:444/']:
            self.assertFalse(update.url_ok(u))
        self.assertTrue(update.url_ok('https://release-assets.githubusercontent.com/example'))

    def test_signature_real_openssl(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);private=root/'private.pem';public=root/'public.pem'
            subprocess.run(['openssl','genpkey','-algorithm','EC','-pkeyopt','ec_paramgen_curve:P-256','-out',str(private)],check=True,capture_output=True)
            subprocess.run(['openssl','pkey','-in',str(private),'-pubout','-out',str(public)],check=True,capture_output=True)
            raw=json.dumps(manifest()).encode();p=root/'manifest';p.write_bytes(raw);sig=root/'sig'
            subprocess.run(['openssl','dgst','-sha256','-sign',str(private),'-out',str(sig),str(p)],check=True,capture_output=True)
            update.verify_signature(raw,sig.read_bytes(),public)
            with self.assertRaises(subprocess.CalledProcessError):update.verify_signature(raw+b' ',sig.read_bytes(),public)
            with self.assertRaises(ValueError):update.verify_signature(raw,sig.read_bytes(),root/'missing.pem')

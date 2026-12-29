import hashlib
import importlib.util
import pathlib
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('check_sets',ROOT/'iso/check_sets.py')
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class TestSets(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.temp.name)
        self.checks=self.root/'verified.sha256'
        self.names=['base-26.7.11-amd64.txz','kernel-26.7.11-amd64.txz','packages-26.7.11-amd64.tar']
        lines=[]
        for name in self.names:
            p=self.root/name;p.write_bytes(name.encode())
            lines.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+name)
        self.checks.write_text('\n'.join(lines)+'\n')
    def tearDown(self): self.temp.cleanup()
    def test_valid_sets(self): mod.verify(self.root,self.checks,'26.7.11')
    def test_tampered_set(self):
        (self.root/self.names[0]).write_bytes(b'alterado')
        with self.assertRaises(ValueError): mod.verify(self.root,self.checks,'26.7.11')
    def test_wrong_version(self):
        with self.assertRaises(ValueError): mod.verify(self.root,self.checks,'26.7.10')
    def test_extra_set(self):
        (self.root/'base-26.7.10-amd64.txz').touch()
        with self.assertRaises(ValueError): mod.verify(self.root,self.checks,'26.7.11')

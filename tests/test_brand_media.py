import json
import tempfile
import unittest
from pathlib import Path
from iso import brand_media as brand

# Structurally accurate fixture; normal production hashing uses staged PHP.
NEW_HASH = '$2y$11$' + 'A' * 53
XML = f'''<?xml version="1.0"?><opnsense><system><hostname>OPNsense</hostname><domain>internal</domain><user><name>root</name><uid>0</uid><password>{brand.OLD_HASH}</password></user></system><theme>opnsense</theme><OPNsense><Firewall/></OPNsense></opnsense>'''

class TestBrandMedia(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.loader = 'loader_brand="opnsense"\nloader_logo="hourglass"\nloader_menu_title=""\n'
        files = {
            brand.LOADER: self.loader + 'kernel="kernel"\n', brand.LOADER_CHUNK: self.loader,
            brand.CORE: json.dumps({'product_name':'OPNsense','product_id':'opnsense','product_nickname':'The Road Ahead','product_version':'26.7','product_website':'https://opnsense.org/','product_copyright_url':'https://www.deciso.com/','CORE_WWW':'https://opnsense.org/','CORE_COPYRIGHT_WWW':'https://www.deciso.com/','product_copyright_owner':'Deciso B.V.','CORE_PACKAGESITE':'https://pkg.opnsense.org'}, indent=2),
            brand.LIVE: '<?php $namex = product::getInstance()->name();\n',
            brand.MOTD: 'Hello, this is OPNsense 26.7\n',
            brand.SYSTEM_INC: '<?php\n' + brand.FIRMWARE_LOG_OLD + '\n',
            brand.DEFAULT_CONFIG: XML, 'conf/config.xml': XML,
            'etc/fstab': '/dev/iso9660/OPNSENSE_INSTALL / cd9660 ro 0 0\n',
            f'{brand.INSTALLER}/opnsense': '#!/bin/sh\nbsddialog --backtitle "OPNsense Installer"\nbsdinstall opnsense-ufs\n',
        }
        for rel, value in files.items():
            p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value)
        (self.root/'boot/lua').mkdir(parents=True)
    def tearDown(self): self.directory.cleanup()
    def test_factory_branding_and_remount_verification(self):
        report=brand.apply(self.root, NEW_HASH)
        self.assertEqual(report, brand.verify(self.root, NEW_HASH))
        self.assertEqual(report['volume'], 'ARGWS_INSTALL')
        self.assertEqual(report['hostname'], 'argws.internal')
        for path in (brand.DEFAULT_CONFIG, 'conf/config.xml'):
            xml=(self.root/path).read_text()
            self.assertEqual(brand.config_hash(xml, 'argws'),NEW_HASH)
            self.assertIn('<OPNsense><Firewall/></OPNsense>',xml)
            self.assertIn('<theme>argws</theme>',xml)
            self.assertIn('<language>pt_BR</language>',xml)
        core=json.loads((self.root/brand.CORE).read_text())
        self.assertEqual(core['product_id'],'opnsense')
        self.assertEqual(core['product_website'], brand.PROJECT_URL)
        self.assertEqual(core['CORE_WWW'], brand.PROJECT_URL)
        self.assertEqual(core['product_copyright_url'], brand.LEGAL_URL)
        self.assertEqual(core['CORE_COPYRIGHT_WWW'], brand.LEGAL_URL)
        self.assertEqual(core['product_copyright_owner'], 'Deciso B.V.')
        self.assertEqual(core['CORE_PACKAGESITE'], 'https://pkg.opnsense.org')
        self.assertIn('bsdinstall opnsense-ufs',(self.root/brand.INSTALLER/'opnsense').read_text())
        self.assertIn(brand.FIRMWARE_LOG_NEW, (self.root/brand.SYSTEM_INC).read_text())
        self.assertIn('kernel="kernel"',(self.root/brand.LOADER).read_text())
    def test_refuse_existing_credentials_and_no_writes(self):
        p=self.root/brand.DEFAULT_CONFIG
        p.write_text(XML.replace(brand.OLD_HASH, NEW_HASH))
        with self.assertRaises(ValueError): brand.apply(self.root, NEW_HASH)
        self.assertEqual((self.root/brand.LOADER_CHUNK).read_text(), self.loader)
    def test_refuse_wrong_loader(self):
        (self.root/brand.LOADER_CHUNK).write_text(self.loader.replace('hourglass','unknown'))
        with self.assertRaises(ValueError): brand.apply(self.root, NEW_HASH)
    def test_verify_rejects_regression(self):
        brand.apply(self.root, NEW_HASH)
        (self.root/brand.LOADER_CHUNK).write_text(self.loader)
        with self.assertRaises(ValueError): brand.verify(self.root, NEW_HASH)
    def test_verify_rejects_external_product_link(self):
        brand.apply(self.root, NEW_HASH)
        p=self.root/brand.CORE
        p.write_text(p.read_text().replace(brand.PROJECT_URL, 'https://opnsense.org/'))
        with self.assertRaises(ValueError): brand.verify(self.root, NEW_HASH)
    def test_refuse_outside_symlink(self):
        p=self.root/brand.DEFAULT_CONFIG;p.unlink();p.symlink_to('/etc/passwd')
        with self.assertRaises(ValueError): brand.apply(self.root, NEW_HASH)


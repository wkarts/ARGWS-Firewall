import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from branding import install_themes as themes
from iso import brand_media as brand


class ThemeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name in ('opnsense', 'opnsense-dark'):
            base = self.root / themes.THEMES / name
            for rel in themes.REQUIRED:
                dest = base / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes((name + rel).encode())
            (base / 'LICENSE').write_text('License notice')
        self.catalog = self.root / themes.CATALOG
        self.catalog.parent.mkdir(parents=True)
        self.catalog.write_bytes(b'\xde\x12\x04\x95' + bytes(range(24)))

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_verify_and_idempotence(self):
        before = (self.root / themes.THEMES / 'opnsense/build/css/main.css').read_bytes()
        report = themes.install(self.root)
        self.assertEqual(report, themes.verify(self.root))
        self.assertEqual(report, themes.install(self.root))
        self.assertEqual(set(report['themes']), {'argws', 'argws-dark'})
        self.assertEqual((self.root / themes.THEMES / 'opnsense/build/css/main.css').read_bytes(), before)
        for name, (_, palette, logo) in themes.VARIANTS.items():
            base = self.root / themes.THEMES / name
            self.assertIn(themes.MARKER, (base / 'build/css/main.css').read_bytes())
            self.assertIn((themes.HERE / palette).read_bytes(), (base / 'build/css/dashboard.css').read_bytes())
            self.assertEqual((base / 'build/images/default-logo.svg').read_bytes(), (themes.HERE / logo).read_bytes())
            self.assertEqual((base / 'LICENSE').read_text(), 'License notice')

    def test_no_configs_or_services_modified(self):
        conf = self.root / 'conf/config.xml'
        conf.parent.mkdir()
        original = b'<network><lan>172.16.16.8</lan><pppoe/></network>'
        conf.write_bytes(original)
        themes.install(self.root)
        self.assertEqual(conf.read_bytes(), original)

    def test_no_partial_install_on_missing_catalog(self):
        self.catalog.unlink()
        with self.assertRaises(ValueError):
            themes.install(self.root)
        self.assertFalse((self.root / themes.THEMES / 'argws').exists())

    def test_no_partial_install_on_conflict(self):
        target = self.root / themes.THEMES / 'argws-dark'
        target.mkdir()
        (target / 'keep').write_text('unchanged')
        with self.assertRaises(ValueError):
            themes.install(self.root)
        self.assertFalse((self.root / themes.THEMES / 'argws').exists())
        self.assertEqual((target / 'keep').read_text(), 'unchanged')

    def test_missing_asset_and_symlink_refused(self):
        target = self.root / themes.THEMES / 'opnsense-dark/build/css/main.css'
        target.unlink()
        with self.assertRaises(ValueError):
            themes.install(self.root)
        target.symlink_to('/etc/passwd')
        with self.assertRaises(ValueError):
            themes.install(self.root)
        self.assertFalse((self.root / themes.THEMES / 'argws').exists())

    def test_verify_rejects_tampering(self):
        themes.install(self.root)
        (self.root / themes.THEMES / 'argws/build/css/main.css').write_text('bad')
        with self.assertRaises(ValueError):
            themes.verify(self.root)

    def test_factory_defaults_in_both_xml_forms(self):
        for language in ('', '<language>en_US</language>', '<language/>'):
            original = f'<opnsense><theme>opnsense</theme><system>{language}<hostname>OPNsense</hostname><user><name>root</name><uid>0</uid><password>{brand.OLD_HASH}</password></user></system><interfaces><lan><ipaddr>192.168.1.1</ipaddr></lan></interfaces></opnsense>'
            doc = ET.fromstring(brand.brand_config(original, '$2y$11$' + 'A'*53))
            self.assertEqual(doc.findtext('system/language'), 'pt_BR')
            self.assertEqual(doc.findtext('theme'), 'argws')
            self.assertEqual(doc.findtext('interfaces/lan/ipaddr'), '192.168.1.1')
            doc.find('theme').text = 'opnsense'
            with self.assertRaises(ValueError):
                brand.verify_safe_defaults(doc)

    def test_no_external_css(self):
        for path in ('theme.css', 'palette-light.css', 'palette-dark.css'):
            css = (themes.HERE / path).read_text()
            self.assertNotRegex(css, r'(?i)https?://|@import|url\(')


if __name__ == '__main__':
    unittest.main()

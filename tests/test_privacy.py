import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
from iso import brand_media as brand

ROOT=Path(__file__).resolve().parents[1]
class TestPrivacy(unittest.TestCase):
    def test_feed_and_brand_profiles(self):
        for profile in ['manifest.json','manifest-26.7.json']:
            entries={e['path']:e for e in json.loads((ROOT/'payload'/profile).read_text())['files']}
            x=entries['/usr/local/opnsense/mvc/app/controllers/OPNsense/Core/Api/DashboardController.php']['content']
            method=x.split('public function productInfoFeedAction()')[1].split('public function pictureAction()')[0]
            self.assertIn("return ['items' => []]",method)
            for needle in ['curl_', 'firmware feed','https://']:
                self.assertNotIn(needle,method)
            metadata=entries['/usr/local/opnsense/www/js/widgets/Metadata/Core.xml']['content']
            self.assertIsNone(ET.fromstring(metadata).find('announcements'))
            menu=entries['/usr/local/opnsense/mvc/app/models/OPNsense/Core/Menu/Menu.xml']['content']
            self.assertIn('https://github.com/wkarts/ARGWS-Firewall/releases',menu)
            self.assertNotIn('https://forum.opnsense.org/',menu)
            for e in entries.values():
                if e['path'].endswith(('foot.inc','layouts/default.volt')):
                    self.assertIn('/ui/core/license',e['content'])
                    self.assertNotIn('copyright_url',e['content'])
    def test_factory_dhcp_ra_disabled_without_touching_native_rules(self):
        original=f'<opnsense><system><hostname>OPNsense</hostname><user><name>root</name><uid>0</uid><password>{brand.OLD_HASH}</password></user></system><dnsmasq><enable>1</enable><dhcp><enable_ra>1</enable_ra></dhcp><dhcp_ranges><interface>lan</interface></dhcp_ranges></dnsmasq><OPNsense><Firewall><Filter/></Firewall></OPNsense><unbound><enable>1</enable></unbound></opnsense>'
        new=brand.brand_config(original,'$2y$11$'+'A'*53)
        doc=ET.fromstring(new)
        self.assertEqual(doc.findtext('dnsmasq/enable'),'0')
        self.assertEqual(doc.findtext('dnsmasq/dhcp/enable_ra'),'0')
        self.assertEqual(doc.findtext('unbound/enable'),'1')
        self.assertIsNotNone(doc.find('OPNsense/Firewall/Filter'))
        with self.assertRaises(ValueError):brand.verify_safe_defaults(ET.fromstring(original))
    def test_refuse_enabled_proxy_or_legacy_dhcp(self):
        for x in ['<OPNsense><proxy><general><enabled>1</enabled></general></proxy></OPNsense>',
                  '<dhcpd><lan><enable/></lan></dhcpd>']:
            with self.assertRaises(ValueError):brand.verify_safe_defaults(ET.fromstring('<opnsense>'+x+'</opnsense>'))

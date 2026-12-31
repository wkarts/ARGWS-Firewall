import json
import hashlib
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
    def test_about_page_login_and_headers(self):
        for profile in ['manifest.json','manifest-26.7.json']:
            entries={e['path']:e for e in json.loads((ROOT/'payload'/profile).read_text())['files']}
            login=entries['/usr/local/www/authgui.inc']['content']
            footer=login.split('login-foot text-center">',1)[1].split('</div>',1)[0]
            self.assertIn('<strong>ARGWS Firewall</strong>',footer)
            self.assertNotIn('copyright_url',login)
            self.assertNotIn('copyright_owner',login)
            self.assertNotIn('en.wikipedia.org',login)
            old=login.replace('<strong>ARGWS Firewall</strong>\n      </div>',
                '<strong>ARGWS Firewall</strong> (c) <?= $product->copyright_years() ?>\n'
                '        <a target="_blank" href="<?= $product->copyright_url() ?>"><?= $product->copyright_owner() ?></a>\n      </div>')
            old=old.replace("'<strong>', '</strong>', '<br />'));",
                "'<a href=\"http://en.wikipedia.org/wiki/DNS_rebinding\">', '</a>', '<br />'));")
            self.assertIn(hashlib.sha256(old.encode()).hexdigest(),
                entries['/usr/local/www/authgui.inc']['previous'])
            license_view=entries['/usr/local/opnsense/mvc/app/views/OPNsense/Core/license.volt']['content']
            overview=license_view.split('<section',1)[1].split('<details>',1)[0]
            self.assertIn('ARGWS Firewall', overview)
            self.assertNotRegex(overview, r'(?i)OPNsense|Deciso|pfSense|m0n0wall')
            self.assertNotRegex(license_view, r'https?://|product_(website|copyright)|is based on|is a fork of')
            legal=license_view.split('<details>',1)[1].split('</details>',1)[0]
            for term in ['Copyright &copy; 2014-2026 Deciso B.V.', 'Redistributions of source code',
                         'Redistributions in binary form', 'THIS SOFTWARE IS PROVIDED']:
                self.assertIn(term,legal)
            for path in ['/usr/local/etc/inc/plugins.inc.d/webgui.inc',
                         '/usr/local/opnsense/service/templates/OPNsense/Captiveportal/lighttpd-zone.conf']:
                self.assertRegex(entries[path]['content'], r'server\.tag\s*=\s*"ARGWS Firewall"')
                self.assertNotRegex(entries[path]['content'], r'server\.tag\s*=\s*"OPNsense"')
            welcome=entries['/usr/local/www/index.php']['content']
            self.assertNotIn('Please consider donating',welcome)
            self.assertNotIn('product->website()',welcome)
            self.assertIn('/ui/core/firmware#checkupdate',welcome)
            self.assertIn('ARGWS Firewall',welcome)
            menu=entries['/usr/local/opnsense/mvc/app/models/OPNsense/Core/Menu/Menu.xml']['content']
            self.assertIn('VisibleName="About ARGWS Firewall"',menu)

    def test_factory_dhcp_ra_disabled_without_touching_native_rules(self):
        original=f'<opnsense><theme>opnsense</theme><system><hostname>OPNsense</hostname><user><name>root</name><uid>0</uid><password>{brand.OLD_HASH}</password></user></system><dnsmasq><enable>1</enable><dhcp><enable_ra>1</enable_ra></dhcp><dhcp_ranges><interface>lan</interface></dhcp_ranges></dnsmasq><OPNsense><Firewall><Filter/></Firewall></OPNsense><unbound><enable>1</enable></unbound></opnsense>'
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
            with self.assertRaises(ValueError):brand.verify_safe_defaults(ET.fromstring('<opnsense><theme>argws</theme><system><language>pt_BR</language></system>'+x+'</opnsense>'))


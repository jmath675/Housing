import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import fetch

LD = {'@context': 'https://schema.org', '@graph': [{'@type': ['Product', 'SingleFamilyResidence'],
      'url': '/WA/Seattle/1-Test-St-98107/home/1', 'address': {'streetAddress': '1 Test St', 'postalCode': '98107'},
      'numberOfRooms': 3, 'floorSize': {'value': 1500}, 'offers': {'price': '$799,000'}}]}
HTML = f'<html><script type="application/ld+json">{json.dumps(LD)}</script><script type="application/ld+json">not json</script></html>'


class T(unittest.TestCase):
    def test_parse(self):
        (it,) = fetch.parse(HTML, 'sale')
        self.assertEqual((it['address'], it['zip'], it['price'], it['beds'], it['sqft']), ('1 Test St', '98107', 799000, 3, 1500))
        self.assertTrue(it['url'].startswith('https://www.redfin.com/WA/'))

    def test_empty_page(self):
        self.assertEqual(fetch.parse('<html>blocked</html>', 'rent'), [])


if __name__ == '__main__':
    unittest.main()

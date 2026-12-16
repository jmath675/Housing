import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import locate


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = locate.Boundaries()

    def test_street_cleanup(self):
        self.assertEqual(locate.street_for_geocoder('2311 A 48th Ave SW'), '2311 48th Ave SW')
        self.assertEqual(locate.street_for_geocoder('4507A Linden Ave N'), '4507 Linden Ave N')
        self.assertEqual(locate.street_for_geocoder('10214 4th Ave SW #B'), '10214 4th Ave SW')
        self.assertEqual(locate.street_for_geocoder('9019 Stone Ave N, Seattle, WA'), '9019 Stone Ave N')

    def test_neighborhoods(self):
        self.assertEqual(self.b.locate(47.6907, -122.3550)[:2], ('Greenwood', 'Greenwood'))     # Greenwood Ave N & N 85th
        self.assertEqual(self.b.locate(47.6687, -122.3842)[1], 'Ballard')
        self.assertEqual(self.b.locate(47.6815, -122.3283)[0], 'Green Lake')
        self.assertEqual(self.b.locate(47.5115, -122.3555), ('White Center / North Highline', 'Outside Seattle', False))
        self.assertEqual(self.b.locate(47.694338, -122.341958)[:2], ('Licton Springs', 'Northgate'))   # 9019 Stone Ave N

    def test_assign_skips_missing_points(self):
        ls = [{'lat': None}, {'lat': 47.6687, 'lon': -122.3842}]
        locate.assign(ls, self.b)
        self.assertNotIn('neighborhood', ls[0])
        self.assertTrue(ls[1]['in_city'])


if __name__ == '__main__':
    unittest.main()

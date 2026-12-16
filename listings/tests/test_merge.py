import sys, unittest
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import merge

def sale(**kw):
    d = dict(kind='sale', address='100 Test St, Seattle, WA', zip='98107', price=800000, beds=3, baths=2, sqft=1500,
             offstreet=True, garage=True, basement=False, url='https://x/1', source='Redfin', type='House')
    d.update(kw); return d

def rent(**kw):
    d = dict(kind='rent', address='200 Test Ave', zip='98103', price=3500, beds=3, sqft=1400, offstreet=True,
             cats_ok=True, dogs_ok=True, url='https://x/2', source='Zumper', type='House')
    d.update(kw); return d

class T(unittest.TestCase):
    def test_check(self):
        self.assertIsNone(merge.check(sale()))
        self.assertIn('over cap', merge.check(sale(price=850000)))
        self.assertIn('parking', merge.check(sale(offstreet=None)))
        self.assertIn('cats and dogs', merge.check(rent(dogs_ok=None)))
        self.assertIn('over cap', merge.check(rent(price=4000)))
        self.assertIn('type', merge.check(rent(type='Apartment')))
        self.assertIn('ZIP', merge.check(sale(zip='98052')))

    def test_dedupe_and_new(self):
        listings = []
        a, u, r = merge.merge(listings, [sale(), sale(address='100 Test Street'), rent(), rent(price=4500)], date(2026, 12, 16))
        self.assertEqual((len(a), len(r)), (2, 1))
        self.assertEqual(listings[0]['first_seen'], '2026-12-16')
        # next day: known, price drop recorded, source merged
        a, u, r = merge.merge(listings, [sale(price=790000, source='Zillow')], date(2026, 12, 17))
        self.assertEqual((len(a), u), (0, 1))
        self.assertEqual(listings[0]['price_history'][0]['price'], 800000)
        self.assertEqual(listings[0]['source'], 'Redfin; Zillow')

    def test_stale(self):
        listings = []
        merge.merge(listings, [sale()], date(2026, 12, 16))
        merge.merge(listings, [sale(address='9 Other St')], date(2026, 12, 30))
        self.assertFalse(listings[0]['active']); self.assertTrue(listings[1]['active'])
        z = [dict(rent(source='Zumper'), kind='rent')]
        ls2 = []
        merge.merge(ls2, z, date(2026, 12, 16)); merge.merge(ls2, [sale(address='9 Other St')], date(2026, 12, 30))
        self.assertTrue(ls2[0]['active'])  # non-Redfin listings are not re-read, so never expire

    def test_weekly_skips_seed(self):
        ls = [dict(kind='sale', zip='98107', first_seen='2026-12-10', seed=True),
              dict(kind='sale', zip='98107', first_seen='2026-12-16', seed=False),
              dict(kind='rent', zip='98103', first_seen='2026-12-23', seed=False)]
        w = merge.build_weekly(ls, date(2026, 12, 24))['weeks']
        self.assertEqual([x['week'] for x in w], ['2026-12-14', '2026-12-21'])
        self.assertEqual(w[0]['sale'], {'98107': 1}); self.assertEqual(w[1]['rent'], {'98103': 1})

if __name__ == '__main__':
    unittest.main()

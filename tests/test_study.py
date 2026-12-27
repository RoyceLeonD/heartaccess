import json
import unittest
from datasets.access.service import convert, check_row, check_grid_coverage
from datasets.lookups.repository import ROOT, inventory, table, zip_files


class StudyTests(unittest.TestCase):
    def test_numeric_strings_and_missingness(self):
        row=convert(dict(zcta='02115',county_fips='01001',median_clinic_minutes='0',
                         median_accredited_minutes='',source_ids='003 210'))
        self.assertEqual(row,dict(zcta='02115',county_fips='01001',median_clinic_minutes=0,
                                  median_accredited_minutes=None,source_ids='003 210'))

    def test_private_columns_rejected(self):
        for name in ('feature_id','parcel_id','longitude','lat','owner','block_id'):
            with self.assertRaises(ValueError):
                convert({name:'123'})

    def test_grid_can_coexist_with_parcels_and_have_two_cautions(self):
        r=dict(cohort='zip_grid_1km', state='TX', zcta='07000', sample_cells=12, source_blocks=18,
               parcel_records=0, clinic_routes=4, accredited_routes=3, clinic_only=1, no_road_300m=8,
               no_path=0, few_paired_routes=1, low_paired_coverage=1, top_clinic_id=1,
               top_accredited_id=2,median_clinic_minutes=2,median_accredited_minutes=5,
               median_clinic_miles=2,median_accredited_miles=3,median_extra_minutes=2.5,
               clinic_missing_pct=66.67, accredited_missing_pct=75)
        clinics={1:dict(accredited_site=False),2:dict(accredited_site=True)}
        self.assertEqual(check_row(r,'grid',{},clinics), ('TX','07000'))
        self.assertEqual(check_row({**r,'parcel_records':1},'grid',{},clinics), ('TX','07000'))
        for change in [dict(parcel_records=-1),dict(low_paired_coverage=0),dict(few_paired_routes=0),
                       dict(top_accredited_id=1),dict(median_extra_minutes=-1)]:
            with self.assertRaises(ValueError):
                check_row({**r,**change},'grid',{},clinics)

    def test_grid_retention_checks(self):
        a,b,c=('VA','22003'),('MD','22003'),('VA','00001')
        rows=[dict(state=a[0],zcta=a[1],parcel_records=1),dict(state=b[0],zcta=b[1],parcel_records=0)]
        self.assertEqual(check_grid_coverage({a,b,c},{a:1,c:8},rows), {b})
        with self.assertRaises(ValueError):
            check_grid_coverage({a,b,c},{a:2,c:8},rows)
        with self.assertRaises(ValueError):
            check_grid_coverage({a,b,c},{a:1,c:8},rows[:1])
        with self.assertRaises(ValueError):
            check_grid_coverage({a,b,c},{a:1,c:8},rows+rows[:1])

    def test_previous_grid_samples_survive_new_coverage(self):
        version = (ROOT/'releases/active').read_text().strip()
        previous = max((p.parent.name for p in (ROOT/'releases').glob('*/manifest.json')
                        if p.parent.name < version and json.loads(p.read_text())['has_grid']), default=None)
        def samples(snapshot):
            return {(r['state'], r['zcta']): (r['source_blocks'], r['sample_cells'])
                    for path in zip_files(snapshot, 'grid') for r in table(path)}
        after = samples(version)
        if previous is None:
            # The original grid is the baseline for subsequent releases.
            self.assertEqual(len(after), 12686)
            self.assertEqual(sum(int(cells) for _, cells in after.values()), 714778)
            return
        before = samples(previous)
        self.assertTrue(before)
        for key, counts in before.items():
            self.assertEqual(after.get(key), counts, f'Lost or altered grid sample at {key}')

    def test_release_pins(self):
        version=(ROOT/'releases/active').read_text().strip()
        manifest=json.loads((ROOT/'releases'/version/'manifest.json').read_text())
        self.assertEqual(manifest['inputs'], inventory(version,manifest['has_grid']))
        self.assertEqual(manifest['parcel_shards'],[])

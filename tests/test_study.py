from pathlib import Path
import csv
import json
import unittest
from datasets.access.service import convert, check_row
from datasets.lookups.repository import ROOT, inventory
from datasets.parcels.service import register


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

    def test_grid_has_no_parcels_and_can_have_two_cautions(self):
        r=dict(cohort='zip_grid_1km', state='TX', zcta='07000', sample_cells=12, source_blocks=18,
               parcel_records=0, clinic_routes=4, accredited_routes=3, clinic_only=1, no_road_300m=8,
               no_path=0, few_paired_routes=1, low_paired_coverage=1, top_clinic_id=1,
               top_accredited_id=2,median_clinic_minutes=2,median_accredited_minutes=5,
               median_clinic_miles=2,median_accredited_miles=3,median_extra_minutes=2.5,
               clinic_missing_pct=66.67, accredited_missing_pct=75)
        clinics={1:dict(accredited_site=False),2:dict(accredited_site=True)}
        self.assertEqual(check_row(r,'grid',{},clinics), ('TX','07000'))
        for change in [dict(parcel_records=1),dict(low_paired_coverage=0),dict(few_paired_routes=0),
                       dict(top_accredited_id=1),dict(median_extra_minutes=-1)]:
            with self.assertRaises(ValueError):
                check_row({**r,**change},'grid',{},clinics)

    def test_release_pins(self):
        version=(ROOT/'releases/active').read_text().strip()
        manifest=json.loads((ROOT/'releases'/version/'manifest.json').read_text())
        self.assertEqual(manifest['inputs'], inventory(version,manifest['has_grid']))
        self.assertEqual(manifest['parcel_shards'],[])

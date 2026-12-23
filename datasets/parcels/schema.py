"""Columns in the normalized residential observation shard. No travel model here."""
KEY = ('state', 'source_id', 'feature_id')
OBSERVATION = (*KEY, 'parcel_id', 'county_fips', 'zcta', 'locality', 'use_class', 'evidence',
               'longitude', 'latitude', 'county_nearest')

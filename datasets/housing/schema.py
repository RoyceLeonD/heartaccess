"""The block GEOID and state stay strings. Never use a postal code as a numeric key."""
KEY = ('state', 'block_id')
OBSERVATION = (*KEY, 'zcta', 'housing_units', 'lon_e6', 'lat_e6')

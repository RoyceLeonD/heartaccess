"""Travel results use the same immutable keys as the origin snapshot."""
PARCEL_ROUTES = ('road_gap_m', 'clinic_id', 'clinic_miles', 'clinic_minutes', 'accredited_id',
                 'accredited_miles', 'accredited_minutes', 'extra_minutes', 'route_status')
BLOCK_ROUTES = ('route_status', 'road_gap_m', 'clinic_id', 'clinic_meters', 'clinic_seconds',
                'accredited_id', 'accredited_meters', 'accredited_seconds')

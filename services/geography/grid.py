"""Select the Census point nearest each occupied cell center before inspecting routes."""
import numpy as np
from pyproj import Transformer

PROJECT = Transformer.from_crs(4326, 6933, always_xy=True)


def sample(blocks, parcel_keys):
    mask = [(st, z) not in parcel_keys for st, z in zip(blocks.state, blocks.zcta)]
    points = blocks.loc[blocks.zcta.notna() & (blocks.housing_units > 0) & np.asarray(mask, dtype=bool),
                        ['state', 'zcta', 'block_id', 'lon_e6', 'lat_e6']].copy()
    x, y = PROJECT.transform(points.lon_e6.to_numpy()/1e6, points.lat_e6.to_numpy()/1e6)
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError('Invalid block point')
    points['cell_x'] = np.floor(x / 1000).astype(int)
    points['cell_y'] = np.floor(y / 1000).astype(int)
    points['d2'] = (x - 1000*points.cell_x - 500)**2 + (y - 1000*points.cell_y - 500)**2
    keys = ['state', 'zcta', 'cell_x', 'cell_y']
    chosen = points.sort_values(['d2', 'block_id']).drop_duplicates(keys)
    return chosen[keys + ['block_id']].sort_values(keys).reset_index(drop=True)

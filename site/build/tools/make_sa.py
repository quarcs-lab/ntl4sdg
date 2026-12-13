import sys, json
import geopandas as gpd
src, out = sys.argv[1], sys.argv[2]
g = gpd.read_file(src)
sa = g[(g['CONTINENT'] == 'South America') | (g['ADM0_A3'].isin(['GUF']))][['ADM0_A3', 'geometry']].copy()
from shapely.geometry import box
import pandas as pd
fr = g[g['ADM0_A3'] == 'FRA'][['ADM0_A3', 'geometry']].copy(); fr['geometry'] = fr.geometry.intersection(box(-56, 1, -50, 7)); fr['ADM0_A3'] = 'GUF'
sa = pd.concat([sa, fr[~fr.geometry.is_empty]])
sa['geometry'] = sa.geometry.simplify(0.08, preserve_topology=True)
def r(c): return [round(c[0], 2), round(c[1], 2)]
feats = []
for _, row in sa.iterrows():
    gj = json.loads(gpd.GeoSeries([row.geometry]).to_json())['features'][0]['geometry']
    def rr(x):
        if isinstance(x[0], (int, float)): return r(x)
        return [rr(y) for y in x]
    gj['coordinates'] = rr(gj['coordinates'])
    feats.append({'type': 'Feature', 'properties': {'a3': row['ADM0_A3']}, 'geometry': gj})
json.dump({'type': 'FeatureCollection', 'source': 'Natural Earth 1:110m Admin 0 countries (public domain)', 'features': feats}, open(out, 'w'), separators=(',', ':'))
print(len(feats), sorted(f['properties']['a3'] for f in feats))

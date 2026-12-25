"""Aerial photo of a brook that vanishes under fields (slide `pipes`): python docs/presentation/pipe_picture.py out.jpg

Photo: ortofoto of ČÚZK (CC BY 4.0), fetched from its public map service; stream lines: ZABAGED, ČÚZK.
"""
import io
import subprocess
import sys

import geopandas as gpd
import numpy as np
import shapely
import shapely.ops
from PIL import Image, ImageDraw

from voda.health import barriers as B

LON, LAT = 16.34601, 48.97029                                  # Našiměřický potok
W, H, M = 1860, 1130, 1500.0                                   # pixels, metres across
UP = 2                                                         # drawn larger, then shrunk
p = gpd.GeoSeries(gpd.points_from_xy([LON], [LAT]), crs=4326).to_crs(3035)[0]
x0, y1 = p.x - M / 2, p.y + M / 2 * H / W
box = (x0, y1 - M * H / W, x0 + M, y1)
r = subprocess.run(["curl", "-sS", "-m", "120", "-A", "voda-morava-research/0.1", "-G", "https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export", "--data-urlencode", "bbox=" + ",".join(f"{v:.1f}" for v in box),
                    "-d", f"bboxSR=3035&imageSR=3035&size={W},{H}&format=jpg&f=image"], capture_output=True, check=True)
im = Image.open(io.BytesIO(r.stdout)).convert("RGB").resize((W * UP, H * UP))
d = ImageDraw.Draw(im)
w = B.zabaged("watercourses")
w = w.iloc[w.sindex.query(shapely.box(*box))]
under = w.typtoku_p.fillna("").str.startswith("podzemní")
k = W * UP / M
for piped, col in ((False, "#6FC3F7"), (True, "#FF8A1F")):
    for g in shapely.get_parts(shapely.line_merge(shapely.multilinestrings(shapely.get_parts(w[under == piped].geometry.values)))):
        if piped:                                              # dashes
            for a in np.arange(0, g.length, 42):
                c = [((x - x0) * k, (y1 - y) * k) for x, y in shapely.ops.substring(g, a, min(a + 25, g.length)).coords]
                d.line(c, fill="#12222E", width=44, joint="curve"), d.line(c, fill=col, width=30, joint="curve")
        else:
            c = [((x - x0) * k, (y1 - y) * k) for x, y in g.coords]
            d.line(c, fill="#12222E", width=40, joint="curve"), d.line(c, fill=col, width=26, joint="curve")
im.resize((W, H), Image.LANCZOS).save(sys.argv[1], quality=86)

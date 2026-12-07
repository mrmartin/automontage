"""History of water use 1980-2025 for the Povodí Moravy (PM) area: sources, parsers and CSV builder.

Run with the isolated interpreter (the inputs are untrusted downloads):

    python -I voda/prep/use_history_sources.py

Inputs (downloaded by hand, see data/human/use_history/README_use_history.md):
  data/raw/use/mze/mzYYYY.pdf, enYYYY.pdf   Modrá zpráva (MZe/MŽP), Czech or English edition
  data/raw/use/csu/32018124_0207.xlsx         ČSÚ "Česko od roku 1989 v číslech", tab. 02.07
  data/raw/use/csu/32018124_0101.xlsx         same publication, tab. 01.01 (population)
  data/raw/use/csu/zYYYY/*.xlsx               ČSÚ "Vodovody, kanalizace a vodní toky" (kraj tables)
  data/raw/use/csu/irr/27016614026.pdf        ČSÚ structural survey 2013, irrigation by kraj
Outputs: data/human/use_history/*.csv

Values that were transcribed by hand from PDF tables are stored in the dicts below, with the PDF page.
Regional supply/sewerage rows are parsed from `pdftotext -layout` output.  Chart series are read from the
vector geometry of the line charts (pdfplumber).
"""
from __future__ import annotations

import csv
import glob
import os
import re
import subprocess
from collections import OrderedDict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
RAW = os.path.join(ROOT, 'data', 'raw', 'use')
OUT = os.path.join(ROOT, 'data', 'human', 'use_history')

MZE = 'https://mze.gov.cz/public/portal/mze/'
# Modrá zpráva editions: key -> (report year, URL).  enYYYY are the English editions.
EDITIONS = {
    'mz1998': (1998, MZE + '-q264919---OKAdU2pP/zprava-o-stavu-vodniho-hospodarstvi-cr-v'),
    'mz2000': (2000, MZE + '-q265001---AMGddl3y/zprava-o-stavu-vodniho-hospodarstvi-cr-v'),
    'en2001': (2001, MZE + 'en/-q13229---yeaPr58X/report-on-the-state-of-water-management'),
    'mz2004': (2004, MZE + '-q265059---iGW__WGi/zprava-o-stavu-vodniho-hospodarstvi-cr-v'),
    'en2005': (2005, MZE + 'en/-q13335---U0MHC2vj/report-on-the-state-of-water-management'),
    'en2007': (2007, 'https://mze.gov.cz/public/portal/-q13341---Mnqr-x88/report-on-the-state-of-water-management'),
    'en2008': (2008, MZE + 'en/-q13247---e8KzgY6Z/report-on-water-management-in-2008'),
    'en2009': (2009, MZE + 'en/-q13323---7muhgPy0/report-on-water-management-in-2009'),
    'mz2010': (2010, MZE + '-q264975---wRNTMcY1/modra-zprava-2010'),
    'en2011': (2011, MZE + 'en/-q13329----qbOw9P2/report-on-water-management-in-2011'),
    'mz2012': (2012, MZE + '-q265009---EE6IQn-2/modra-zprava-2012'),
    'mz2013': (2013, MZE + '-q264933---kUsWrXVH/zprava-o-stavu-vodniho-hospodarstvi'),
    'mz2014': (2014, MZE + '-q265079---d9-az-Ce/zprava-o-stavu-vodniho-hospodarstvi'),
    'mz2015': (2015, MZE + '-q265053---rSFTDe15/zprava-o-stavu-vodniho-hospodarstvi'),
    'mz2016': (2016, MZE + '-q264995---N8VFqKNQ/modra-zprava-2016'),
    'mz2017': (2017, MZE + '-q265025---7i-Hiw_x/zprava-o-stavu-vodniho-hospodarstvi'),
    'mz2018': (2018, MZE + '-q265089---QWeOYtjA/zprava-o-stavu-vodniho-hopodarstvi-ceske'),
    'mz2019': (2019, MZE + '-q265115---V09YE8cL/zprava-o-stavu-vodniho-hospodarstvi'),
    'mz2020': (2020, MZE + '-q264901---10QovZaT/zprava-o-stavu-vodniho-hospodarstvi'),
    'mz2021': (2021, MZE + '-q264913---un6NBhjx/zprava-o-stavu-vodniho-hospodarstvi'),
    'mz2022': (2022, MZE + '-a30658---eg0-7RRg/modra-zprava-2022'),
    'mz2023': (2023, MZE + '-a59548---AawiXjqQ/zprava-o-stavu-vodniho-hospodarstvi-ceske-republiky-v-roce-2023'),
    'mz2024': (2024, MZE + '-a80580---8She9DTW/zprava-o-stavu-vodniho-hospodarstvi-ceske-republiky-v-roce-2024'),
    'mz2025': (2025, MZE + '-a101188---BOls_L4h/zprava-o-stavu-vodniho-hospodarstvi-ceske-republiky-v-roce-2025'),
}

SECTORS = ['public_supply', 'agriculture', 'energy', 'industry', 'other', 'total']
# PM ("Povodí Moravy" row) and CZ ("Celkem"/"Czech Republic" row) of the edition tables
# "Odběry povrchové vody" (surface), "Odběry podzemní vody" (groundwater), "Vypouštění odpadních a důlních
# vod" (discharge), mil. m3, in the order of SECTORS.  For discharges `public_supply` = public sewerage.
# pages = PDF pages (1-based) of the surface, groundwater and discharge tables.
# Editions 1998 and 2000 print tis. m3 and the column order Vodovody, Energetika, Průmysl, Zemědělství,
# Ostatní; they are re-ordered here and divided by 1000.
def _old(v):  # (ps, energy, industry, agri, other, total) in tis. m3 -> SECTORS order, mil. m3
    ps, en, ind, ag, ot, tot = v
    return [round(x / 1000.0, 4) for x in (ps, ag, en, ind, ot, tot)]

PM_TABLES = {
    'mz1998': dict(pages=(70, 71, 72), tab=('6.2.1', '6.3.1', '6.4.1'),
                   PM=dict(surface=_old((39047.9, 116779.0, 29335.3, 1136.3, 1005.7, 187303.2)),
                           groundwater=_old((149729.7, 0, 8090.2, 2000.6, 1215.4, 161035.9)),
                           discharge=_old((194770.7, 82902.7, 29626.9, 18.0, 5414.7, 312733.0))),
                   CZ=dict(surface=_old((456188.9, 762050.7, 503911.3, 2207.9, 5730.4, 1730089.2)),
                           groundwater=_old((403888.3, 1635.9, 37630.0, 5153.1, 6199.6, 454506.9)),
                           discharge=_old((908511.4, 649444.2, 470368.4, 1446.3, 98402.2, 2128172.5)))),
    'mz2000': dict(pages=(17, 18, 19), tab=('2.1.1', '2.2.1', '2.3.1'),
                   PM=dict(surface=_old((41227.60, 94122.10, 25768.18, 4431.37, 1068.49, 166617.74)),
                           groundwater=_old((140514.75, 0, 9454.62, 2153.04, 583.30, 152705.71)),
                           discharge=_old((193165.18, 64635.70, 28568.61, 85.30, 1798.84, 288253.63))),
                   CZ=dict(surface=_old((416197.63, 512572.04, 420626.44, 9307.80, 4479.17, 1363183.08)),
                           groundwater=_old((391680.46, 1217.48, 36849.00, 5221.02, 6278.67, 441246.63)),
                           discharge=_old((879833.36, 424446.22, 483882.85, 1439.63, 13350.21, 1802952.27)))),
    'en2001': dict(pages=(15, 16, 17), tab=('2.1.1', '2.2.1', '2.3.1'),
                   PM=dict(surface=[41.9, 4.3, 98.5, 26.1, 0.5, 171.3], groundwater=[137.9, 2.2, 0, 8.8, 1.1, 150.0],
                           discharge=[204.2, 0.1, 69.3, 28.7, 1.6, 304.0]),
                   CZ=dict(surface=[394.6, 6.9, 500.8, 403.1, 4.4, 1309.8], groundwater=[382.3, 5.1, 1.1, 38.9, 6.5, 433.8],
                           discharge=[902.5, 1.7, 403.4, 460.4, 15.8, 1783.9])),
    'mz2004': dict(pages=(18, 19, 20), tab=('2.1.1', '2.2.1', '2.3.1'),
                   PM=dict(surface=[46.8, 5.4, 99.1, 25.9, 0.6, 177.8], groundwater=[119.5, 2.9, 0, 8.2, 4.2, 134.8],
                           discharge=[194.3, 0.1, 68.7, 25.4, 3.5, 292.0]),
                   CZ=dict(surface=[395.2, 18.8, 848.3, 361.7, 2.1, 1626.1], groundwater=[347.8, 7.8, 2.0, 32.8, 11.5, 401.9],
                           discharge=[871.5, 0.5, 729.0, 386.8, 36.2, 2024.0])),
    'en2005': dict(pages=(20, 21, 22), tab=('2.1.1', '2.2.1', '2.3.1'),
                   PM=dict(surface=[43.8, 2.8, 98.0, 25.7, 0.2, 170.5], groundwater=[114.9, 3.2, 0, 7.5, 4.5, 130.1],
                           discharge=[194.0, 0.1, 68.3, 28.1, 4.4, 294.9]),
                   CZ=dict(surface=[377.7, 11.0, 804.9, 357.9, 1.9, 1553.4], groundwater=[330.5, 8.6, 1.2, 34.4, 11.5, 386.1],
                           discharge=[874.4, 0.2, 678.4, 381.8, 37.0, 1971.8])),
    'en2007': dict(pages=(26, 27, 28), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[49.778, 6.640, 127.356, 16.517, 0.679, 200.970],
                           groundwater=[112.484, 3.734, 0.128, 9.176, 3.455, 128.977],
                           discharge=[200.050, 0.092, 92.995, 22.869, 6.180, 322.186]),
                   CZ=dict(surface=[384.131, 19.285, 867.961, 311.449, 5.918, 1588.744],
                           groundwater=[317.543, 10.489, 2.324, 34.481, 15.718, 380.555],
                           discharge=[850.450, 1.497, 716.761, 362.069, 88.489, 2019.266])),
    'en2008': dict(pages=(27, 28, 29), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[40.3, 6.8, 134.8, 15.9, 0.4, 198.2], groundwater=[114.3, 4.1, 0.1, 8.6, 3.0, 130.1],
                           discharge=[190.7, 0.1, 100.2, 21.6, 2.0, 314.6]),
                   CZ=dict(surface=[361.6, 21.7, 916.8, 265.6, 42.5, 1608.2], groundwater=[320.1, 11.4, 2.4, 32.9, 14.5, 381.3])),
    'en2009': dict(pages=(27, 28, 29), tab=('4.1.2', '4.2.1', '4.3.1'),
                   PM=dict(surface=[39.7, 13.6, 133.5, 12.8, 0.4, 200.0], groundwater=[112.5, 4.1, 0.1, 7.9, 3.4, 128.0],
                           discharge=[207.8, 0.1, 99.7, 19.0, 2.3, 328.9]),
                   CZ=dict(surface=[357.0, 29.0, 916.6, 260.2, 8.7, 1571.5], groundwater=[315.0, 11.3, 2.2, 30.4, 17.7, 376.6],
                           discharge=[847.9, 7.1, 780.1, 314.0, 44.5, 1993.6])),
    'mz2010': dict(pages=(28, 29, 30), tab=('4.1.2', '4.2.1', '4.3.1'),
                   PM=dict(surface=[36.9, 11.0, 133.7, 11.9, 0.5, 194.0], groundwater=[110.7, 4.3, 0.1, 7.6, 3.8, 126.5],
                           discharge=[255.5, 0.2, 100.1, 20.8, 2.4, 379.0]),
                   CZ=dict(surface=[349.0, 25.3, 939.5, 250.8, 8.8, 1573.4], groundwater=[313.7, 11.5, 2.7, 31.5, 18.2, 377.6],
                           discharge=[966.3, 7.1, 804.3, 321.9, 42.5, 2142.1])),
    'en2011': dict(pages=(26, 27, 29), tab=('4.1.2', '4.2.1', '4.3.1'),
                   PM=dict(surface=[32.8, 14.1, 141.2, 12.0, 0.6, 200.7], groundwater=[111.2, 4.4, 0.1, 8.1, 3.4, 127.2],
                           discharge=[205.8, 0.2, 106.7, 19.8, 2.3, 334.8]),
                   CZ=dict(surface=[326.6, 27.2, 909.4, 241.6, 9.0, 1513.8], groundwater=[311.3, 11.7, 2.6, 34.9, 18.5, 379.0],
                           discharge=[860.5, 6.9, 768.9, 293.4, 45.3, 1975.0])),
    'mz2012': dict(pages=(27, 29, 30), tab=('4.1.2', '4.2.1', '4.3.1'),
                   PM=dict(surface=[34.5, 16.2, 131.6, 17.3, 0.6, 200.3], groundwater=[111.2, 4.5, 0, 8.3, 3.5, 127.5],
                           discharge=[191.6, 0.3, 100.0, 20.3, 2.9, 315.1]),
                   CZ=dict(surface=[327.3, 31.1, 839.2, 253.7, 9.9, 1461.3], groundwater=[312.4, 12.1, 1.5, 36.7, 16.7, 379.4],
                           discharge=[835.7, 6.6, 704.7, 268.1, 69.9, 1884.9])),
    'mz2013': dict(pages=(26, 28, 29), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[32.1, 17.9, 116.4, 10.0, 0.6, 177.0], groundwater=[107.5, 4.7, 0.1, 7.6, 4.3, 124.2],
                           discharge=[227.8, 0.3, 81.5, 18.1, 3.4, 331.1]),
                   CZ=dict(surface=[314.8, 31.1, 710.5, 214.2, 8.0, 1278.6], groundwater=[303.5, 12.9, 2.5, 34.3, 18.0, 371.2],
                           discharge=[921.6, 6.4, 589.4, 282.4, 46.5, 1846.3])),
    'mz2014': dict(pages=(29, 30, 31), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[32.9, 19.8, 121.0, 10.3, 0.9, 184.9], groundwater=[104.2, 4.8, 0.1, 8.7, 3.5, 121.3],
                           discharge=[206.7, 0.3, 84.2, 18.1, 3.2, 312.5]),
                   CZ=dict(surface=[309.6, 35.2, 710.4, 225.8, 7.7, 1288.7], groundwater=[292.4, 13.3, 2.6, 35.9, 16.8, 361.0],
                           discharge=[807.9, 6.5, 587.2, 272.1, 43.2, 1716.9])),
    'mz2015': dict(pages=(34, 35, 36), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[33.6, 23.8, 118.7, 10.0, 0.9, 187.0], groundwater=[107.9, 5.2, 0.1, 9.0, 3.5, 125.7],
                           discharge=[197.1, 0.4, 87.6, 18.0, 3.3, 306.4]),
                   CZ=dict(surface=[316.0, 40.3, 645.7, 225.8, 9.0, 1236.8], groundwater=[296.8, 14.0, 2.2, 36.0, 17.4, 366.4],
                           discharge=[786.8, 3.4, 527.1, 268.0, 36.1, 1621.4])),
    'mz2016': dict(pages=(37, 37, 38), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[33.4, 18.0, 110.2, 10.6, 1.3, 173.5], groundwater=[106.5, 5.4, 0.1, 8.7, 3.2, 123.9],
                           discharge=[202.4, 0.4, 81.1, 17.6, 2.9, 304.3]),
                   CZ=dict(surface=[313.1, 33.3, 700.5, 213.9, 11.3, 1272.2], groundwater=[292.6, 14.2, 1.9, 36.3, 17.9, 362.8],
                           discharge=[812.7, 4.4, 590.4, 253.9, 39.5, 1700.8])),
    'mz2017': dict(pages=(35, 37, 38), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[36.4, 16.3, 111.9, 10.6, 1.1, 176.2], groundwater=[108.3, 5.3, 0.1, 8.3, 3.0, 125.1],
                           discharge=[199.8, 0.3, 84.4, 17.0, 2.7, 304.1]),
                   CZ=dict(surface=[320.6, 31.9, 677.8, 220.0, 10.8, 1261.0], groundwater=[296.1, 14.7, 2.0, 37.3, 19.3, 369.4],
                           discharge=[832.1, 5.2, 564.9, 256.9, 43.1, 1702.1])),
    'mz2018': dict(pages=(42, 44, 45), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[38.5, 12.2, 121.3, 10.8, 1.0, 183.8], groundwater=[107.5, 5.5, 0.1, 8.3, 2.6, 124.0],
                           discharge=[187.3, 0.3, 87.8, 16.4, 2.6, 294.4]),
                   CZ=dict(surface=[326.0, 32.4, 626.9, 224.2, 11.2, 1220.7], groundwater=[299.1, 15.3, 2.1, 36.5, 17.4, 370.4],
                           discharge=[752.0, 4.5, 498.8, 246.8, 38.7, 1540.8])),
    'mz2019': dict(pages=(44, 46, 48), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[40.5, 11.5, 127.7, 10.7, 1.0, 191.4], groundwater=[102.3, 5.5, 0.1, 7.7, 2.6, 118.2],
                           discharge=[202.3, 0.3, 94.1, 17.3, 2.7, 316.7]),
                   CZ=dict(surface=[326.2, 27.3, 562.1, 219.0, 12.4, 1147.0], groundwater=[290.1, 15.3, 1.8, 35.0, 17.1, 359.3],
                           discharge=[798.7, 3.06, 438.5, 242.3, 39.8, 1522.36])),
    'mz2020': dict(pages=(54, 56, 58), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[38.3, 11.4, 116.0, 10.1, 1.1, 176.9], groundwater=[103.1, 5.7, 0.1, 7.1, 2.3, 118.3],
                           discharge=[232.5, 0.3, 82.2, 18.1, 3.0, 336.1]),
                   CZ=dict(surface=[312.3, 23.4, 464.4, 198.7, 12.3, 1011.1], groundwater=[288.9, 15.5, 1.9, 32.9, 15.7, 354.9],
                           discharge=[865.7, 1.9, 357.5, 237.5, 39.7, 1502.3])),
    'mz2021': dict(pages=(54, 56, 58), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[34.2, 11.0, 112.7, 10.9, 1.3, 170.1], groundwater=[107.4, 5.9, 0.1, 7.7, 2.2, 123.3],
                           discharge=[224.6, 0.3, 78.4, 18.6, 3.5, 325.4]),
                   CZ=dict(surface=[306.3, 20.8, 439.5, 207.6, 12.6, 986.8], groundwater=[292.7, 16.1, 2.6, 35.3, 15.4, 362.1],
                           discharge=[879.5, 2.1, 330.8, 256.2, 43.4, 1512.0])),
    'mz2022': dict(pages=(57, 59, 61), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[36.8, 14.4, 110.1, 10.9, 1.3, 173.5], groundwater=[104.2, 6.1, 0.1, 7.3, 2.4, 120.1],
                           discharge=[194.0, 0.3, 75.1, 19.0, 2.4, 290.8]),
                   CZ=dict(surface=[309.0, 27.7, 538.1, 201.5, 13.2, 1089.5], groundwater=[286.9, 16.6, 2.4, 33.6, 17.0, 356.5],
                           discharge=[800.1, 2.1, 423.0, 228.2, 43.5, 1496.9])),
    'mz2023': dict(pages=(55, 57, 59), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[35.1, 11.8, 104.7, 9.5, 1.3, 162.4], groundwater=[105.2, 6.3, 0.1, 7.2, 2.3, 121.1],
                           discharge=[221.5, 0.4, 70.9, 20.0, 2.7, 315.5]),
                   CZ=dict(surface=[309.1, 26.8, 451.1, 165.9, 13.9, 966.8], groundwater=[287.7, 17.4, 1.5, 32.9, 17.9, 357.4],
                           discharge=[867.5, 2.3, 347.6, 210.6, 43.7, 1471.7])),
    'mz2024': dict(pages=(59, 61, 63), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[35.002, 17.151, 113.977, 9.392, 1.301, 176.823],
                           groundwater=[107.289, 6.549, 0.082, 7.196, 2.272, 123.388],
                           discharge=[242.362, 0.258, 80.169, 22.340, 3.218, 348.347]),
                   CZ=dict(surface=[310.136, 30.038, 379.604, 155.140, 13.952, 888.870],
                           groundwater=[293.320, 17.828, 1.559, 34.380, 17.883, 364.970],
                           discharge=[909.667, 1.720, 283.170, 222.025, 47.839, 1464.421])),
    'mz2025': dict(pages=(60, 62, 64), tab=('4.1.1', '4.2.1', '4.3.1'),
                   PM=dict(surface=[36.226, 10.568, 53.363, 9.591, 1.378, 111.126],
                           groundwater=[108.577, 6.518, 0.069, 7.237, 2.253, 124.654],
                           discharge=[205.735, 0.227, 21.527, 21.551, 3.010, 252.050]),
                   CZ=dict(surface=[313.916, 24.300, 302.846, 147.616, 12.784, 801.462],
                           groundwater=[294.718, 18.205, 1.616, 32.798, 17.609, 364.946],
                           discharge=[794.181, 2.191, 205.064, 192.134, 41.493, 1235.063])),
}
PM_NOTES = {
    1998: 'Registered users ("evidované", a.s. Povodí, SVHB); threshold not stated in this edition (2000 edition: >15 000 m3/yr or 1 250 m3/month)',
    2000: 'threshold >15 000 m3/yr or 1 250 m3/month (until 2001); after 2001 >6 000 m3/yr or 500 m3/month',
    2001: 'threshold >15 000 m3/yr; groundwater energy cell blank in the table, stored as 0',
    2025: 'energy surface/discharge no longer include the ČEZ Hodonín transfer to Teplý járek (about 60 mil. m3 in 2024; compare major_users.csv)',
}

# --- national public-supply tables of the editions (quoted from ČSÚ via MZe) -----------------------------
# variable -> list of values in the order of `years`.  None = not printed / not legible.
NAT_SUPPLY = [
    dict(ed='mz2000', table='5.1.1 and 5.2.1', page={"supply": 37, "sewer": 39}, years=[1989, 1994, 1995, 1996, 1997, 1998, 1999, 2000], v=OrderedDict(
        pop_total_tis=[10364, 10333, 10331, 10316, 10304, 10295, 10283, 10273],
        pop_supplied_tis=[8537, 8831, 8860, 8868, 8866, 8879, 8936, 8952],
        share_supplied_pct=[82.4, 85.5, 85.8, 86.0, 86.0, 86.2, 86.9, 87.1],
        water_produced_mil_m3=[1251, 1021, 958, 944, 887, 843, 800, 778],
        water_invoiced_mil_m3=[929.4, 696.2, 655.9, 631.4, 604.0, 579.9, 564.2, 554.1],
        specific_use_produced_l_cd=[401, 317, 296, 292, 274, 260, 245, 237],
        specific_use_total_l_cd=[298, 216, 203, 195, 187, 179, 173, 169],
        specific_use_households_l_cd=[171, 129, 121, 116, 113, 110, 109, 107],
        losses_l_km_d=[16842, 17043, 16367, 16801, 14159, 12149, 10704, 9706],
        losses_l_cd=[90, 92, 90, 93, 79, 71, 63, 60],
        pop_sewered_tis=[7501, 7541, 7559, 7566, 7573, 7657, 7666, 7685],
        share_sewered_pct=[72.4, 73.0, 73.2, 73.3, 73.5, 74.4, 74.6, 74.8],
        sewage_discharged_mil_m3=[877.8, 666.2, 649.7, 615.6, 628.5, 620.0, 592.2, 576.0],
        treated_incl_rain_mil_m3=[897.4, 819.2, 866.3, 903.4, 842.5, 818.9, 814.6, 808.8],
        treated_excl_rain_mil_m3=[627.6, 547.3, 581.4, 555.9, 571.5, 566.1, 562.9, 546.1],
        share_treated_pct=[71.5, 82.2, 89.5, 90.3, 90.9, 91.3, 95.0, 94.8])),
    dict(ed='en2005', table='5.1.1', page=44, years=[1989, 1999, 2000, 2001, 2002, 2003, 2004, 2005], v=OrderedDict(
        pop_total_tis=[10364, 10283, 10273, 10287, 10201, 10201, 10207, 10234],
        pop_supplied_tis=[8537, 8936, 8952, 8981, 9156, 9179, 9346, 9376],
        share_supplied_pct=[82.4, 86.9, 87.1, 87.3, 89.8, 89.8, 91.6, 91.6],
        specific_use_produced_l_cd=[401, 245, 237, 231, 225, 224, 211, 204],
        specific_use_total_l_cd=[298, 173, 169, 164, 163, 163, 159, 155],
        specific_use_households_l_cd=[171, 109, 107, 104, 103, 103, 102, 98.9],
        losses_l_km_d=[16842, 10704, 9706, 9141, 8358, 7783, 6113, 5770],
        losses_l_cd=[90, 63, 60, 57, 53, 52, 45, 43])),
    dict(ed='mz2010', table='7.1.1', page=55, years=[1989, 2004, 2005, 2006, 2007, 2008, 2009, 2010], v=OrderedDict(
        pop_total_tis=[10364, 10207, 10234, 10267, 10323, 10430, 10491, 10517],
        pop_supplied_tis=[8537, 9346, 9376, 9483, 9525, 9664, 9733, 9787],
        share_supplied_pct=[82.4, 91.6, 91.6, 92.4, 92.3, 92.7, 92.8, 93.1],
        water_produced_mil_m3=[1251, 720, 699, 699, 683, 667, 653, 642],
        water_invoiced_mil_m3=[929.4, 543.5, 531.6, 528.1, 531.7, 516.5, 504.6, 492.5],
        specific_use_produced_l_cd=[401, 211, 204, 202, 196, 188, 184, 180],
        specific_use_total_l_cd=[298, 159, 155, 153, 153, 146, 142, 138],
        specific_use_households_l_cd=[171, 102, 98.9, 97.5, 98.5, 94.2, 92.5, 89.5],
        losses_l_km_d=[16842, 6113, 5770, 5673, 4893, 4889, 4705, 4673],
        losses_l_cd=[90, 45, 43, 42, 36, 37, 35, 35])),
    dict(ed='mz2015', table='7.1.1', page=67, years=[2009, 2010, 2011, 2012, 2013, 2014, 2015], v=OrderedDict(
        pop_supplied_tis=[9733.0, 9787.5, 9805.4, 9823.1, 9854.4, 9917.2, 9929.7],
        share_supplied_pct=[92.8, 93.1, 93.4, 93.5, 93.8, 94.2, 94.2],
        water_produced_mil_m3=[653.3, 641.8, 623.1, 623.5, 600.2, 575.4, 599.6],
        water_invoiced_mil_m3=[504.6, 492.5, 486.0, 480.7, 471.8, 468.7, 476.8],
        specific_use_produced_l_cd=[184.0, 180.0, 174.0, 173.8, 166.8, 158.9, 165.4],
        specific_use_total_l_cd=[142.0, 137.9, 135.8, 134.1, 131.1, 129.5, 131.5],
        specific_use_households_l_cd=[92.5, 89.5, 88.6, 88.1, 87.1, 87.3, 87.9],
        losses_l_cd=[35.0, 35.0, 32.0, 33.0, 29.5, 26.5, 27.3])),
    dict(ed='mz2020', table='9.1.1', page=87, years=[2015, 2016, 2017, 2018, 2019, 2020], v=OrderedDict(
        water_produced_mil_m3=[599.6, 593.3, 603.8, 609.7, 602.4, 589.4],
        water_invoiced_mil_m3=[476.8, 478.9, 482.0, 490.4, 492.6, 479.0],
        specific_use_produced_l_cd=[165.4, 162.5, 164.9, 165.9, 163.5, 159.5],
        specific_use_total_l_cd=[131.5, 131.2, 131.7, 133.5, 133.8, 129.2],
        specific_use_households_l_cd=[87.9, 88.3, 88.7, 89.2, 90.6, 91.1],
        losses_l_km_d=[3519.3, 3167.9, 3409.4, 3303.5, 2993.5, 3042.3],
        losses_l_cd=[27.3, 24.7, 26.7, 25.8, 23.4, 23.8])),
    dict(ed='mz2023', table='9.2.1', page=93, years=[2017, 2018, 2019, 2020, 2021, 2022, 2023], v=OrderedDict(
        pop_sewered_tis=[9052, 9090, 9120, 9211, 9174, 9191, 9428],
        share_sewered_pct=[85.5, 85.5, 85.5, 86.1, 87.4, 87.3, 86.7],
        sewage_discharged_mil_m3=[453.3, 457.3, 461.1, 450.5, 451.8, 453.0, 454.5],
        treated_incl_rain_mil_m3=[826.2, 743.6, 792.6, 863.0, 877.6, 799.7, 869.3],
        treated_excl_rain_mil_m3=[442.2, 446.3, 450.3, 439.3, 440.7, 442.4, 444.3],
        share_treated_pct=[97.5, 97.6, 97.7, 97.5, 97.5, 97.7, 97.7])),
    dict(ed='mz2025', table='9.1.1', page=98, years=[2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025], v=OrderedDict(
        pop_total_tis=[10626, 10669, 10700, 10501, 10530, 10878, 10887, 10891],
        pop_supplied_tis=[10064.1, 10090.1, 10126.3, 10075.9, 10069.0, 10279, 10353, 10411],
        share_supplied_pct=[94.7, 94.6, 94.6, 96.0, 95.6, 94.5, 95.1, 95.6],
        water_produced_mil_m3=[609.7, 602.4, 589.4, 587.2, 584.3, 583.0, 593.5, 590.5],
        water_invoiced_mil_m3=[490.4, 492.6, 479.0, 478.7, 478.1, 476.9, 488.3, 492.1],
        specific_use_produced_l_cd=[165.9, 163.5, 159.5, 157.5, 156.7, 155.39, 156.6, 155.4],
        specific_use_total_l_cd=[133.5, 133.8, 129.2, 130.2, 130.1, 127.1, 128.9, 129.5],
        specific_use_households_l_cd=[89.2, 90.6, 91.1, 93.2, 89.4, 86.7, 88.3, 89.7],
        losses_l_km_d=[3303.5, 2993.5, 3042.3, 2955.1, 2855.6, 2862.3, 2917.9, 2707.0],
        losses_l_cd=[25.8, 23.4, 23.8, 23.5, 23.0, 22.7, 23.6, 22.0])),
]

REGIONS = OrderedDict([  # regex at line start -> area name
    (r'(Jihomoravsk[ýy˘]|South Moravia)', 'Jihomoravský'),
    (r'(Severomoravsk[ýy˘]|North Moravia)', 'Severomoravský'),
    (r'(Olomouck[ýy]|Olomouc)', 'Olomoucký'),
    (r'(Zlínsk[ýy]|Zlín)', 'Zlínský'),
    (r'((Kraj )?Vyso(č|ã|c)ina|Highlands)', 'Vysočina'),
    (r'(Pardubick[ýy]|Pardubice)', 'Pardubický'),
    (r'(Česká republika|Czech Republic|ČR celkem)', 'CZ'),
])


# ----------------------------------------------------------------------------------------------- helpers
def txt(key):
    """pdftotext -layout of an edition, split into pages."""
    pdf = os.path.join(RAW, 'mze', key + '.pdf')
    out = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, check=True).stdout
    return out.decode('utf8', 'replace').split('\f')


def numbers(s, english):
    """Parse the leading numeric columns of a table row.  Columns are separated by 2+ spaces; inside a
    column single spaces (Czech) or commas (English) are thousands separators, decimal comma (Czech)."""
    s = s.replace('\xa0', ' ').strip()
    vals = []
    for col in re.split(r'\s{2,}', s):
        c = col.strip()
        if english:
            c = re.sub(r'(?<=\d),(?=\d{3}\b)', '', c).replace(' ', '').replace(',', '.')  # some English editions print Czech number format
        else:
            c = c.replace(' ', '').replace(',', '.')
        if re.fullmatch(r'\d+(\.\d+)?', c):
            vals.append(float(c))
        else:
            break
    return vals


def classify(v):
    if len(v) >= 5 and v[0] >= 50000 and 40 <= v[1] <= 100 and v[2] >= v[3] >= v[4] > 1000:
        return 'supply'
    if len(v) >= 5 and v[0] >= 50000 and 30 <= v[1] <= 100 and v[2] > 1000 and v[3] > 1000 and 40 <= v[4] <= 100.5:
        return 'sewer'
    if len(v) >= 4 and 95 <= v[0] <= 260 and 60 <= v[1] <= 160 and v[1] < v[0] and 3 <= v[2] <= 120 and 3 <= v[3] <= 120:
        return 'spec'
    return None


def row(area, year, variable, value, source, quality, note=''):
    return dict(area=area, year=year, variable=variable, value=value, source=source, quality=quality, note=note)


# ----------------------------------------------------------------------------------- abstractions_by_sector
def build_abstractions():
    rows = []
    quoted = set()
    for ed, d in PM_TABLES.items():
        year, url = EDITIONS[ed]
        for area in ('PM', 'CZ'):
            for i, st in enumerate(('surface', 'groundwater', 'discharge')):
                vals = d[area].get(st)
                if not vals:
                    continue
                for sec, val in zip(SECTORS, vals):
                    sec2 = 'public_sewerage' if (st == 'discharge' and sec == 'public_supply') else sec
                    src = '%s p.%d (Tab. %s, row %s)' % (url, d['pages'][i], d['tab'][i],
                                                       'Povodí Moravy' if area == 'PM' else 'Celkem / Czech Republic')
                    rows.append(dict(area=area, year=year, sector=sec2, source_type=st, volume_mil_m3=val,
                                     source=src, quality='quoted', note=PM_NOTES.get(year, '')))
                    quoted.add((area, year, sec2, st))
    # CZ series 1980-2024 read from the vector line charts of the 2024 edition (Graf 4.1.1, 4.2.1, 4.3.1)
    chart = read_charts()
    for (st, sec), series in chart.items():
        page = {'surface': 59, 'groundwater': 61, 'discharge': 63}[st]
        graf = {'surface': '4.1.1', 'groundwater': '4.2.1', 'discharge': '4.3.1'}[st]
        sec2 = 'public_sewerage' if (st == 'discharge' and sec == 'public_supply') else sec
        for yr, val in series:
            if ('CZ', yr, sec2, st) in quoted:
                continue
            rows.append(dict(area='CZ', year=yr, sector=sec2, source_type=st, volume_mil_m3=round(max(val, 0.0), 1),
                             source='%s p.%d (Graf %s, polyline geometry)' % (EDITIONS['mz2024'][1], page, graf),
                             quality='estimated',
                             note='read off the line chart by vector geometry; resolution about %s mil. m3; '
                                  'checked against quoted 1990 and 2024 values (within 3 mil. m3)'
                                  % {'surface': 3.3, 'groundwater': 1.5, 'discharge': 3.0}[st]))
    # Morava / Dyje sub-basins from the existing VHB-based file
    src_file = os.path.join(ROOT, 'data', 'human', 'abstractions_morava_by_year.csv')
    nace = {'public_water_supply': 'public_supply', 'public_sewerage': 'public_sewerage', 'agriculture': 'agriculture',
            'energy': 'energy', 'industry': 'industry', 'other': 'other', 'total': 'total', 'all': 'total'}
    with open(src_file, encoding='utf8') as f:
        mor = list(csv.DictReader(f))
    has_total = {(r['sub_basin'], r['year']) for r in mor if r['category'] == 'total'}
    if True:
        for r in mor:
            sec = nace.get(r['category'])
            if sec is None or (r['category'] == 'all' and (r['sub_basin'], r['year']) in has_total):
                continue
            for col, st in (('pod_mil_m3', 'groundwater'), ('pov_mil_m3', 'surface'), ('vyp_mil_m3', 'discharge')):
                if r[col] in ('', None):
                    continue
                rows.append(dict(area=r['sub_basin'], year=int(r['year']), sector=sec, source_type=st,
                                 volume_mil_m3=float(r[col]), source=r['source'], quality=r['quality'],
                                 note=('VHB category "%s"; copied from data/human/abstractions_morava_by_year.csv. ' % r['category'])
                                 + (r['note'] or '')))
    rows.sort(key=lambda r: (['CZ', 'PM', 'Morava', 'Dyje'].index(r['area']), r['year'], r['source_type'], r['sector']))
    return rows


CHART_COLORS = {(1.0, 0.0, 0.0): 'energy', (1.0, 1.0, 0.0): 'industry', (0.0, 0.0, 1.0): 'public_supply',
                (0.0, 1.0, 0.0): 'agriculture', (0.502, 0.0, 0.502): 'other', (0.0,): 'other', 0.0: 'other', 0: 'other'}


def read_charts():
    import pdfplumber
    out = {}
    pdf = pdfplumber.open(os.path.join(RAW, 'mze', 'mz2024.pdf'))
    for st, pg in (('surface', 59), ('groundwater', 61), ('discharge', 63)):
        p = pdf.pages[pg - 1]
        hl = sorted(set(round(l['top'], 2) for l in p.lines if abs(l['top'] - l['bottom']) < 0.5 and l['width'] > 150))
        cl = [[hl[0]]]
        for y in hl[1:]:
            (cl.append([y]) if y - cl[-1][-1] > 40 else cl[-1].append(y))
        grid = cl[0]
        words = p.extract_words()
        labs = []
        for y in grid:
            cand = [w for w in words if abs((w['top'] + w['bottom']) / 2 - y) < 5 and w['x1'] < 92]
            t = ''.join(w['text'] for w in sorted(cand, key=lambda w: w['x0'])).replace('\xa0', '')
            if re.fullmatch(r'\d+', t):
                labs.append((y, float(t)))
        (ya, va), (yb, vb) = labs[0], labs[-1]
        for c in p.curves:
            if len(c['pts']) != 45 or c.get('fill'):
                continue
            ys = [pt[1] for pt in c['pts']]
            if not (min(grid) - 3 <= min(ys) and max(ys) <= max(grid) + 3):
                continue
            col = c.get('stroking_color')
            col = tuple(round(x, 3) for x in col) if isinstance(col, (tuple, list)) else col
            sec = CHART_COLORS[col]
            out[(st, sec)] = [(1980 + i, va + (y - ya) * (vb - va) / (yb - ya)) for i, y in enumerate(ys)]
    return out


# ------------------------------------------------------------------------------------------- public supply
CSU_0207 = ('https://csu.gov.cz/docs/107508/4fc50066-daed-2313-75e1-c5628ca6a5fc/32018124_0207.xlsx '
            '(Česko od roku 1989 v číslech, upd. 12.12.2024, Tab. 02.07 Vodovody a kanalizace)')
CSU_0101 = ('https://csu.gov.cz/docs/107508/ba2ad379-a13a-806e-3747-1b002c8a36a6/32018124_0101.xlsx '
            '(Tab. 01.01, population at 31.12.)')
CSU_VKVT = 'https://csu.gov.cz/produkty/vodovody-kanalizace-a-vodni-toky-%d'


def xlsx_rows(path):
    import openpyxl
    import warnings
    warnings.simplefilter('ignore')
    wb = openpyxl.load_workbook(path, data_only=True)
    return [[c for c in r] for r in wb.worksheets[0].iter_rows(values_only=True)]


def build_public_supply():
    rows, have = [], set()

    def add(area, year, var, val, src, q, note=''):
        key = (area, year, var)
        if key in have or val is None:
            return
        have.add(key)
        rows.append(row(area, year, var, val, src, q, note))

    # 1) ČSÚ national 1989-2023 (quoted)
    t = xlsx_rows(os.path.join(RAW, 'csu', '32018124_0207.xlsx'))
    hdr = next(r for r in t if 1989 in r)
    years = [int(y) for y in hdr[1:] if isinstance(y, (int, float))]
    m = {'Podíl obyvatel zásobovaných (%)': 'share_supplied_pct', 'Voda vyrobená pitná (mil. m3)': 'water_produced_mil_m3',
         'Voda fakturovaná pitná (mil. m3)': 'water_invoiced_mil_m3', 'z toho pro domácnosti': 'water_invoiced_households_mil_m3',
         'Podíl obyvatel bydlících v domech napojených na kanalizaci (%)': 'share_sewered_pct',
         'Vypouštěné odpadní vody bez zpoplatněných srážkových (mil. m3)': 'sewage_discharged_mil_m3',
         'Čištěné odpadní vody bez srážkových (mil. m3)': 'treated_excl_rain_mil_m3', 'Podíl čištěných odpadních vod (%)': 'share_treated_pct',
         'Počet ČOV': 'wwtp_count', 'Celková kapacita ČOV (tis. m3/den)': 'wwtp_capacity_tis_m3_d'}
    for r in t:
        if r and isinstance(r[0], str) and r[0].strip() in m:
            var = m[r[0].strip()]
            for y, v in zip(years, r[1:]):
                if isinstance(v, (int, float)):
                    add('CZ', y, var, round(float(v), 3), CSU_0207, 'quoted')
    # 2) MZe edition tables, newest edition first
    for d in sorted(NAT_SUPPLY, key=lambda d: -EDITIONS[d['ed']][0]):
        url = EDITIONS[d['ed']][1]
        for var, vals in d['v'].items():
            for y, v in zip(d['years'], vals):
                if v is None:
                    continue
                note = ''
                if var.startswith('losses_l_') and y <= 2003:
                    note = 'main operators only (printed with *)'
                if var.endswith('_tis'):
                    var2, v = var.replace('_tis', ''), int(round(v * 1000))
                    note = (note + ' ' if note else '') + 'printed in thousands'
                else:
                    var2 = var
                pg = d['page']
                if isinstance(pg, dict):
                    pg = pg['sewer' if ('sewer' in var or 'treated' in var or 'sewage' in var) else 'supply']
                add('CZ', y, var2, v, '%s p.%d (Tab. %s, column %d; data ČSÚ)' % (url, pg, d['table'], y), 'quoted', note)
    # 3) derived national values for years without a quoted figure (1990-1993)
    pop = {}
    t = xlsx_rows(os.path.join(RAW, 'csu', '32018124_0101.xlsx'))
    py = [int(y) for y in t[2] if isinstance(y, (int, float))]
    pv = [v for v in t[3][1:] if isinstance(v, (int, float))]
    end = dict(zip(py, pv))
    for y in py:
        if y - 1 in end:
            pop[y] = (end[y] + end[y - 1]) / 2 * 1000
    val = {(r['year'], r['variable']): r['value'] for r in rows if r['area'] == 'CZ'}
    for y in range(1990, 1994):
        if y not in pop or (y, 'share_supplied_pct') not in val:
            continue
        sup = pop[y] * val[(y, 'share_supplied_pct')] / 100
        add('CZ', y, 'pop_supplied', int(round(sup, -3)), CSU_0101 + '; ' + CSU_0207, 'derived',
            'mean of year-end populations x share supplied')
        for var, src in (('specific_use_total_l_cd', 'water_invoiced_mil_m3'),
                         ('specific_use_households_l_cd', 'water_invoiced_households_mil_m3'),
                         ('specific_use_produced_l_cd', 'water_produced_mil_m3')):
            if (y, src) in val:
                add('CZ', y, var, round(val[(y, src)] * 1e9 / sup / 365, 1), CSU_0101 + '; ' + CSU_0207, 'derived',
                    '%s / derived pop_supplied / 365' % src)
    # rain-water share of treated sewage (national), derived where both are quoted
    val = {(r['year'], r['variable']): r['value'] for r in rows if r['area'] == 'CZ'}
    for y in sorted({k[0] for k in val}):
        a, b = val.get((y, 'treated_incl_rain_mil_m3')), val.get((y, 'treated_excl_rain_mil_m3'))
        if a and b:
            add('CZ', y, 'ballast_share_pct', round((a - b) / a * 100, 1), 'see treated_incl_rain_mil_m3 / treated_excl_rain_mil_m3 rows', 'derived',
                'share of rain + infiltration (balastní) water in all treated sewage = (incl - excl rain) / incl')
    # 4) ČSÚ kraj tables 2016-2024
    rows_csu = parse_csu_kraje()
    for r in rows_csu:
        add(r['area'], r['year'], r['variable'], r['value'], r['source'], r['quality'], r['note'])
    # 5) MZe regional tables of each edition
    for r in parse_mz_regions():
        add(r['area'], r['year'], r['variable'], r['value'], r['source'], r['quality'], r['note'])
    # 6) derived regional specific use where not quoted (ČSÚ volumes / supplied population)
    val = {(r['area'], r['year'], r['variable']): r['value'] for r in rows}
    for (area, y, var), v in list(val.items()):
        if var != 'pop_supplied' or area == 'CZ':
            continue
        for out, src in (('specific_use_total_l_cd', 'water_invoiced_mil_m3'), ('specific_use_households_l_cd', 'water_invoiced_households_mil_m3')):
            if (area, y, src) in val:
                add(area, y, out, round(val[(area, y, src)] * 1e9 / v / 365, 1), 'see pop_supplied and %s rows' % src, 'derived',
                    '%s / pop_supplied / 365' % src)
    order = ['CZ', 'Jihomoravský', 'Olomoucký', 'Zlínský', 'Vysočina', 'Pardubický']
    rows.sort(key=lambda r: (order.index(r['area']) if r['area'] in order else 99, r['area'], r['variable'], r['year']))
    return rows


CSU_TABLES = {  # title prefix -> list of (column index after the name, variable, factor)
    '1.1.1': [(0, 'pop_total', 1), (1, 'pop_supplied', 1), (2, 'share_supplied_pct', 1)],
    '1.1.3': [(1, 'water_produced_mil_m3', 1e-3), (2, 'water_produced_groundwater_mil_m3', 1e-3)],
    '1.1.4': [(0, 'water_for_realisation_mil_m3', 1e-3), (1, 'water_invoiced_mil_m3', 1e-3), (2, 'water_invoiced_households_mil_m3', 1e-3)],
    '1.1.5': [(0, 'water_not_invoiced_mil_m3', 1e-3), (1, 'losses_mil_m3', 1e-3), (2, 'losses_pct', 1)],
    '1.2.1': [(1, 'pop_sewered', 1), (2, 'share_sewered_pct', 1), (3, 'pop_sewered_with_wwtp', 1)],
    '1.2.2': [(0, 'sewage_discharged_incl_rain_mil_m3', 1e-3), (1, 'sewage_discharged_mil_m3', 1e-3),
              (4, 'treated_incl_rain_mil_m3', 1e-3), (7, 'treated_rain_ballast_mil_m3', 1e-3)],
    '1.2.3': [(0, 'share_treated_pct', 1), (1, 'wastewater_to_rivers_mil_m3', 1e-3)],
}
CSU_TABLES_2024 = {  # new layout of the 2024 data (ČSÚ: not comparable with earlier years)
    '1.1.1': [(0, 'pop_total', 1), (1, 'pop_supplied', 1), (2, 'share_supplied_pct', 1)],
    '1.1.2': [(3, 'water_produced_mil_m3', 1e-3), (4, 'water_produced_groundwater_mil_m3', 1e-3)],
    '1.1.3': [(0, 'water_for_realisation_mil_m3', 1e-3), (1, 'water_invoiced_mil_m3', 1e-3), (2, 'water_invoiced_households_mil_m3', 1e-3),
              (4, 'specific_use_total_l_cd', 1), (5, 'specific_use_households_l_cd', 1)],
    '1.1.4': [(0, 'water_not_invoiced_mil_m3', 1e-3), (1, 'losses_mil_m3', 1e-3), (2, 'losses_pct', 1)],
    '1.2.1': [(1, 'pop_sewered', 1), (2, 'share_sewered_pct', 1), (3, 'pop_sewered_with_wwtp', 1)],
    '1.2.3': [(0, 'share_treated_pct', 1)],
}
KRAJE = {'Jihomoravský': 'Jihomoravský', 'Olomoucký': 'Olomoucký', 'Zlínský': 'Zlínský', 'Vysočina': 'Vysočina',
         'Pardubický': 'Pardubický', 'Česká republika': 'CZ'}


def parse_csu_kraje():
    out = []
    for d in sorted(glob.glob(os.path.join(RAW, 'csu', 'z20[12][0-9]'))):
        year = int(d[-4:])
        if year < 2016:
            continue  # 2015 data are .xls (no xlrd here); the MZe 2015 edition covers that year
        spec = CSU_TABLES_2024 if year >= 2024 else CSU_TABLES
        for f in sorted(glob.glob(os.path.join(d, '*.xlsx'))):
            t = xlsx_rows(f)
            title = next((str(r[0]) for r in t if r and r[0]), '')
            pref = title.strip().split()[0] if title.strip() else ''
            if pref not in spec:
                continue
            for r in t:
                if not r or not isinstance(r[0], str):
                    continue
                name = r[0].strip()
                if name not in KRAJE:
                    continue
                nums = [c for c in r[1:] if c is not None]
                for idx, var, fac in spec[pref]:
                    if idx < len(nums) and isinstance(nums[idx], (int, float)):
                        v = nums[idx] * fac
                        v = int(round(v)) if fac == 1 and var.startswith('pop') else round(v, 3 if fac != 1 else 2)
                        note = 'ČSÚ: from 2024 new survey method, not comparable with earlier years' if year >= 2024 else ''
                        if var == 'share_sewered_pct' and year >= 2024:
                            note += '; 2024 counts persons connected to sewerage, earlier years persons living in connected houses'
                        out.append(row(KRAJE[name], year, var, v,
                                       '%s (%s, table %s "%s")' % (CSU_VKVT % year, os.path.basename(f), pref, title[:60].strip()),
                                       'quoted', note))
            if pref == '1.2.2' and year < 2024:
                pass
    # derived ballast share by kraj
    vals = {(r['area'], r['year'], r['variable']): r['value'] for r in out}
    for (a, y, v), x in list(vals.items()):
        if v == 'treated_rain_ballast_mil_m3' and (a, y, 'treated_incl_rain_mil_m3') in vals:
            tot = vals[(a, y, 'treated_incl_rain_mil_m3')]
            out.append(row(a, y, 'ballast_share_pct', round(x / tot * 100, 1), 'see treated_rain_ballast_mil_m3 / treated_incl_rain_mil_m3 rows',
                           'derived', 'share of "srážkové (balastní)" water in all treated water at WWTPs'))
    return out


def parse_mz_regions():
    out = []
    for ed, (year, url) in EDITIONS.items():
        english = ed.startswith('en')
        pages = txt(ed)
        seen = set()
        for pi, page in enumerate(pages):
            for line in page.split('\n'):
                s = line.strip()
                for rx, area in REGIONS.items():
                    m = re.match(rx + r'\D*?\s{2,}(?=\d)', s)
                    if not m:
                        continue
                    v = numbers(s[m.end():], english)
                    kind = classify(v)
                    if not kind or (area, kind) in seen:
                        continue
                    if area == 'Jihomoravský' and year <= 2000:
                        area2 = 'Jihomoravský (old kraj, to 2000)'
                    elif area == 'Severomoravský':
                        area2 = 'Severomoravský (old kraj, to 2000)'
                    else:
                        area2 = area
                    seen.add((area, kind))
                    src = '%s p.%d (regional %s table, row "%s")' % (url, pi + 1,
                                                                       {'supply': 'water-supply', 'sewer': 'sewerage', 'spec': 'specific use and price'}[kind],
                                                                       m.group(0).strip())
                    if kind == 'supply':
                        names = [('pop_supplied', 1, int), ('share_supplied_pct', 1, float), ('water_produced_mil_m3', 1e-3, float),
                                 ('water_invoiced_mil_m3', 1e-3, float), ('water_invoiced_households_mil_m3', 1e-3, float)]
                    elif kind == 'sewer':
                        names = [('pop_sewered', 1, int), ('share_sewered_pct', 1, float), ('sewage_discharged_mil_m3', 1e-3, float),
                                 ('treated_excl_rain_mil_m3', 1e-3, float), ('share_treated_pct', 1, float)]
                    else:
                        names = [('specific_use_total_l_cd', 1, float), ('specific_use_households_l_cd', 1, float)]
                    for (var, fac, typ), x in zip(names, v):
                        x = typ(round(x * fac, 3))
                        out.append(row(area2, year, var, x, src, 'quoted', 'parsed from pdftotext layout'))
                    break
    return out


# --------------------------------------------------------------------------------------- irrigation, consumptive
def build_irrigation():
    rows = []
    url98 = EDITIONS['mz1998'][1]
    rows.append(dict(area='CZ', year=1998, variable='irrigation_facilities_area_ha', value=132000,
                     source=url98 + ' p.17 (Tab. 1.2.1 Infrastruktura vodního hospodářství v roce 1998: "Závlahová zařízení 132 tis. ha zemědělské půdy")',
                     quality='quoted', note='area equipped with irrigation facilities (not area actually irrigated)'))
    rows.append(dict(area='CZ', year=1998, variable='irrigation_facilities_privatised_area_ha', value=121000,
                     source=url98 + ' p.13 (text: of facilities intended for privatisation on >130 tis. ha, 121 tis. ha are private)',
                     quality='quoted', note=''))
    rows.append(dict(area='CZ', year=1998, variable='irrigation_facilities_for_privatisation_area_ha', value=130668.3,
                     source=url98 + ' p.22 (Tabulka 1.4.3.1 Přehled o privatizaci závlah, row Celkem)',
                     quality='quoted', note='area of irrigation facilities designated for privatisation (state facilities after 1991)'))
    # ČSÚ structural survey 2013 (table 17 Zavlažování)
    src = 'https://csu.gov.cz/docs/107508/eb7bdd1e-628c-a9d1-4f7a-68f9f876a5ec/27016614026.pdf (ČSÚ Strukturální šetření v zemědělství 2013, tab. 17 Zavlažování)'
    t = subprocess.run(['pdftotext', '-layout', os.path.join(RAW, 'csu', 'irr', '27016614026.pdf'), '-'], capture_output=True, check=True).stdout.decode('utf8')
    lines = t.split('\n')
    for i, l in enumerate(lines):
        s = l.strip()
        name = None
        if s.startswith('Czech Republic'):
            name = 'CZ'
        for k in ('Jihomoravský', 'Olomoucký', 'Zlínský', 'Vysočina', 'Pardubický'):
            if s.startswith(k):
                name = k
        if not name:
            continue
        v = numbers(re.sub(r'^[^\d]+', '', s), False)
        if len(v) >= 3:
            for var, x in zip(('irrigated_area_avg3yr_ha', 'irrigable_area_ha', 'irrigated_area_ha'), v[:3]):
                rows.append(dict(area=name, year=2013, variable=var, value=int(x), source=src, quality='quoted',
                                 note='reference year of the survey 2013 (file created Dec 2014)'))
    # Dyje sub-basin irrigation abstractions from the Dyje study (already in the repo)
    f = os.path.join(ROOT, 'data', 'human', 'abstractions_dyje_by_year.csv')
    with open(f, encoding='utf8') as fh:
        for r in csv.DictReader(fh):
            for col, var in (('sw_irrigation_mil_m3', 'irrigation_abstraction_surface_mil_m3'), ('gw_irrigation_mil_m3', 'irrigation_abstraction_groundwater_mil_m3')):
                if col in r and r[col] not in ('', None):
                    rows.append(dict(area='Dyje', year=int(r['year']), variable=var, value=float(r[col]),
                                     source=r.get('source', ''), quality=r.get('quality', ''),
                                     note='copied from data/human/abstractions_dyje_by_year.csv (Dyje study Graf 6)'))
    return rows


def build_consumptive(abstr):
    """Abstraction minus discharge by sector (PM and CZ), from the quoted MZe tables, plus Dukovany."""
    rows = []
    q = {(r['area'], r['year'], r['sector'], r['source_type']): r for r in abstr if r['quality'] == 'quoted' and r['area'] in ('PM', 'CZ')}
    for (area, year, sec, st), r in sorted(q.items()):
        if st != 'surface':
            continue
        dsec = 'public_sewerage' if sec == 'public_supply' else sec
        gw = q.get((area, year, sec, 'groundwater'))
        dis = q.get((area, year, dsec, 'discharge'))
        if not gw or not dis:
            continue
        a = r['volume_mil_m3'] + gw['volume_mil_m3']
        dval = dis['volume_mil_m3']
        note = {'public_supply': 'public supply abstraction vs public-sewerage discharge: different users; sewers also carry '
                                 'industrial, rain and infiltration water, so this is NOT a consumptive share',
                'energy': 'mostly cooling-tower evaporation (Dukovany, from 1985) in PM; includes pass-through transfers in some years',
                'total': 'all registered users; discharges include rain/infiltration water in sewers and mine water',
                }.get(sec, '')
        rows.append(dict(area=area, year=year, sector=sec, abstraction_mil_m3=round(a, 3), discharge_mil_m3=dval,
                         net_mil_m3=round(a - dval, 3), net_share_pct=round((a - dval) / a * 100, 1) if a else '',
                         source='%s; %s; %s' % (r['source'], gw['source'], dis['source']), quality='derived', note=note))
    # Dukovany nuclear power plant (abstraction from VD Mohelno vs. discharge to Skryjský potok)
    f = os.path.join(ROOT, 'data', 'human', 'major_users.csv')
    ab, di, src = {}, {}, {}
    with open(f, encoding='utf8') as fh:
        for r in csv.DictReader(fh):
            if 'Dukovany' not in r['name']:
                continue
            ey = int(r['edition_year'])
            for yy, col in ((ey, 'year_tis_m3'), (ey - 1, 'prev_year_tis_m3')):
                if r[col] in ('', None):
                    continue
                d = ab if r['kind'] == 'POV' else di
                if yy not in d or yy == ey:
                    d[yy] = float(r[col]) / 1000
                    src.setdefault(yy, set()).add(r['source'])
    for yy in sorted(set(ab) & set(di)):
        rows.append(dict(area='Dyje', year=yy, sector='energy (ČEZ JE Dukovany)', abstraction_mil_m3=round(ab[yy], 3),
                         discharge_mil_m3=round(di[yy], 3), net_mil_m3=round(ab[yy] - di[yy], 3),
                         net_share_pct=round((ab[yy] - di[yy]) / ab[yy] * 100, 1), source='; '.join(sorted(src[yy])),
                         quality='derived', note='VD Mohelno abstraction minus "odpadní kanál" discharge (data/human/major_users.csv); '
                                                 'the difference is cooling-tower evaporation and drift'))
    return rows


# ---------------------------------------------------------------------------------------------------- main
def write(name, rows, cols):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, '') for c in cols})
    print(name, len(rows))


def main():
    ab = build_abstractions()
    write('abstractions_by_sector.csv', ab, ['area', 'year', 'sector', 'source_type', 'volume_mil_m3', 'source', 'quality', 'note'])
    ps = build_public_supply()
    write('public_supply.csv', ps, ['area', 'year', 'variable', 'value', 'source', 'quality', 'note'])
    write('irrigation.csv', build_irrigation(), ['area', 'year', 'variable', 'value', 'source', 'quality', 'note'])
    long = []
    for r in build_consumptive(ab):
        for m in ('abstraction_mil_m3', 'discharge_mil_m3', 'net_mil_m3', 'net_share_pct'):
            long.append(dict(area=r['area'], year=r['year'], variable='%s|%s' % (r['sector'], m), value=r[m],
                             source=r['source'], quality='quoted' if m == 'discharge_mil_m3' or (m == 'abstraction_mil_m3' and 'Dukovany' in r['sector']) else 'derived',
                             note=r['note']))
    write('consumptive_share.csv', long, ['area', 'year', 'variable', 'value', 'source', 'quality', 'note'])


if __name__ == '__main__':
    main()

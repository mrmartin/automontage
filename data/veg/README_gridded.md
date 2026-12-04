# Gridded vegetation, forest-loss and land-cover history - Morava + Dyje box

Box: lon 14.4-18.7 E, lat 47.8-50.5 N (WGS84). Produced by
`python -m voda.download.veg_grids [step ...]` (file `voda/download/veg_grids.py`); raw downloads and
box caches live in `data/raw/veg/` (git-ignored), global archives are deleted as soon as the box is cut
(the script re-fetches them if a product file is deleted). Retrieved 2026-12-04.

General rules applied to every gridded product

* Cropping = all native pixels that overlap the box (so the outer row/column can stick out up to one pixel);
  no resampling or reprojection, except Hansen GFC, which is block-aggregated (exact means of 40 x 40 pixels).
* NetCDF4, zlib level 5; CF-1.8 lon/lat/time coordinates, `time` = centre of the compositing period plus
  `time_bnds`; packed int16 with `scale_factor` where the source was integer.
* No gap filling, no interpolation, no smoothing by us. Quality layers are copied where the product has
  them; masking is stated per variable in the attribute `quality_handling`.
* Licence/citation are in the global attributes of every file.

SUMMARY_PLACEHOLDER

---------------------------------------------------------------------------------------------------------

## 1. Leaf area index / NDVI

### 1.1 `lai_gimms4g.nc` - GIMMS LAI4g V1.2, AVHRR-MODIS consolidated (long record no. 1)

* Source: Zenodo https://doi.org/10.5281/zenodo.8281930, files
  `GIMMS_LAI4g_AVHRR_MODIS_consolidated_{1982_1990,1991_2000,2001_2010,2011_2020}.zip` (version V1.2, 2023-08-25).
* Citation: Cao, S., Li, M., Zhu, Z., et al. (2023) Spatiotemporally consistent global dataset of the GIMMS
  leaf area index (GIMMS LAI4g) from 1982 to 2020. ESSD 15, 4877-4899, doi:10.5194/essd-15-4877-2023. Licence CC BY 4.0.
* Time: 1982-01 to 2020-12, half-monthly (days 1-15 and 16-end of month), 936 steps. Grid 1/12 degree, 33 x 53 cells.
* Variables: `LAI` (m2 m-2), `QC` (two-digit code; see variable comment; 2004-2020 has no QC = -1).
* Processing: box cut from each global GeoTIFF, fill 65535 -> NaN, x0.001. No QC masking (product is
  gap-filled; QC kept).
* Construction / known consistency issues: 1982-2003 is AVHRR (BPNN trained on Landsat-derived LAI, driven by
  GIMMS NDVI3g / PKU-NDVI inputs); **2004-2020 is reprocessed MODIS C6 LAI**, consolidated pixel-wise to the
  AVHRR series (random forest / linear matching over the overlap). The authors report the consolidation removes
  the level offset, but the trend after 2004 is a MODIS trend; a test with the AVHRR-only version
  (`lai_gimms4g_avhrronly.nc`, see 1.2) is the check. AVHRR issues inherited from NDVI3g: NOAA satellite
  changes (NOAA-7/9/11/14/16/17), orbital drift of NOAA-11 and NOAA-14 (later overpass -> larger solar zenith
  angle, spurious browning in the late 1980s/1990s), Pinatubo aerosol 1991-1993, snow/cloud contamination in
  winter (QC 2), saturation of NDVI-based LAI above ~LAI 5 in dense forest.

### 1.2 `lai_gimms4g_avhrronly.nc` - GIMMS LAI4g V1.2, AVHRR only (splice check)

* Same record, files `GIMMS_LAI4g_AVHRR_solely_*.zip`, 1982-2015, no MODIS consolidation. QC = NDVI3g QC
  (0 good, 1 spline, 2 possible snow/cloud). Same caveats as 1.1 for the AVHRR part; additionally contains the
  NOAA-16 -> NOAA-17 -> NOAA-18/19 transitions of the 2000s that the consolidated version replaces with MODIS.

### 1.3 `ndvi_pkugimms.nc` - PKU GIMMS NDVI V1.2, AVHRR-MODIS consolidated

* Source: https://doi.org/10.5281/zenodo.8253971 (`PKU_GIMMS_NDVI_AVHRR_MODIS_consolidated_*.zip`, V1.2).
* Citation: Li, M., Cao, S., Zhu, Z., et al. (2023) ESSD 15, 4181-4203, doi:10.5194/essd-15-4181-2023. CC BY 4.0.
* Time: 1982-01 to 2022-12, half-monthly; 1/12 degree. `NDVI` (1), `QC` (three digits, see comment).
* Processing as 1.1 (fill 65535 = non-vegetated or NDVI <= 0 -> NaN).
* Issues: 1982-2002 AVHRR (Landsat-calibrated GIMMS NDVI, with corrected NOAA-AVHRR orbital drift/sensor
  degradation, but still NOAA transitions and drift as above); 2003-2022 MODIS NDVI consolidated to it.
  NDVI saturates at high biomass and is sensitive to soil background and snow; it is a greenness index, not LAI.
  Not independent of LAI4g (same group, same AVHRR input chain).

### 1.4 `lai_noaacdr.nc` (daily) and `lai_noaacdr_monthly.nc` - NOAA CDR AVHRR/VIIRS LAI (long record no. 2, independent chain)

* Source: NOAA Open Data Dissemination bucket https://noaa-cdr-leaf-area-index-fapar-pds.s3.amazonaws.com/data/<year>/
  (anonymous; read with HTTP range requests, only the HDF5 chunks covering the box were transferred, ~2 MB of
  ~6.5 MB per day). NCEI THREDDS/HTTPS (www.ncei.noaa.gov) is blocked from this machine.
* Products: AVHRR-Land v005 `AVH15C1` 1981-06-24 to 2013 (NOAA-7, 9, 11, 14, 16, 18, 19 GAC, LTDR v5 surface
  reflectance), VIIRS-Land v001 `NPP15C1` (S-NPP) from 2014 and `JP115C1` (NOAA-20) later; the satellite of each
  day is in variable `satellite` (flag_meanings).
* Citation: Claverie, M., Matthews, J.L., Vermote, E.F., Justice, C.O. (2016) A 30+ year AVHRR LAI and FAPAR
  climate data record: algorithm description and validation. Remote Sens. 8, 263; Vermote, E. & NOAA CDR Program
  (2019) NOAA CDR of AVHRR LAI and FAPAR, v5, doi:10.7289/V5TT4P69. NOAA CDR open data, no use restrictions.
* Grid 0.05 degree (54 x 86 cells), daily (VIIRS files are LTDR v002 / product v2r0). FAPAR is in the source but was **not** extracted (halves the
  decompression work; can be added in `_cdr_read`).
* Variables daily: `LAI` (all retrievals, only fill/out-of-range removed), `QA` (bit field: bits 0-1 quality
  0 OK / 1 cloudy / 2 invalid input / 3 out of range; bits 2-5 biome; bit 6 BRDF; bits 7-8 domain).
  Monthly: `LAI` = mean of days with QA bits 0-1 == 0 (and 0 <= LAI <= 7), `n_obs` = number of such days;
  NaN where there was none. Daily AVHRR GAC retrievals over Central Europe are mostly cloud-flagged, so monthly
  composites are noisy and winter months often empty; check `n_obs`.
* Issues: it is an independent algorithm (neural net trained on MODIS LAI, applied to LTDR BRDF-corrected AVHRR
  surface reflectance) but still suffers from the AVHRR satellite sequence and orbital drift (NOAA-11 1992-94,
  NOAA-14 1998-2000, NOAA-16 2003-2005 end-of-life drift), GAC sampling, residual cloud and snow; **an
  algorithm/sensor break AVHRR -> VIIRS at 2014** (the VIIRS CDR was designed for continuity but is a different
  sensor and retrieval) and S-NPP -> NOAA-20. Do not compute a single linear trend across 2013/2014 without
  testing for a step.

### 1.5 `lai_globmap.nc` - GLOBMAP LAI V3 (long record no. 3)

* Source: https://doi.org/10.5281/zenodo.12698637 (`*_TIFF.rar`, version 3.0, 2024-07-09). CC BY 4.0.
* Citation: Liu, Y., Liu, R., Chen, J.M. (2012) Retrospective retrieval of long-term consistent global leaf area
  index (1981-2011) from combined AVHRR and MODIS data. JGR 117, G04003.
* Time: 1981-07 to 2023-12; half-monthly 1981-2000 (AVHRR), 8-day 2001- (MODIS). 0.0727 degree (8 km).
* Processing: box cut from each global GeoTIFF; values outside 0-1000 -> NaN (the files also carry the flag
  values -100 and -20, which are dropped); x0.01. No QC layer in the TIFF distribution; MODIS-era
  cloud-contaminated values were already replaced by the producers (spline capping).
* Unpacking: unar 1.10 (the only RAR tool on the machine) stops a few hundred kB before the end of ~25 % of the
  members of these RAR5 archives. The GeoTIFFs are uncompressed, row-major int16 from byte 8 with the
  directory at the end, so the box rows (about 26 % into the file) are inside the decoded part. They were used
  only if (1) the raw layout reproduces the GDAL read on every intact member, (2) the decoded part reproduces
  the permanent zero/non-zero pixel masks of the intact members of the same archive (>= 99.9 % / 99.5 %),
  (3) the box correlates (r >= 0.8) with the nearest intact time steps. 412 of 416 such members passed and
  are marked in the variable `recovered` (= 1); 4 failed the mask test and are missing
  (half-months starting 1981-07-01, 1984-02-16, 1989-04-01, 1999-10-01).
* Issues: the AVHRR part is derived from GIMMS NDVI through pixel-wise relations fitted to MODIS LAI in
  2000-2006, so it shares the AVHRR input with LAI4g (not fully independent) and inherits NOAA drift; the
  AVHRR->MODIS switch is at 2000/2001 and the time step changes there.

### 1.6 `lai_muses_1km.nc` - MUSES (GLASS-algorithm) MODIS LAI 1 km monthly (MODIS-era record)

* Source: Zenodo, one record per year, "MUSES Leaf Area Index (LAI) Monthly Global 1km SIN Grid in <year>",
  tiles H18V03, H18V04, H19V03, H19V04 (RAR of HDF4). Record ids are in the file's `source` attribute
  (2000: 10.5281/zenodo.7892130 ... 2019: 10.5281/zenodo.7880371). Producer: Z. Xiao group, Beijing Normal
  University, https://muses.bnu.edu.cn/. CC BY 4.0.
* Citation: Xiao, Z. et al. (2014) IEEE TGRS 52, 209-223; Xiao, Z. et al. (2016) IEEE TGRS 54, 5301-5318.
* Time 2000-07 to 2019-12, monthly (the 2000 record holds July-December only), 234 steps; native MODIS
  sinusoidal 926.6 m grid, the x/y rectangle enclosing the box (325 x 409 px); 2-D `lat`/`lon` of pixel
  centres and a `sinusoidal` grid_mapping variable are included (use them to mask to the lon/lat box).
* Processing: HDF4 SDS `LAI_1KM` decoded with a minimal built-in HDF4 reader (single deflate-compressed int16
  SDS, zlib stream checked by its Adler-32; the reader refuses any other layout); 2000 (water) and values
  outside 0-1000 -> NaN; x0.01; `water` flag.
* Gaps from unpacking: the only RAR tool available (unar 1.10) fails on some RAR5 members; 12 of 960
  tile-months could not be decoded and are left as fill for that tile and month (all in the western H18
  tiles, i.e. roughly west of 15.2 E): H18V04 2001-03, 2002-04, 2007-04, 2012-02, 2014-01, 2015-07;
  H18V03 2006-01, 2009-12, 2018-02, 2019-02, 2019-07 (listed in the global attribute `unpacking_note`).
* Issues: GRNN retrieval from MODIS Terra(+Aqua) surface reflectance, temporally smoothed and gap-free by
  construction (so interannual anomalies are damped); MODIS Terra C5/C6 sensor degradation (blue/NIR drift,
  documented "browning" in C5 corrected in C6) may affect trends; ends 2019, i.e. misses most of the
  2019-2021 bark-beetle salvage peak and later years. HiQ-LAI (MODIS C6.1 reprocessed, 2000-2023) was
  available but only as 0.045 degree global files in 1.2 GB/yr zips (~29 GB) - not fetched (see "not obtained").

## 2. Forest loss and forest statistics

### 2.1 `forest_gfc_1km.nc` - Hansen/UMD Global Forest Change GFC-2025-v1.13 aggregated to 0.01 degree

* Source: https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/ tiles `50N_010E`,
  `60N_010E`, layers `treecover2000`, `lossyear` (tiles shared with `voda.download.grids hansen` in
  `data/raw/grids/hansen_gfc/`). Licence CC BY 4.0. Citation: Hansen, M.C. et al. (2013) Science 342, 850-853.
* Grid: 0.01 degree (270 x 430 cells, ~1.11 km N-S x 0.71-0.75 km E-W), each cell the exact mean of the 40 x 40
  one-arcsecond pixels inside it. Years 2001-2025.
* Variables: `treecover2000` (fraction of cell with canopy > 5 m in 2000), `loss_area_frac(time,..)` (fraction
  of cell pixels with first stand-replacing loss in that year), `loss_canopy_frac(time,..)` (sum of
  treecover2000 of the lost pixels / pixel count = lost 2000-canopy area as fraction of the cell),
  `loss_area_frac_total`.
* Issues: "loss" = stand-replacing disturbance of any cause (clear-cut, salvage of beetle-killed spruce,
  windthrow, fire), not net change; regrowth/gain not included; a pixel can be lost only once. The
  algorithm and Landsat inputs changed over versions (improved detection from 2011 onward, Landsat 8 from
  2013, Landsat 9/Sentinel-2 not used), so the annual series is **not strictly homogeneous** (the producers
  advise caution comparing early and late years). Standing dead (grey) beetle trees are detected only once
  felled or defoliated, so loss lags the infestation by 0-2 years.

### 2.2 `forest_stats.csv` - Czech forest statistics (long table with provenance columns)

* Source: MZe "Zpráva o stavu lesa a lesního hospodářství ČR" (Zelená zpráva), report years 2015-2024,
  PDFs linked from https://mze.gov.cz/public/portal/mze/publikace/zprava-o-stavu-lesa-a-lesniho-hospodarstvi-cr ;
  the tables are parsed from the PDF text (`pdftotext`); each row carries the report, the PDF URL, the table
  title and the primary data source cited by the report (NLI/ÚHÚL, ČSÚ, VÚLHM).
* Contents: forest land by kraj (total area, PUPFL, stocked/unstocked forest land, forest cover %) for 2015 and
  2017-2024 (2016 report PDF has no extractable text); national species composition of stocked forest land
  (2000, 2010, 2015, 2020, 2023, 2024); national age-class distribution 1920-2024; national felling totals
  (selected years 2000-2024, ČSÚ); national registered spruce bark-beetle timber volume 2005-2024 (VÚLHM, read
  from the graph data labels by text position).
* Not obtained: kraj-level annual salvage ("nahodilá") and insect felling and age-class/species by kraj:
  ČSÚ (csu.gov.cz, czso.cz, vdb.czso.cz, data.csu.gov.cz), ÚHÚL (uhul.cz, nlp.uhul.cz), VÚLHM (vulhm.cz),
  data.gov.cz and Lesy ČR are all refused by the network proxy (HTTP 403). The reports give kraj bark-beetle
  volumes only in prose for the top kraje, which was not parsed.

## 3. Land-cover history

### 3.1 `clc_2000.tif`, `clc_2006.tif`, `clc_2012.tif`, `clc_2018.tif` + `clc_legend.csv` - CORINE Land Cover

* Source: the CLC **accounting layers** 2000/2006/2012/2018 (EEA / Copernicus Land Monitoring Service, 100 m),
  as redistributed in the LAMASUS package, Zenodo https://doi.org/10.5281/zenodo.12696960
  (`CLC_Annual_TS_<year>.tif`, v1.0, 2024-07-09); window read remotely (GDAL /vsicurl/), nothing global stored.
  The package also holds interpolated annual layers 2001-2017 (change year estimated from other data) - not
  used here, but can be cut with `clc(years=...)`.
* Licence: Copernicus data policy (free, full, open; credit "European Union, Copernicus Land Monitoring Service,
  European Environment Agency (EEA)"); LAMASUS package CC BY 4.0.
* Grid: EPSG:3035, 100 m, 3386 x 3271 px, bounds = the box transformed to LAEA and snapped outward to 100 m.
  Values = CLC raster grid codes 1-44 (mapping to the 3-digit CLC codes and labels in `clc_legend.csv`), 48 no
  data, 255 outside. Box shares 2000 -> 2018: non-irrigated arable (12) 42.1 -> 40.9 %, pastures (18) 5.7 -> 6.4 %,
  coniferous forest (24) 14.9 -> 14.5 %, transitional woodland-shrub (29) 1.6 -> 2.1 %, urban fabric (1+2)
  6.45 -> 6.56 %.
* Issues: accounting layers back-date later corrections so that 2000-2018 are mutually consistent; minimum
  mapping unit 25 ha (change MMU 5 ha), so small-field crop/grass changes are invisible; CLC 1990 is missing
  (not in the package; EEA/Copernicus servers blocked, see below).

### 3.2 `hildaplus_v2b_1960_2020_lulc.nc` - HILDA+ v2b, 1960-2020 annual, 0.01 degree

* Source: the harmonised LULC maps 1960-2100, Zenodo https://doi.org/10.5281/zenodo.15017066, file
  `SSP2_RCP45_global-f.tif`, bands 1960-2020 (= HILDA+ version 2b history; the scenario only affects 2021+).
  Window read remotely (GDAL /vsicurl/). HILDA+ v1.0 on PANGAEA (doi:10.1594/PANGAEA.921846) is blocked here.
* Citation: Winkler, K., Fuchs, R., Rounsevell, M., Herold, M. (2021) Global land use changes are four times
  greater than previously estimated. Nat. Commun. 12, 2501; harmonised product as above. CC BY 4.0.
* Variable `lulc` (classes 11 urban, 22 cropland, 33 pasture/rangeland, 441 managed forest, 442 unmanaged forest,
  55 unmanaged grass/shrubland, 66 sparse/no vegetation, 77 water, 0 ocean).
* Box shares (cells): cropland 55.8 % (1960) -> 51.9 % (1990) -> 50.3 % (2000) -> 43.6 % (2010) -> 42.6 % (2020);
  forest (441+442) 26.7 -> 29.6 -> 30.0 -> 30.6 -> 30.4 %; urban 4.7 -> 6.9 -> 7.0 -> 7.1 -> 7.1 %;
  unmanaged grass/shrub 3.6 -> 4.0 -> 4.6 -> 10.9 -> 11.6 %.
* Issues: HILDA+ is a data-fusion reconstruction (FAO statistics + multiple land-cover maps), 1 dominant class per
  cell; class switches can be step-like where input maps change (the 2000-2010 jump of grass/shrub at the
  expense of cropland is larger than in CLC and should be treated with care); managed vs unmanaged forest is
  modelled, not observed.

## 4. Not obtained / tried and failed

| Source | What | Reason |
|---|---|---|
| www.ncei.noaa.gov (THREDDS, HTTPS archive) | NOAA CDR LAI/FAPAR, NDVI | proxy 403 (host not allowed); used the AWS bucket instead |
| glass.umd.edu, www.glass.umd.edu | GLASS LAI AVHRR/MODIS | proxy 403; MUSES (same GLASS GRNN algorithm, MODIS 1 km) used instead |
| modis.ornl.gov (ORNL DAAC subset API), opendap.cr.usgs.gov, e4ftl01.cr.usgs.gov, ladsweb, data.lpdaac.earthdatacloud.nasa.gov | MOD15A2H/MCD15A3H, MOD13 | proxy 403 (and LP DAAC needs Earthdata login anyway) |
| planetarycomputer.microsoft.com | MODIS LAI/NDVI COGs | proxy 403 |
| modis-pds.s3.amazonaws.com | MODIS on AWS | 403 (bucket retired) |
| land.copernicus.vgt.vito.be, globalland.vito.be, land.copernicus.eu, dataspace.copernicus.eu, cloudferro | Copernicus GLS LAI 1 km/300 m | proxy 403 (and login needed) |
| image.discomap.eea.europa.eu, discomap.eea.europa.eu, sdi.eea.europa.eu, www.eea.europa.eu | CORINE 1990-2018 | proxy 403; CLC 2000-2018 taken from the LAMASUS Zenodo redistribution; **CLC 1990 not obtained** |
| cds.climate.copernicus.eu | ESA CCI land cover | proxy 403 (and account needed) |
| doi.pangaea.de, hs.pangaea.de, download.pangaea.de | HILDA+ v1.0 | proxy 403; v2b history from Zenodo used |
| csu.gov.cz, czso.cz, vdb.czso.cz, uhul.cz, vulhm.cz, data.gov.cz, lesycr.cz, ec.europa.eu (Eurostat) | forest statistics by kraj, salvage felling | proxy 403 |
| Zenodo 12615116 (HiQ-LAI v1.1, MODIS C6.1 reprocessed 2000-2023) | MODIS-era LAI to 2023 | reachable, but only global 0.045 degree GeoTIFFs inside 24 x 1.2 GB zips (~29 GB at ~3-4 MB/s, > 2 h); skipped for bandwidth/time - can be added in the same way as LAI4g |
| Zenodo 6363845 (STFLNDVI 1 km NDVI 1982-, MODIS tiles) | fused AVHRR/MODIS NDVI | reachable (h18+h19 tar.gz ~5.8 GB); not fetched - fused product, not independent; MUSES chosen for the MODIS era |

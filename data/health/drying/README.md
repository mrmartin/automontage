# Places where streams stopped flowing

* `sites.csv`: 152 marks read off the map in figure 2 of the final report of the project EKOSVÝST (VÚV TGM and Masaryk University, 2026,
  SS06010258, https://heis.vuv.cz/data/webmap/datovesady/projekty/ekosvyst/default.asp): Czech places where surface flow stopped at least once
  in 2000-2023. The report counts 546 in Czechia; marks that lie on each other cannot be separated in the picture (354 found). The picture is placed
  on the ground by fitting our rivers to its blue lines (0.42 km a pixel). `main_stem` = 1: on the main river of a water body.
* `sites_model.csv`: the same with the nearest reach and the model's dry days (2011-2025) of the reach and of the catchment's small streams.
* `test.csv`, `test.json`: the check (`python -m voda.health.drysites test`).
* `statemap_test.json`: all 17,000 km of small streams against the state map's mark "intermittent" (`... drysites statemap`): AUC 0.70 (0.68-0.71), 0.56 by size alone.

Result: 47 % of the places lie in the quarter of small-stream length that is driest in the model, 13 % in the wettest quarter (25 % by chance; AUC 0.66,
0.62-0.70). The 20 water bodies the report names as drying repeatedly have 143 model dry days against 124 (AUC 0.70, 0.59-0.78).
**The model fails on larger streams:** of 102 places with 3-300 km² of catchment only 6 % have over 30 dry days in the model. The places are not a random
sample: people look where they expect dry beds.

`larger_streams.csv` (`python -m voda.health.drysites larger`): what the 102 dry places on streams with 3-300 km² of catchment have in common, against all other
reaches of the same size. Not ponds (10 against 12 % have one within 1 km upstream, AUC 0.50), not gravel beds (0.53), wells only weakly (0.56). They lie lower (383 against
449 m), among more fields (46 against 38 % arable) and have fewer trees on the banks (31 against 39 %). With height, arable land, soil and size held equal, 24 points
more trees go with odds of being seen dry of 0.74 (0.59-0.92). A link, not a proof: people may walk along bare streams more, and a dry stream may lose its trees.
Within this size class the model's own dry days hardly tell the places apart (AUC 0.55, 0.42-0.68).

**Is the level of drying right?** Two outside marks, both weak. (1) The state map 1:10,000 draws 13 % of the small streams (order 1-2) as intermittent; under twelve rules of
drying our model has 39-82 % of them without groundwater flow for over 30 days a year (`data/results/health/rules_map.csv`). (2) The European project DRYvER trained a model of the
Velička (a side river of the Morava, 184 km²) on field observations; in its worst event about two thirds of the network were dry (Mimeau et al. 2025, HESS 29, 1615,
https://hess.copernicus.org/articles/29/1615/2025/, read only as a search extract: the site is not reachable from here). Ours has 54 % dry on the worst day of 1996-2025 with the main rule,
31-61 % with the twelve (`velicka.csv`, `python -m voda.health.rules velicka`). So the map undercounts, and our level is of the right order; the same paper sees drying spread along the main river,
which our model misses. Definitions differ in all three. Worth asking the authors for: the reach data of the Velička.

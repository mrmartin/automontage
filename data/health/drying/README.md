# Places where streams stopped flowing

* `sites.csv`: 152 marks read off the map in figure 2 of the final report of the project EKOSVÝST (VÚV TGM and Masaryk University, 2026,
  SS06010258, https://heis.vuv.cz/data/webmap/datovesady/projekty/ekosvyst/default.asp): Czech places where surface flow stopped at least once
  in 2000-2023. The report counts 546 in Czechia; marks that lie on each other cannot be separated in the picture (354 found). The picture is placed
  on the ground by fitting our rivers to its blue lines (0.42 km a pixel). `main_stem` = 1: on the main river of a water body.
* `sites_model.csv`: the same with the nearest reach and the model's dry days (2011-2025) of the reach and of the catchment's small streams.
* `test.csv`, `test.json`: the check (`python -m voda.health.drysites test`).

Result: 47 % of the places lie in the quarter of small-stream length that is driest in the model, 13 % in the wettest quarter (25 % by chance; AUC 0.66,
0.62-0.70). The 20 water bodies the report names as drying repeatedly have 143 model dry days against 124 (AUC 0.70, 0.59-0.78).
**The model fails on larger streams:** of 102 places with 3-300 km² of catchment only 6 % have over 30 dry days in the model. The places are not a random
sample: people look where they expect dry beds.

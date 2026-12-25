# Soot compounds (PAH) and home heating

* `homes_units.csv`: occupied homes by catchment and main heating fuel. Source: ČSÚ, census 2021, table per municipality
  (https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data, open data), spread to catchments with the same weights as the people.
  Czech part: 1,116,823 homes, 32,541 on coal, 117,439 on wood.
* `pah_yearly.csv`: soot compounds measured in rivers, by site and year (ČHMÚ open data, CC BY 4.0). Units µg/l; `n_less` counts samples
  under the detection limit. Some early years carry detection limits far over today's limits; do not use their means.

Test (`voda/health/air.py`, results in `data/results/health/air_*.csv`): 131 of 279 water bodies fail on soot compounds, 77 of them on no other
poison. The share that fails rises from 36 % in the quarter with the fewest coal and wood homes per km² to 72 % in the quarter with the most
(266 bodies; it holds in both sub-basins and with population and soil loss in the regression). It is a link, not a proof: at 41 sites measured in
2006-2008 no link was found.

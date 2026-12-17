# Presentation: bringing the water back

Builds the 24-slide deck on the two goals (water held in the basin, small streams as in 1961-1990).

* `deck_maps.py` renders the three maps (basin drying, rock groups) from the model's reaches and units.
* `deck_build.py` writes one HTML file per slide from the tables in `data/results/tables/`; charts are
  drawn as SVG with their labels as editable text. Image addresses in it point to the uploaded maps.
* `deck.json`, `deck.css`: the deck's index and shared styles.

Output paths in the scripts point to a scratch folder; change `OUT` to rebuild elsewhere.

## Czech version

* `deck_cs_make.py` makes `deck_build_cs.py` from the English builder by replacing every text
  (Czech number format: decimal comma, space between thousands; `lang="cs"` on each slide).
* `cs/deck.json` and `cs/cover.html` are the Czech index and cover, written by hand.

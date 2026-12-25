# Presentation: how to make the Morava basin healthy

Builds the 40-slide deck in English and Czech from the result tables.

    PYTHONPATH=. python docs/presentation/health_deck.py en OUTDIR      # OUTDIR/project: one HTML file per slide, deck.json, deck.css
    PYTHONPATH=. python docs/presentation/health_deck.py cs OUTDIR
    PYTHONPATH=. python docs/presentation/health_maps.py OUTDIR         # the maps (uploaded to the decks as pictures)

* `health_deck.py`: every slide with both languages side by side; the numbers come from `data/results/health` and `data/health`.
* `decklib.py`: text, table, chart and number helpers. `health_maps.json`: addresses of the uploaded maps.
* `deck.json`, `cs/deck.json`, `deck.css`: the base of each index and the shared styles.

The earlier decks (two goals, 28 slides) are in the git history up to commit 7cbde3e.

# voda-morava

Water-quantity model of the Morava and Dyje basin (Povodí Moravy, 25,379 km² including the
Austrian and Slovak headwaters): past (1961-2025, checked against observations), present,
and future to 2100 (CMIP6), with interventions that could improve the water situation.

* **Results:** [docs/REPORT.md](docs/REPORT.md)
* **How it works, assumptions, limits:** [docs/METHODS.md](docs/METHODS.md)
* **Data sources, licences, what could not be obtained:** [docs/DATA.md](docs/DATA.md)

## Layout

    voda/download/   downloaders (ČHMÚ, DIBAVOD/HEIS, eHYD, grids, Povodí Moravy documents, CMIP6)
    voda/prep/       observations -> tables, catchment skeleton, reach network, attributes, forcing
    voda/model/      runoff model (core), routing with reservoirs and use (route), parameters,
                     calibration, validation, reach-level flow, future climate, interventions,
                     experiments (project), MODFLOW hand-over (mf6_export)
    data/model/      units (2,918 catchments), reaches (55,611 stream segments), gauges, attributes
    data/human/      reservoirs, abstractions, discharges, minimum flows, transfers (from Povodí Moravy)
    data/results/    validation tables, ensemble tables, measure effects, reach statistics
    docs/            report, methods, data notes, figures

## Reproduce

    pip install numpy pandas numba xarray netCDF4 geopandas pyogrio rasterio scipy pyarrow matplotlib
    # 1. data (about 22 GB, several hours)
    python -m voda.download.chmi gis hydro natural char products gw climate
    python -m voda.download.dibavod && python -m voda.download.ehyd && python -m voda.download.foreign
    python -m voda.download.grids && python -m voda.download.pm && python -m voda.download.cmip6 all
    # 2. preparation
    python -m voda.prep.obs && python -m voda.prep.skeleton && python -m voda.prep.gauges_extra
    python -m voda.prep.reaches && python -I voda/download/drainage.py all
    python -m voda.prep.attrs units reaches && python -m voda.prep.forcing_extra && python -m voda.prep.forcing
    python -I voda/prep/human.py
    python -m voda.download.crops && python -m voda.download.veg_grids      # crop statistics, leaf area, land use
    python -m voda.prep.veg_history crops && python -m voda.prep.veg_history lai
    python -m voda.prep.veg_history landuse && python -m voda.prep.veg_history build
    python -m voda.download.resrules && python -I voda/prep/resoperation.py  # reservoir operation records
    # 3. model
    python -m voda.model.calibrate 200 1            # split-sample fit (1981-2010); each call continues from the stored parameters
    python -m voda.model.calibrate 80 2             #   (the stored set is the result of several such rounds)
    python -m voda.model.calibrate 220 5 final      # final fit (1966-2025), starts from the split-sample fit
    python -m voda.model.calibrate 120 6 final
    python -m voda.prep.res_rules documented && python -m voda.prep.res_rules inflow
    python -m voda.prep.res_rules fit               # reservoir rules from documents, measured outflow and storage
    python -m voda.model.project hist && python -m voda.model.validate
    python -m voda.model.project measures_obs && python -m voda.model.project reaches
    python -m voda.model.project future 2 && python -m voda.model.project select_models
    python -m voda.model.project measures_future 2 && python -m voda.model.project collect
    python -m voda.model.report

## Use from Python

    from voda.model.basin import Basin
    from voda.model import human, scenarios, project
    b = Basin("1986-01-01", "2025-12-31")
    theta = project.load_theta()
    base = b.run(theta, human=project._routing(project.present_system(b)))
    s = scenarios.make(b, theta, ["drain_block", "soil_health"], qmean=base["q"].mean(1))
    alt = b.run(theta, **s.run_kwargs())
    # base["q"], alt["q"]: daily discharge (m3/s) at the outlet of each of the 2,918 units

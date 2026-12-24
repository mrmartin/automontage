# How each measure could enter the daily water model

For a model with a soil store, fast runoff, a slow groundwater store (recession about 100-400 days) and small streams that
stop when groundwater inflow stops. Values are low / central / high. **L** = from literature (`effects.csv`), **D** = worked
out by us (`derived.csv`), **A** = our assumption, no measurement found. Strength 1-5 as in the README.

## Three rules that hold for all of them

1. **Storage below the new water level is filled once.** Lifting a bed or closing a ditch raises groundwater, but what lies
   below the new stream level never flows to that stream again; it feeds plants. Only water above that level helps low flow.
2. **How long water stays is set by width, not by volume** (D): `4 S L² / (π² T)`. A strip of 50 m in gravel on flysch drains
   in 0.4 / 1 / 4 days, a loamy strip of 50 m in 5 / 25 / 100 days, a lowland aquifer 500 m from the river in 20 / 76 / 200
   days, at 2 km in 320 / 1,200 / 3,200 days. Give each measure its own small store with that recession; do not add its water
   to the slow groundwater store of 100-400 days.
3. **Wet ground evaporates.** 1 mm a day more on the 26 m wide wetter strip takes 26 m³ a day per km (D), so the bank storage
   of a restored stream (570 m³/km) is gone in about three weeks without rain. Model studies of restored meadows (Hammersmark 2008,
   English Meadow) find more groundwater and *less* base flow for this reason.

## The measures

**1. Small stream restored (bed lifted, meanders). Strength 3; sign of the low-flow effect not settled.**
Extra valley store 120 / 570 / 4,200 m³ per km of stream (D, from L: rise 0.16 / 0.22 / 0.28 m, halved at 5 / 9 / 26 m,
pores A). A whole gravel valley floor lifted by 0.5 m: 2,500 / 10,000 / 32,000 m³ per km (A). Measured check: Šumava mires
3,200 m³ per km of closed ditch. Extra evaporation 13 / 26 / 52 m³/km a day in May-September while the strip is wet (A).
Low flow: use 0 as central; -90 % and "5-12 times" both exist, from mountain meadows in California.
*Trap:* all 77 flysch catchments of the core have thin gravel; all their small streams restored give 0.1 / 0.6 / 4.6 mm over the
catchments, once, against the 25 mm **every year** that the report asks for. The case for restoration is life and floods.

**2. Floodplain reconnected (lower Morava, Dyje). Strength 4 for nutrients, 2-3 for water.**
Flooded area gains groundwater 0.05 / 0.3 / 1.0 m times pores 0.10 / 0.15 / 0.20 (L at Soutok, pores A). Planned weir: up to 10 mil. m³
in 10-12 days on 1,700 ha. Removal 77 / 130 / 198 kg nitrate-N and 1.4 / 3.5 / 5.7 kg P per ha and year (L; centre = middle).
*Trap:* removal cannot exceed what the flood water brings in; cap it by flooded volume times concentration. No small stream gains.
Flood-peak numbers for the Morava pilot (seven dike relocations, Danube Floodplain project) could not be opened.

**3. Beaver. Strength 4 for floods, 2 for storage and low flow.**
1 / 3 / 7 dams per km of settled stream (A; 7 = one English site), each with 58 / 65 / 73 m³ of pond and 182 / 248 / 313 m³ of groundwater
(L, model): 240 / 940 / 2,700 m³ per km. Floods up to about yearly size -10 / -30 / -47 %; large floods 0. Pond surface evaporates like open water.
Nitrogen and phosphorus concentration: 0. Do not use the "+417 % low flow" of Cropton: one site, tiny flow.
*Trap:* only where slope, width and willows allow it, and where dams are not removed. On large lowland rivers they dig into dikes and
build no dams (our knowledge). Damage was 38 mil. CZK in 2001-2010 with 2,500-3,000 animals; now there are about 15,000.

**4. Leaky wood dams, check dams, forest roads. Strength 3 for small floods, 1-2 for base flow.**
Leaky dams: floods up to the 1-year one -5 / -10 / -27 %; base flow 0 / 0 / 0. Rock dams in Arizona: +28 % volume in one season; do not transfer.
Forest roads: move 2 / 9 / 25 mm a year of forest rain from soil to fast runoff (D from A: 15 / 40 / 80 m/ha), more where cut
slopes catch seepage. Cross drains into the stand give back perhaps 25 / 50 / 75 % (A).
*Trap:* on flysch the return is limited by percolation (about 0.5 mm a day), and the long Beskydy records (Červík, Malá Ráztoka) show no change
of yearly runoff from logging tracks. The road number is an upper bound worth a field test, not a result.

**5. Recharge of aquifers with winter river water. Strength 4 that it works, 2 for our sites. Strongest groundwater lever, but only in the lowland.**
Daily take = min(river flow above a threshold, basin area x 0.3 / 0.9 / 1.1 m a day, free pore space). 1 ha takes 0.3 / 0.86 / 1.1 mil. m³ in
100 winter days (L Káraný; low = A). First wetting loss 5 / 15 / 37 % (A; high L). Return to the river with 80 / 300 / 900 days: 500 m / 1 km / 1.7 km.
To hold 100 mil. m³ more on average: 460 / 120 / 40 mil. m³ a year for these three, so about 140 ha of basins in the central case.
*Where:* `catchment_potential.csv`. Gravel and sand aquifers cover 1,874 km² in the Czech part: Hornomoravský úval (650), lower Morava
(168), Soutok (217), Dyje, Jevišovka, Svratka, Jihlava (470), Haná and Blata (180), Bečva (105), upper Morava (90). Only **11 km² lie in the 108 core catchments.**
*Trap 1:* the present scenario (`skim_mar`) takes water only above twice the mean flow and lets it back in 4 months; its +4 mil. m³
measures that rule, not the potential. 8 m³/s for 100 winter days with a memory of 300 days would hold about 57 mil. m³ (15 to 170 for 80 to 900 days; D, before losses).
*Trap 2:* river loam lies over the gravel and must be dug through; water must be clean (waterworks at Ostrožská Nová Ves, Bzenec, Hodonín); high
groundwater leaves little room in winter, which is when there is water. Free pore space by borehole is the missing number.

**6. Controlled or closed drains. Strength 4 for nitrate, 3 for outflow, 1 for summer flow.**
Outflow of the drained area -15 / -30 / -40 %; shallow groundwater +20 / 40 / 70 cm while closed; nitrate load -19 / -50 / -82 %.
Of the water kept: most to evaporation and other paths, 10 / 25 / 50 % to groundwater (A). Drains add at most 5 % to a large flood.
*Trap:* the load falls because less water leaves by the pipe, not because the concentration falls; part of the nitrate goes with the groundwater.
For nitrate alone: grass on 20 % of the recharge zone gave -47 % (Dehtáře); a wetland on the drain outlet -65 % (Vysočina).

**7. Ponds and pools. Strength 4 that dense ponds lower flow.**
Open-water evaporation minus the evaporation of the land it replaces; one hectare takes 0.32 l/s from its stream in July (D; tank at Ústí nad
Orlicí, more in South Moravia). Networks of small reservoirs: yearly flow -0.2 / -13 / -36 %, floods up to -45 %. Seepage: 0 / 1 / 3 mm a day (A).
*When it helps:* the pond releases a set flow in drought, or lies off the stream and loses its water to sand or gravel.
*When it harms:* on-stream, topped up in summer. In the Czech survey streams dried more often where standing water passed 0.1 % of the area.
*Trap:* "+122 mil. m³ held" by ponds on 1 % of the farmland is +143 on the surface and -21 in soil and ground: not a gain for streams.

**8. Shade. Strength 4 that it cools, 3 for the size.**
Highest summer temperature -1.0 / -2.6 / -3.5 °C, mean -0.3 / -0.7 / -1.1 °C for canopy 53 against 19 % (D, 11 paired streams, Finland). Austrian models: -1 to -2 °C.
Works within 100-500 m. *Trap:* no gain in water; trees at the bank use groundwater in the driest weeks.

**9. Forest change. Strength 4 for each study, but they disagree on the sign.**
Recharge under broadleaves minus spruce: -34 (Liz) / +15 / +36 mm a year (Deštné); pine to beech +50 (Britz). As a share of
forest evaporation that is about -6 / +3 / +7 % less evaporation (judged by us, with 560 mm of forest evaporation). **The model uses 0 / 8 / 15 %: too high at the centre.**
Thinning works only when 40-60 % of the density is cut and is gone after 3-9 years. Beetle dieback above 30 % of a catchment: evaporation
-62 to -120 mm in Bavaria, nothing on the Šumava side, fading with regrowth.
*Trap:* the gain is in winter (snow caught by spruce), the loss in summer (beech transpires), so low flow can fall while yearly recharge rises.

**10. Drying and life:** see `stream_life.md`. **11. Nutrients in wetlands and buffers. Strength 4.**
Restored riparian wetland 52 / 150 / 337 kg N and 0.1 / 3 / 10 kg P per ha and year (L; centres are our reading); built wetland on drains 100 / 426 / 840 kg N per ha and year,
best at 0.5-1 % of the drained area. Dry buffer strip: about 33 % of N and 65 % of P in *surface* runoff (European model).
*Trap:* nitrate under a drained field passes below the strip in the pipe. Old farm soils release phosphorus when wetted.

**Soil care (already in the model).** The finding that it holds water in the soil and takes some from groundwater agrees with field models at seven European
sites, one of them Czech: reduced tillage lowers deep percolation by 10-25 % (Farkas et al. 2025, OPTAIN D4.3). Not a fault of our model.

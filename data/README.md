# CAMELS-US data

Input data for the hydrology testbed. **This folder is gitignored** (88M); it is
input, not build output, and cannot be regenerated here, so do not delete it.
`MANIFEST.sha256` is committed and holds the hash of all 135 files, so evidence
can be cited by path and hash.

Added 2026-11-11. Reorganized the same day: the full set arrived nested inside
the old four-basin folder as `camels_test/camels_us/`, which was confusing
(`camels_test` is no longer a test subset). Everything now lives under one
`camels_us/` tree. No file contents were altered; the one non-duplicate forcing
file from the old folder (03015500) was carried over.

## Layout

```
camels_us/
  basin_mean_forcing/daymet/<HUC>/<basin>_lump_cida_forcing_leap.txt
  usgs_streamflow/<basin>_streamflow_qc.txt
  camels_attributes_v2.0/camels_{name,topo,clim,hydro,soil,vege,geol}.txt
MANIFEST.sha256
```

## What is actually here, and the gap

| | present | needed for |
|---|---|---|
| Attributes (671 basins) | **complete** | threshold quantiles, basin stratification |
| Daymet forcing | **122 basins**, HUCs 01–02 only, full 1980–2014 span (12,788 days) | model input |
| USGS streamflow | **4 basins** (01022500, 01547700, 02064000, 03015500) | **recomputing any metric** |

The forcing is genuine full-span data, a real upgrade on the old 2000–2002
subset. But **streamflow is still only the original four basins**, and
streamflow is the observed series every metric is recomputed against. Without
it there is nothing for `recompute_metric` to check a claim against, so a
basin with forcing but no streamflow cannot carry a justification.

Two consequences, both recorded in `docs/DECISIONS.md` D6:

1. Phase 2's CAMELS step ("a pre-registered list of 100 basins stratified by
   snow fraction and baseflow index, 1980–2014") is **not possible yet**. Per
   `REWIRE_PLAN.md` Section 9, E2 and E3 run on synthetic basins only, and the
   four real basins stay a descriptive check.
2. 60 of the paper's 183 basins (HUCs 03 and 04) have no forcing here at all.
   This does not affect E1, which reads the stored per-basin metrics under
   `neural_hydro_runs/` rather than re-running the model.

To lift the restriction, add `usgs_streamflow/<basin>_streamflow_qc.txt` for the
basins that have forcing. No work done now has to be redone when they arrive.

## Formats

Forcing files have three header lines (latitude, elevation, area in m²) then a
header row `Year Mnth Day Hr dayl(s) prcp(mm/day) srad(W/m2) swe(mm) tmax(C)
tmin(C) vp(Pa)`, whitespace separated. Streamflow files are
`basin Year Mnth Day discharge(cfs) qc_flag`, with -999 for missing. The loader
in `gsn_hydro/legacy/hydro/data.py` searches HUC subfolders recursively, so both
the flat and HUC-nested arrangements work.

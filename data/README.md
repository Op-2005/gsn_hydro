# CAMELS-US data and analysis intermediates

Input data and stored analysis products for the hydrology testbed. **This folder
is gitignored** (889M); it is input and evidence, not build output, and cannot be
regenerated here, so do not delete it. `MANIFEST.sha256` is committed and holds
the sha256 of all 1,607 files, so evidence can be cited by path and hash.

Added 2026-11-11, in three deliveries the same day. The final delivery replaced
the earlier partial set and removed the `camels_us/` wrapper directory, so the
CAMELS subfolders now sit directly under `data/`. The loader in
`gsn_hydro/legacy/hydro/data.py` rglobs beneath whatever root it is given, so it
needed no change; `experiments/legacy/common.py` and `tests/test_legacy.py` were
repointed from `data/camels_us` to `data/`.

## Layout

```
basin_mean_forcing/daymet/<HUC>/<basin>_lump_cida_forcing_leap.txt
basin_mean_forcing/maurer/<HUC>/<basin>_lump_maurer_forcing_leap.txt
basin_mean_forcing/nldas/<HUC>/<basin>_lump_nldas_forcing_leap.txt
usgs_streamflow/<HUC>/<basin>_streamflow_qc.txt
camels_attributes_v2.0/camels_{name,topo,clim,hydro,soil,vege,geol,topology}.txt
analysis_intermediates/            see its own README
MANIFEST.sha256
```

## What is here

Counts are file counts; basin counts are distinct 8-digit gauge ids parsed from
filenames.

| | files | distinct basins |
|---|---|---|
| USGS streamflow | 674 | 674 |
| Daymet forcing | 680 | 677 |
| Maurer forcing | 244 | 144 |
| Attributes | 9 tables | 671 |
| Analysis intermediates | 7 | 183 / 150 |

**The streamflow gap is closed.** All 183 basins of the paper's component-0 study
set have an observed-discharge record, as do all 150 of the connected subset.
This is the measurement that matters, because streamflow is the observed series
every metric is recomputed against: before this delivery only 4 basins had one,
so no real-basin justification could be checked at all.

Measured on the 183 study basins, for the paper's test period 2005-01-01 to
2008-12-31:

- 183 of 183 have a complete record over the period: 1,461 days each, which is
  the correct leap-containing span.
- 0 basins have any missing (`-999`) value inside the period.
- 1,461 matches the `n_valid_days` column of
  `analysis_intermediates/flow_band_thresholds.csv` for every basin, which is
  independent evidence that the stored intermediates were computed against this
  same record.

Over the full 1980–2014 span the records are 9,557 to 12,784 days (median
12,784), and 135 of the 183 contain at least one `-999` somewhere outside the
test period. That is normal for CAMELS and is why the test-period check above is
reported separately.

All three forcing products — daymet, maurer and nldas — now cover every study
basin and every connected basin; `MANIFEST.sha256` is the authority on what is
actually present, and it is regenerated whenever the delivery changes. An
earlier version of this file recorded maurer as covering only a subset, which
was true of an earlier partial delivery and is no longer. The published study
used maurer, whose record ends in 2008, so an extension that needs the paper's
own forcing has it; any claim about a subset should still be checked against the
manifest rather than against this paragraph, because the scope schema compares
against what the evidence declares and not against prose.

## What this unblocks, and what it does not

Unblocked: E2 and E3 can now have a real-basin arm instead of being
synthetic-only, and the legacy CAMELS test runs against real data (it previously
skipped, which is why the suite went from 203 passed + 1 skipped to 204 passed).

Not changed by this delivery:

- E1 reads the stored per-basin metrics under `neural_hydro_runs/` rather than
  re-running the model, so it was never blocked on streamflow. What E1 was
  blocked on was the analysis intermediates, and those are now present; see
  `analysis_intermediates/README.md`.
- E4 still needs a real language-model agent and is unrun.
- Any pre-registered real-basin run is still a new run and needs its
  pre-registration committed first, with development seeds only. The presence of
  data is not authorization to tune on test seeds.

## Formats

Forcing files have three header lines (latitude, elevation, area in m²) then a
header row `Year Mnth Day Hr dayl(s) prcp(mm/day) srad(W/m2) swe(mm) tmax(C)
tmin(C) vp(Pa)`, whitespace separated. Streamflow files are
`basin Year Mnth Day discharge(cfs) qc_flag`, with `-999` for missing and a
flag of `A` (approved), `A:e` (estimated) or `M` (missing). Discharge is cubic
feet per second and needs basin area, from the forcing header or
`camels_attributes_v2.0/camels_topo.txt`, to convert to mm/day.

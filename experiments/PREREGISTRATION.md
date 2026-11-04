# Pre-registration

Written on 3 November 2026, after development and calibration on the development seeds and before any run on the test seeds.

## Data

Synthetic basins come from an HBV-like generator (snow, soil moisture, fast and slow reservoirs) with three archetypes: seasonal (snow-fed, groundwater-rich), flashy (warm, rain-driven, little storage) and mixed. The generator's structure differs from every model the strategies fit. Each basin has 12 years of daily data; the first 8 calendar years are calibration and the last 4 are validation.

* Development seeds 0–49 per archetype: used for every design decision, every bug fix, and the threshold grid.
* Test seeds 1000–1099 per archetype: used only by the frozen runs below.
* CAMELS-US: four basins (01022500, 01547700, 02064000, 03015500), 2000–2002, Daymet forcing. These have no ground-truth label and are reported descriptively next to the CAMELS attributes.

## Design changes made on development seeds

These are recorded because they were prompted by the system's own verifier, which is part of what the experiment is about.

1. The consistency verifier first compared every simulated signature against every measured one. A seasonal model was then rejected for not reproducing flashiness, which it never claimed to do. Each strategy is now checked only on the signatures its assumption commits it to: seasonal on mean flow, baseflow index and relative annual amplitude; flashy on mean flow, baseflow index and Richards–Baker index; hybrid on all four.
2. The first flashy model (fast and slow linear stores on raw rainfall, free intercept) reached acceptable NSE on development basins but reproduced a baseflow index of 0.08–0.12 against a measured 0.18–0.25. Its intercept had gone negative to mimic evaporative losses, which clipped low flows to zero. The verifier caught this; NSE did not. The flashy and hybrid models now use an IHACRES-style wetness-index loss module (Jakeman & Hornberger 1993), a non-negative intercept, and a slow store searched at one, two and four times the verified recession timescale.

## Thresholds and tolerances

Chosen by grid search on the development seeds only (`calibrate.py`, results in `results/calibration_grid.json`). The grid has 32 settings and every value in it has a stated reason:

* seasonal strength minimum 0.12 or 0.15 (harmonic R² of daily flow; no published cutoff exists, so these bracket the gap between the development regimes);
* Richards–Baker minimum 0.5 or 0.6 (no published absolute cutoff; Baker et al. 2004 report 0.03–1.32 across 515 Midwestern gauges);
* hybrid fraction 0.4 or 0.5 (both signals at that fraction of the single-regime threshold);
* consistency relative tolerance 0.25 or 0.35 (Euser et al. 2013 score each signature as 1 − |1 − S_mod/S_obs| and treat 0.65 as the floor of "high" performance, which corresponds to a relative error of 0.35);
* baseflow-index absolute floor 0.05 or 0.08 (spread of BFI across reasonable filter choices on development basins).

Fixed, not searched: period band 330–400 days, BFI maximum 0.30 for the flashy assumption, validation NSE minimum 0.5, runoff ratio maximum 1.0, consistency rule "maximum scaled disagreement ≤ 1".

The selected setting (development accuracy 0.90: seasonal 1.00, flashy 0.82, mixed 0.88) is seasonal strength ≥ 0.15, Richards–Baker ≥ 0.5, hybrid fraction 0.4, consistency relative tolerance 0.35 and BFI floor 0.08. It is written to `frozen_thresholds.json` and is not changed afterwards.

The determinism wrapper's tolerances come from method spread on development basins (`calibrate_tolerance.py` → `frozen_tolerance.json`): for each quantity, σ = max(abs, rel·|value|) with rel the 95th percentile of the relative standard deviation across valid variants and abs its median absolute standard deviation. The gluing test uses α = 10⁻³.

## Hypotheses and how they will be judged

**H1 (structure picks the right strategy).** On test seeds, the full goal structure chooses the strategy matching the generating archetype in at least 80% of basins overall, and the unstructured "best validation NSE" baseline chooses the matching strategy less often, because the most flexible model wins on score regardless of regime.

**H2 (the verifier earns its place).** Removing the consistency goals increases the rate at which a strategy whose model does not reproduce its signature evidence is accepted. Reported as the change in accuracy and in the confusion matrix.

**H3 (the sheaf condition binds).** For plausible hallucination and wrong-basin faults, type checks detect almost nothing, per-claim plausibility detects some, and the gluing test across versions and anchors detects most, at a clean false-positive rate at or below 1%. If the pairwise Bonferroni test matches the gluing test, that will be reported as such: with identity restriction maps and full reports, the gluing test should not be expected to beat it on detection, and its value is calibration, localization and non-identity maps.

**H4 (wrapping AI in determinism).** At per-call error rates of 10–30%, the sheaf-wrapped system keeps its strategy choice in agreement with the error-free run more often, and lets fewer silently wrong records through, than the unwrapped system or retry-only wrapping, at the cost of more model calls and some abstentions.

Every number reported comes from a single run of the scripts as committed; no test-seed result is used to change anything.

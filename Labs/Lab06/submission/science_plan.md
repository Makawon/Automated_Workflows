# My scientific product

Name:
Snow-Free Surface & Snow Cover Contrasts via Normalized Difference Snow Index (NDSI)

Scientific question:
How does snow-covered surface extent compare between a high-contrast alpine/mountain ridge and a nearby forested/valley sub-basin across distinct seasonal/weather conditions, and how much does changing the NDSI threshold shift classified snow area within clear, snow-unambiguous pixels?

Product name, method/equation and authoritative source:
- Product name: Normalized Difference Snow Index (NDSI) snow-presence mask and snow-covered area metric.
- Equation:
  $$\text{NDSI} = \frac{B3 - B11}{B3 + B11}$$
  where $B3$ is Sentinel-2 MSI Green (~560 nm) and $B11$ is Sentinel-2 MSI SWIR 1 (~1610 nm), using a standard snow-classification rule such as $\text{NDSI} > 0.42$ (with optional supporting checks against bright/non-snow confusion).
- Authoritative source: Sentinel-2 NDSI methodology (Sentinel Hub / Copernicus Sentinel-2 MSI snow-mapping conventions, e.g., Sentinel Hub Custom Script for NDSI and ESA EO4Society snow cover mapping guidance).

Required bands and why they measure the relevant property:
- **B3 (Green, 10 m native resolution, ~0.56 µm):** Snow has high reflectance in visible wavelengths, giving a strong numerator/denominator signal when present.
- **B11 (SWIR 1, 20 m native resolution, ~1.61 µm):** Snow strongly absorbs short-wave infrared radiation whereas most ice/water clouds remain bright in SWIR, providing the key spectral contrast that separates snow from clouds and bare/vegetated ground.
- **SCL (Scene Classification Layer, 20 m, if used for masking):** Identifies cloud, cloud shadow, cirrus, snow/ice, water, and invalid/no-data pixels so non-clear or ambiguous pixels can be handled explicitly.

AOI name(s), exact bbox(es), and reason for selecting them:
- **AOI 1 — Tatra Ridge & Valley Window (`tatry-morskie-oko-small`):** Small test bounding box (`[20.055, 49.185, 20.090, 49.210]`, WGS84 lon/lat, ~2.5 km × 2.8 km). Chosen because steep elevation gradients, rocky ridges, and valley/forest pockets create sharp spatial transitions in snow persistence and solar illumination, making visual inspection in a small window fast and clear.
- **AOI 2 — Lowland / Rolling Foothill Comparison Window (`malopolska-foothill-small`):** Small secondary bounding box (`[20.020, 49.680, 20.055, 49.705]`, WGS84 lon/lat, ~2.5 km × 2.8 km). Chosen as a lower-elevation contrast area where snow is ephemeral/transient rather than persistent, allowing comparison of snow presence across distinct terrain regimes.

Acquisition IDs and dates; why these dates are appropriate:
- **Acquisition 1 (Winter / snow-present candidate):** e.g., `S2*_MSIL2A_20260118T...` (mid-January 2026, exact granule ID from catalogue/STAC). Appropriate because winter solar angles and cold temperatures in southern Poland favor genuine snow accumulation in mountain and foothill areas.
- **Acquisition 2 (Spring melt / snow-free or transitional candidate):** e.g., `S2*_MSIL2A_20260422T...` (late April 2026, exact granule ID from catalogue/STAC). Appropriate because spring warming and snowmelt contrast strongly with winter conditions, testing whether the product detects snow retreat and avoids false snow detections on bare soil, meltwater, or emerging spring vegetation.

Preparation choices: calibration source, target grid, SCL exclusions, domain restrictions:
- **Calibration source:** Sentinel-2 Level-2A (BOA surface reflectance; harmonize DN scaling consistently with the processing baseline, e.g., dividing L2A reflectance DNs by `10000` after accounting for baseline radiometric offset if applicable).
- **Target grid:** Common projected CRS (e.g., UTM zone `34N`, `EPSG:32634`) at a consistent pixel resolution (e.g., `20 m` grid to align natively with `B11` and `SCL`, or explicitly resampled `10 m` `B3` onto `20 m` with documented resampling method).
- **SCL exclusions:** Exclude pixels flagged as no-data (`0`), saturated/defective (`1`), cloud shadows (`3`), cloud medium/high probability (`8`, `9`), and thin cirrus (`10`) prior to computing area metrics; treat `SCL == 11` (snow/ice) carefully so it does not circularly force or mask out NDSI evaluation without recording the mask rule.
- **Domain restrictions:** Compute NDSI only where `B3 + B11 > 0` (avoiding division by zero or sign flips on invalid/zero pixels), and restrict area statistics strictly to valid, unmasked ("observed") pixels within the AOI.

Output layers, metric(s), and their units:
- **Output layers:**
  1. Continuous `ndsi` raster (dimensionless index in `[-1, 1]`, `NaN` outside valid/observed pixels).
  2. Binary `snow_mask` raster (`1` = snow candidate meeting threshold within valid/observed pixels, `0` = non-snow valid pixel, nodata outside).
- **Metrics and units:**
  - `snow_area_m2` (square meters, $\text{m}^2$): sum of valid snow-classified pixel areas within the AOI.
  - `observed_area_m2` (square meters, $\text{m}^2$): total area of valid, unmasked pixels evaluated in the AOI.
  - `snow_fraction` (dimensionless ratio or `%`): $\text{snow\_area\_m2} / \text{observed\_area\_m2}$.

One scientifically meaningful parameter to vary:
- **NDSI classification threshold** (e.g., `0.42` baseline vs. `0.35` more permissive vs. `0.50` more conservative), measuring how sensitive `snow_area_m2` and `snow_fraction` are to threshold choice across each AOI and date.

What observation or reference could reveal a wrong implementation?
- **Visual / RGB + SWIR false-color inspection and reference imagery:** Comparing `snow_mask` against true-color (`B4, B3, B2`) and SWIR false-color (`B12, B11, B4` or `B11, B8A, B4`) composites, high-resolution reference basemaps, or `SCL` snow/water/cloud flags. If water bodies, dark forests, or bare fields get high NDSI values—or if `observed_area_m2` exceeds the AOI area or `snow_area_m2` exceeds `observed_area_m2`—that points to a band swap, wrong numerator/denominator order, unscaled/mismatched units, or flawed pixel masking.

Main limitation or confounding factor:
- **Clouds vs. snow and terrain/mixed-pixel effects:** Dense or semi-transparent clouds, cloud shadows, and steep-slope topographic shadows can mimic or obscure the NDSI signature, while mixed pixels along snow edges, forest canopies, or slush/wet snow can shift NDSI across the threshold—meaning `snow_fraction` reflects clear-sky observed pixels rather than guaranteed full-AOI ground truth.
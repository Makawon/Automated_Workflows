# Lab 06 investigation

Name and package version: exact_environment_v1, 1.0.0

## Common exercise

Expected requests, first-run attempts, second-run attempts: 6, 6, 0

Why six requests are not six acquisition dates: Requests can be made for many bands of a certain area image, thus resulting in more requests than acquisition dates.

How a third input band enters the processing interface: A new product class needs to be defined in `products.py`, where `required_bands` is a 3-element tuple of distinct band roles, while keeping `"scl"` out of `required_bands` and `"valid_mask"` out of `output_roles`, setting `output_roles` and `primary_role`, and implementing `calculate(self, bands, valid, parameters, pixel_area_m2)` to read all three bands from `bands`. Four registered `processing_artifacts` are needed in the catalogue: the three required band assets and `"scl"`. Each registered artifact must have a verified file on disk, a valid single-band header matching its raster metadata, and matching scene/AOI lineage. Parts of the runner that already handle a third band are: `run`, `load_manifest`, `load_product`, `execute` $\rightarrow$ `prepare`, `validate_result`, `execute`, `inspect_member`, `result_evidence`, `reconcile`.

Cloudy/clear river comparison: raw coverage, usable coverage, candidate water area:

| Metric | 4 June (`attempt-e0fc607340514032b674c11b20ed7250`) | 5 June (`attempt-6a8e74d228e143e89769e049d5993bc8`) |
| --- | --- | --- |
| Raw coverage | `1.0` (`11,926` px) | `1.0` (`11,926` px) |
| Usable coverage | `0.4760` (`5,677` px; `2,270,800.0 m²` observed) | `0.9940` (`11,854` px; `4,741,600.0 m²` observed) |
| Candidate water area | `130,000.0 m²` (`325` px) | `231,200.0 m²` (`578` px) |
| QC outcome | `rejected` (`< 0.5`) | `accepted`

The `101,200.0 m²` difference is insufficient evidence of real water change because 4 June masks out `6,249` AOI pixels (mostly cloud/shadow) as `NaN` rather than classifying them, yielding unequal observed footprints, mixed 20 m boundary pixels near `threshold = 0.0`, and potential cloud/shadow edge artifacts.

For a fair comparison, candidate water needs to be evaluated only on pixels valid in both runs, river-channel presence needs to be verified in that intersection, and shared-mask water fraction needs to be compared alongside visual/SCL inspection.

What disabling cloud screening changed, and what this means scientifically:

| Metric | `nodata_only` (4 June, `attempt-0c734f8fae684470861a1d4a2e81bc75`) | Screened `scl` (4 June, `attempt-e0fc607340514032b674c11b20ed7250`) |
| --- | --- | --- |
| Excluded SCL | `[0, 1]` | `[0, 1, 2, 3, 7, 8, 9, 10, 11]` |
| Valid / clear pixels | `11,926` (`1.0`; `4,770,400.0 m²` observed) | `5,677` (`0.4760`; `2,270,800.0 m²` observed) |
| Candidate water | `233,600.0 m²` (`584` px) | `130,000.0 m²` (`325` px) |
| QC outcome | `review` (`cloud_screened: false`) | `rejected` (`0.4760 < 0.5`)

A high fraction of finite values does not establish scientific usefulness because `nodata_only` keeps `6,181` cloud/shadow pixels in the output, producing finite MNDWI/water values from contaminated radiometry and inflating candidate water area with potential cloud/shadow artifacts.

Effect of changing the MNDWI threshold; request identity evidence:

| Metric | Original `threshold = 0.0` (`attempt-6a8e74d228e143e89769e049d5993bc8`) | New `threshold = 0.15` (`attempt-84563ee0dc704aae8fe9ec3832f3775a`) |
| --- | --- | --- |
| Observed / valid pixels | `11,854` (`4,741,600.0 m²`) | `11,854` (`4,741,600.0 m²`) |
| Candidate water pixels | `578` | `454` (`-124` px) |
| Candidate water area | `231,200.0 m²` | `181,600.0 m²` (`-49,600.0 m²`, `-21.5%`) |
| `request_id` | `request-d040bd7793ef5110c396b46d2f13a83c3a83d6546aa671e1037edb63a11d1e5b` | `request-9bedf5ea1564849d9341f64924d10417b634c142f8c7df21eca60902385bcac0`

Raising `threshold` from `0.0` to `0.15` removes `124` marginal pixels, while underlying `MNDWI` stays identical. To choose and validate an appropriate threshold, we need to calibrate against independent reference data using confusion-matrix/ROC or IoU metrics on held-out validation pixels, and check sensitivity across thresholds rather than relying on an uncalibrated cutoff.


In `planning.py`, `request_id = "request-" + digest(spec)` hashes the full `spec` dictionary—including `"parameters": parameters_for(product, ...)`—so changing `threshold` from `0.0` to `0.15` produces a new `request_id` and triggers a new execution attempt instead of reusing the `threshold = 0.0` result.

QC policy change: assessment IDs before/after, and processing-attempt count:

* **Assessment IDs before:** `1` through `13`
* **Assessment IDs after:** `14` through `19`
* **Processing-attempt count:** `0` new attempts started, leaving the total at `8` existing attempts in the database

One useful SQL query and what its actual output tells me:

```sql
SELECT a.request_id, a.attempt_id,
       json_extract(r.normalized_json,'$.product.name') AS product,
       o.role, o.artifact_id
FROM processing_attempts AS a
JOIN processing_requests AS r USING(request_id)
JOIN processing_outputs AS o USING(attempt_id)
ORDER BY a.started_at, o.role;
```

Demonstrates a normalized, role-based output schema rather than hardcoding product-specific columns.

## My scientific product

Question and link to the science plan: Comparing vegetation moisture via NDMI across acquisition dates/conditions in my AOI, science_plan.md

Exact commands for acquisition/registration, planning, processing, assessment and report:

```bash
python -m eo_processing search \
  --bbox 20.18 50.03 20.22 50.055 \
  --interval 2025-05-01T00:00:00Z/2025-08-31T23:59:59Z \
  --max-items 20 \
  --out work/personal/search_results.json

python -m eo_processing acquire \
  --config config/personal_acquisition.json \
  --destination work/personal/inputs

python -m eo_processing init --database work/personal/catalogue.sqlite

python -m eo_processing register \
  --database work/personal/catalogue.sqlite \
  --bundle work/personal/inputs

python -m eo_processing plan \
  --config config/personal_batch.json \
  --out work/personal/batch.json

python -m eo_processing run --manifest work/personal/batch.json

python -m eo_processing assess \
  --manifest work/personal/batch.json \
  --minimum-valid-fraction 0.5

python -m eo_processing report \
  --manifest work/personal/batch.json \
  --out work/personal/report
```

Input bundle: manifest path, source item IDs, band list, checksums and where the retained subset files can be accessed:

**Manifest path**: work/personal/inputs/manifest.json
**Source item IDs**: S2C_T34UDA_20250814T095058_L2A, S2A_T34UDA_20250813T094043_L2A
**Band list**: nir, swir16, scl
**Checksums**: 3b3c6eb38b4da1cdec025a3ce02fe8d7b9bb82cac0a4d1de8db3cd8a5ecc2f8c, 5e68ffab18306d8f96fdb019d5b05bb8b21fddf3f83b36cc2e798b5579b192ff, e68b44fd2fc917cdd015c6220c4436dbbcd4a5dac67986aa94dbc3599ad775a6, 9f6fc145810be8370da68204dfee8dd4e0aa48a1e63e0591e4341ee571095dbc, 85a8218ebcf373564c4cd69152ec14757555e23242d93cc03d5d18f9a2fca8f2, e62ef04b36276ed6e750b28c269e852f15b9ef91131eae1bc85ae1073561bdb1
**Retained subset files**: work/personal/inputs

Extension path/version, configuration paths and frozen manifests:
extensions/ndmi_product.py
config/personal_acquisition.json, config/personal_batch.json
work/personal/batch.json

Repeat/reuse evidence and changed-request evidence:
No new processing attempts started for unchanged scientific inputs/parameters/masks/scenes, or matching attempt/request IDs.

Independent check, expected result, measured result and interpretation:

* **Independent check:** Standalone script (`tests/test_personal.py`) loading `extensions/ndmi_product.py` directly and testing hand-calculated NDMI values alongside masked (`valid=False`), zero-difference (`0.0`), and near-zero denominator (`|nir + swir16| <= epsilon`) edge cases.


* **Expected result:** Exact match to hand-computed ratios (`0.20`, `-1/3`, `0.0`, `0.60`), class assignments (`2.0`, `0.0`, `1.0`, `2.0`), `NaN` in all outputs for masked or guarded pixels, and metrics `observed_area_m2 = 1600.0` and `high_moisture_area_m2 = 800.0`.


* **Measured result:** Passed all assertions (`test_personal.py passed`).
* **Interpretation:** Proves the NDMI sign, band ordering (`nir` vs. `swir16`), threshold boundaries, `NaN` propagation on invalid/near-zero-denominator pixels, and area metric math—independently of visual map appearance or `site-packages` path collisions.

Scientific finding, usable coverage and a suspected false detection or limitation:

* **Findings:** Both runs cover `19,897` AOI pixels (`20 m`, `EPSG:32634`, `400 m²/px`) with `0` rejected/out-of-range pixels. `attempt-2e0d8bbc...` (`receipt.json`): `mean_ndmi = 0.12838` (`min -0.45305`, `max 0.48086`), `high_moisture_area_m2 = 2,630,000.0 m²`. `attempt-8f7b3de4...` (`receipt (1).json`): `mean_ndmi = 0.13356` (`min -0.49122`, `max 0.48286`), `high_moisture_area_m2 = 2,783,200.0 m²` (higher mean NDMI and `+153,200 m²` high-moisture area).


* **Usable coverage:** `attempt-2e0d8bbc...` has `19,401` valid pixels (`0.97507` fraction, `7,760,400.0 m²` observed; `496` pixels excluded in SCL `2, 7, 8`). `attempt-8f7b3de4...` has `19,641` valid pixels (`0.98713` fraction, `7,856,400.0 m²` observed; `256` pixels excluded in SCL `2, 7`).


* **Limitations / false detections:** SCL `6` (water: `225` and `310` pixels) is unmasked and can inflate high-moisture area; residual haze/shadow/edge effects near `scl = 7` (`395` / `243` px), `scl = 8` (`84` px), and `scl = 2` (`17` / `13` px) at `20 m` resolution can bias NDMI; observed area is `<100%` of the AOI.

Core verification result:
{
  "version": "1.0.0",
  "identical_to_class_release": true,
  "changed_files": []
}

Assistance used and how I verified it:
AI was used to help create the code for the tasks. It also helped research NDMI.

## Optional debugging clinic

Why the file existed even though the real attempt failed:

My file mode correction, and why it preserves existing bytes:

Verification result, and why the main core still matches the release:

Why the original runner correction needed new manifests while this exercise does not:

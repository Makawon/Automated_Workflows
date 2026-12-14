"""Normalized Difference Moisture Index (NDMI) product extension."""

import numpy as np
from eo_processing.products import ProductResult, normalized_difference

# Authoritative method & equation:
# Normalized Difference Moisture Index (NDMI), introduced by Wilson & Sader (2002)
# for forest/vegetation moisture content from NIR and SWIR1 reflectance:
#   NDMI = (NIR - SWIR16) / (NIR + SWIR16)
# Sentinel-2 MSI mapping uses B08 (role "nir", ~842 nm) and B11 (role "swir16", ~1610 nm).


class NdmiProduct:
    name = "ndmi"
    version = "0.1.0"
    required_bands = ("nir", "swir16")
    output_roles = ("index", "moisture_class")
    primary_role = "index"
    nominal_range = (-1.0, 1.0)
    default_parameters = {
        "epsilon": 1e-6,
        "moderate_moisture_threshold": 0.0,
        "high_moisture_threshold": 0.2,
    }

    def calculate(self, bands, valid, parameters, pixel_area_m2):
        # Do not mutate input arrays or rescale already-calibrated inputs.
        nir = np.asarray(bands["nir"], dtype=np.float64)
        swir16 = np.asarray(bands["swir16"], dtype=np.float64)
        valid_mask = np.asarray(valid, dtype=bool)

        eps = float(parameters.get("epsilon", self.default_parameters["epsilon"]))
        mod_thresh = float(
            parameters.get(
                "moderate_moisture_threshold",
                self.default_parameters["moderate_moisture_threshold"],
            )
        )
        high_thresh = float(
            parameters.get(
                "high_moisture_threshold",
                self.default_parameters["high_moisture_threshold"],
            )
        )

        # Guard against near-zero denominators and non-finite inputs while keeping
        # invalid observations as NaN.
        denom = nir + swir16
        finite_inputs = valid_mask & np.isfinite(nir) & np.isfinite(swir16) & (np.abs(denom) > eps)

        index = np.full(nir.shape, np.nan, dtype=np.float64)
        index[finite_inputs] = normalized_difference(
            nir[finite_inputs],
            swir16[finite_inputs],
            eps,
        )

        # Categorical moisture classes (float array with NaN for unknown pixels;
        # 0.0 is a valid class for low/dry index values, not nodata):
        #   0.0 -> low / dry (ndmi < moderate_moisture_threshold)
        #   1.0 -> moderate (moderate_moisture_threshold <= ndmi < high_moisture_threshold)
        #   2.0 -> high (ndmi >= high_moisture_threshold)
        moisture_class = np.full(nir.shape, np.nan, dtype=np.float64)
        moisture_class[finite_inputs] = 0.0
        moisture_class[finite_inputs & (index >= mod_thresh)] = 1.0
        moisture_class[finite_inputs & (index >= high_thresh)] = 2.0

        usable_mask = finite_inputs & np.isfinite(index)
        high_moisture_mask = usable_mask & (index >= high_thresh)

        pixel_area = float(pixel_area_m2)
        observed_area_m2 = float(np.count_nonzero(usable_mask)) * pixel_area
        high_moisture_area_m2 = float(np.count_nonzero(high_moisture_mask)) * pixel_area
        mean_ndmi = float(np.mean(index[usable_mask])) if np.any(usable_mask) else None

        metrics = {
            "observed_area_m2": observed_area_m2 if observed_area_m2 > 0.0 else 0.0,
            "high_moisture_area_m2": high_moisture_area_m2 if high_moisture_area_m2 > 0.0 else 0.0,
            "mean_ndmi": mean_ndmi,
        }

        return ProductResult(
            {
                "index": index,
                "moisture_class": moisture_class,
            },
            metrics,
        )


PRODUCT = NdmiProduct()
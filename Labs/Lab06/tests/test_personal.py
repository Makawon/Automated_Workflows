"""Standalone verification tests for the NDMI scientific product extension."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import numpy as np


def _load_ndmi_product():
    module_path = Path(__file__).resolve().parents[1] / "extensions" / "ndmi_product.py"
    spec = spec_from_file_location("ndmi_product", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module spec from {module_path}")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PRODUCT


PRODUCT = _load_ndmi_product()


def test_ndmi_hand_calculated_and_edge_cases():
    nir = np.array(
        [
            [0.36, 0.15, 0.10],
            [0.20, 0.0000002, 0.40],
        ],
        dtype=np.float64,
    )
    swir16 = np.array(
        [
            [0.24, 0.30, 0.25],
            [0.20, -0.0000002, 0.10],
        ],
        dtype=np.float64,
    )

    # Mask out pixel (0, 2) to verify invalid observations stay NaN in all outputs.
    valid = np.array(
        [
            [True, True, False],
            [True, True, True],
        ],
        dtype=bool,
    )

    params = {
        "epsilon": 1e-6,
        "moderate_moisture_threshold": 0.0,
        "high_moisture_threshold": 0.2,
    }
    pixel_area_m2 = 400.0

    result = PRODUCT.calculate(
        {"nir": nir, "swir16": swir16},
        valid,
        params,
        pixel_area_m2=pixel_area_m2,
    )

    index = result.layers["index"]
    moisture_class = result.layers["moisture_class"]

    assert index.shape == nir.shape
    assert moisture_class.shape == nir.shape

    # (0, 0): (0.36 - 0.24) / (0.36 + 0.24) = 0.12 / 0.60 = 0.20 -> class 2.0
    assert np.isclose(index[0, 0], 0.20, atol=1e-12)
    assert moisture_class[0, 0] == 2.0

    # (0, 1): (0.15 - 0.30) / (0.15 + 0.30) = -0.15 / 0.45 = -1/3 -> class 0.0 (< 0.0)
    assert np.isclose(index[0, 1], -0.15 / 0.45, atol=1e-12)
    assert moisture_class[0, 1] == 0.0

    # (0, 2): valid=False -> must remain NaN in both index and moisture_class
    assert np.isnan(index[0, 2])
    assert np.isnan(moisture_class[0, 2])

    # (1, 0): (0.20 - 0.20) / (0.20 + 0.20) = 0.0 -> class 1.0 (>= 0.0, < 0.2)
    assert np.isclose(index[1, 0], 0.0, atol=1e-12)
    assert moisture_class[1, 0] == 1.0

    # (1, 1): |nir + swir16| == 0.0 <= epsilon -> guarded as NaN in both outputs
    assert np.isnan(index[1, 1])
    assert np.isnan(moisture_class[1, 1])

    # (1, 2): (0.40 - 0.10) / (0.40 + 0.10) = 0.30 / 0.50 = 0.60 -> class 2.0 (>= 0.2)
    assert np.isclose(index[1, 2], 0.60, atol=1e-12)
    assert moisture_class[1, 2] == 2.0

    # 4 valid, finite pixels: (0,0), (0,1), (1,0), (1,2) -> 4 * 400.0 = 1600.0 m^2
    # 2 high-moisture pixels (>= 0.2): (0,0) and (1,2) -> 2 * 400.0 = 800.0 m^2
    assert result.metrics["observed_area_m2"] == 1600.0
    assert result.metrics["high_moisture_area_m2"] == 800.0
    expected_mean = (0.20 + (-1.0 / 3.0) + 0.0 + 0.60) / 4.0
    assert np.isclose(result.metrics["mean_ndmi"], expected_mean, atol=1e-12)


if __name__ == "__main__":
    test_ndmi_hand_calculated_and_edge_cases()
    print("test_personal.py passed")
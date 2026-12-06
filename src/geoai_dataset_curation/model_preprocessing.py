"Shared image preprocessing for training and inference"
import numpy as np

BAND_ORDER = ("B2", "B3", "B4", "B8")
REFLECTANCE_SCALE = 10000.0

def preprocess_image(image: np.ndarray) -> np.ndarray:
    "Return four-band float32 inputs without clipping"
    if image.ndim != 3 or image.shape[0] != len(BAND_ORDER):
        raise ValueError(f"Expected {len(BAND_ORDER)} bands in CHW order.")
    if (
        not np.issubdtype(image.dtype, np.number)
        or not np.isfinite(image).all()
    ):
        raise ValueError("Image values must be finite and numeric")

    return image.astype(np.float32) / REFLECTANCE_SCALE
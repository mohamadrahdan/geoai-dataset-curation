"Validate and load versioned model artifacts for inference"
import hashlib
import json
from pathlib import Path
from typing import Any
import torch
from geoai_dataset_curation.baseline_model import SmallUNet


def load_model_artifact(
    model_root: Path,
) -> tuple[SmallUNet, dict[str, Any], str]:

    metadata_path = model_root / "model.json"
    weights_path = model_root / "model.pt"

    # 1. Read metadata
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    # 2. Verify artifact integrity
    weights_hash = hashlib.sha256(
        weights_path.read_bytes()
    ).hexdigest()

    if metadata.get("weights_sha256") != weights_hash:
        raise ValueError("Model weights checksum mismatch.")

    # 3. Validate architecture
    if metadata.get("architecture") != "small_unet_v1":
        raise ValueError("Unsupported model architecture.")

    if (
        metadata.get("in_channels") != 4
        or metadata.get("out_channels") != 1
    ):
        raise ValueError("Unsupported channel configuration.")

    # 4. Initialize model from metadata
    model = SmallUNet(
        in_channels=metadata["in_channels"],
        base_channels=metadata["base_channels"],
        activation=metadata["activation"],
    )

    # 5. Load trained weights
    state_dict = torch.load(
        weights_path,
        map_location="cpu",
        weights_only=True,
    )

    model.load_state_dict(state_dict)
    model.eval()

    return model, metadata, weights_hash
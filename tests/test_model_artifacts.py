"Independent tests for versioned model artifact loading"
import hashlib
import json
from pathlib import Path
import pytest
import torch
from geoai_dataset_curation.baseline_model import SmallUNet
from geoai_dataset_curation.model_artifacts import load_model_artifact


@pytest.fixture
def model_artifact(tmp_path: Path):
    # Create an isolated model directory
    model_root = tmp_path / "model"
    model_root.mkdir()
    # Initialize a synthetic reference model
    reference_model = SmallUNet(
        in_channels=4,
        base_channels=8,
        activation="leaky_relu",
    )
    reference_model.eval()
    # Save model weights
    weights_path = model_root / "model.pt"
    torch.save(reference_model.state_dict(), weights_path)
    # Calculate the expected checksum
    weights_hash = hashlib.sha256(
        weights_path.read_bytes()
    ).hexdigest()
    # Create model metadata
    metadata = {
        "model_version": "test_model_v1.0.0",
        "architecture": "small_unet_v1",
        "activation": "leaky_relu",
        "base_channels": 8,
        "in_channels": 4,
        "out_channels": 1,
        "weights_sha256": weights_hash,
    }

    (model_root / "model.json").write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )

    return model_root, reference_model, metadata


def test_load_valid_model_artifact(model_artifact):
    # Arrange
    model_root, _, expected_metadata = model_artifact
    # Act
    model, metadata, weights_hash = load_model_artifact(model_root)
    # Assert
    assert isinstance(model, SmallUNet)
    assert not model.training
    assert metadata == expected_metadata
    assert weights_hash == expected_metadata["weights_sha256"]


def test_model_artifact_inference_parity(model_artifact):
    # Arrange
    model_root, reference_model, _ = model_artifact
    loaded_model, _, _ = load_model_artifact(model_root)
    image = torch.ones((1, 4, 32, 32))
    # Act
    with torch.inference_mode():
        expected = reference_model(image)
        actual = loaded_model(image)
    # Assert
    assert actual.shape == (1, 1, 32, 32)
    assert torch.isfinite(actual).all().item()
    torch.testing.assert_close(
        actual,
        expected,
        rtol=1e-5,
        atol=1e-8,
    )


def test_modified_weights_are_rejected(model_artifact):
    # Arrange
    model_root, _, _ = model_artifact
    with (model_root / "model.pt").open("ab") as stream:
        stream.write(b"modified")
    # Act & Assert
    with pytest.raises(ValueError, match="checksum"):
        load_model_artifact(model_root)


@pytest.mark.parametrize(
    "field, invalid_value, expected_error",
    [
        (
            "architecture",
            "unsupported_model",
            "Unsupported model architecture",
        ),
        (
            "in_channels",
            3,
            "Unsupported channel configuration",
        ),
        (
            "out_channels",
            2,
            "Unsupported channel configuration",
        ),
    ],
)
def test_invalid_metadata_is_rejected(
    model_artifact,
    field,
    invalid_value,
    expected_error,
):
    # Arrange
    model_root, _, metadata = model_artifact
    metadata[field] = invalid_value
    (model_root / "model.json").write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )
    # Act & Assert
    with pytest.raises(ValueError, match=expected_error):
        load_model_artifact(model_root)


def test_missing_weights_are_rejected(model_artifact):
    # Arrange
    model_root, _, _ = model_artifact
    (model_root / "model.pt").unlink()
    # Act & Assert
    with pytest.raises(FileNotFoundError):
        load_model_artifact(model_root)
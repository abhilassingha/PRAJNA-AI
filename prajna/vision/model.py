"""TorchXRayVision release v1, grayscale DenseNet-121. No runtime downloads."""

import hashlib
from pathlib import Path

from prajna.local_models import exclusive, lock
from prajna.validation import Invalid

NAME = "TorchXRayVision densenet121-res224-all"
VERSION = "v1"
URL = (
    "https://github.com/mlmed/torchxrayvision/releases/download/v1/"
    "nih-pc-chex-mimic_ch-google-openi-kaggle-densenet121-d121-tw-lr001-rot45-tr15-sc15-seed0-best.pt"
)
SOURCE_SHA256 = "56524913dd16a906422e8d8b66a7a5c46be1d82eb7ac012d8103776f1aa68899"
SHA256 = "90a0bd9b716c24f9c458433d8367cd3af852a9012433ed03be4bbd85d5729952"
WEIGHTS = Path(__file__).resolve().parents[2] / ".data/models/xrv-all-v1.safetensors"
LABELS = (
    "Atelectasis",
    "Consolidation",
    "Infiltration",
    "Pneumothorax",
    "Edema",
    "Emphysema",
    "Fibrosis",
    "Effusion",
    "Pneumonia",
    "Pleural thickening",
    "Cardiomegaly",
    "Nodule",
    "Mass",
    "Hernia",
    "Lung lesion",
    "Fracture",
    "Lung opacity",
    "Enlarged cardiomediastinum",
)


def metadata():
    return {
        "name": NAME,
        "release": VERSION,
        "sha256": SHA256,
        "sourceSha256": SOURCE_SHA256,
        "device": "CPU",
        "scores": "Independent uncalibrated sigmoid outputs. Research only. No diagnostic thresholds.",
    }


def network(state):
    import torch
    from torchvision.models import densenet121

    net = densenet121(weights=None, num_classes=len(LABELS))
    net.features.conv0 = torch.nn.Conv2d(1, 64, 7, stride=2, padding=3, bias=False)
    net.load_state_dict(state, strict=True)
    return net.requires_grad_(False).eval()


@exclusive
def _load():
    try:
        with WEIGHTS.open("rb") as f:
            raw = f.read(28282896 + 1)
    except OSError:
        raise Invalid(
            "Chest weights missing. Run python -m prajna.vision.install before offline use."
        ) from None
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise Invalid("Chest model checksum failed. Reinstall the verified weights.")
    import torch
    from safetensors.torch import load

    torch.set_num_threads(min(torch.get_num_threads(), 4))
    return network(load(raw))


def infer(pixels):
    """Return raw sigmoid outputs and signed class activation maps, never diagnoses."""
    import torch

    with lock, torch.inference_mode():
        net = _load()
        image = torch.from_numpy(pixels).float()[None, None, :, :] / 255 * 2048 - 1024
        features = net.features(image).relu()[0]
        logits = net.classifier(features.mean((1, 2)))
        # For a linear head after global average pooling, the spatial mean of
        # each class map plus the classifier bias equals that class's logit.
        maps = torch.einsum("kc,chw->khw", net.classifier.weight, features)
        if not torch.isfinite(maps).all() or not torch.isfinite(logits).all():
            raise Invalid("Non-finite output. No analysis is available.")
        return dict(
            zip(LABELS, logits.sigmoid().tolist(), strict=True)
        ), maps.numpy().copy()

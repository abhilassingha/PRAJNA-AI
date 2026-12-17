"""One-time, explicit installation. Never called by the Streamlit runtime."""

import argparse
import collections
import hashlib
import io
import pickle
import types
import urllib.request
import warnings
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import model


def convert(raw):
    # This legacy PyTorch asset contains module objects. Accept exactly the
    # pinned release bytes, map only the known globals, and discard the modules.
    if hashlib.sha256(raw).hexdigest() != model.SOURCE_SHA256:
        raise ValueError("Unexpected checkpoint SHA-256. Nothing installed.")
    import torch
    from safetensors.torch import save
    from torch import nn

    allowed = {
        (a.__module__, a.__name__): a
        for a in (
            nn.Linear,
            nn.BatchNorm2d,
            nn.Conv2d,
            nn.MaxPool2d,
            nn.ReLU,
            nn.AvgPool2d,
            nn.Sequential,
            collections.OrderedDict,
            torch._utils._rebuild_parameter,
            torch._utils._rebuild_tensor_v2,
        )
    }
    for name in ("DenseNet", "_DenseBlock", "_DenseLayer", "_Transition"):
        allowed["torchxrayvision.models", name] = nn.Sequential

    class Restricted(pickle.Unpickler):
        def find_class(self, module, name):
            return allowed[module, name]

    def load(f, **kw):
        return Restricted(f, **kw).load()

    reader = types.SimpleNamespace(
        __name__="pinned_xrv", Unpickler=Restricted, load=load
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", torch.serialization.SourceChangeWarning)
        state = torch.load(
            io.BytesIO(raw),
            map_location="cpu",
            weights_only=False,
            pickle_module=reader,
        ).state_dict()
    model.network(state)
    data = save(state)
    if hashlib.sha256(data).hexdigest() != model.SHA256:
        raise ValueError(
            "Converted model checksum mismatch. Check the pinned dependencies."
        )
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--checkpoint", type=Path, help="Use an already downloaded official v1 .pt file"
    )
    args = parser.parse_args()
    with (
        args.checkpoint.open("rb")
        if args.checkpoint
        else urllib.request.urlopen(model.URL, timeout=90)
    ) as f:
        data = convert(f.read(28382008 + 1))
    path = model.WEIGHTS
    path.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    Path(f.name).replace(path)
    print(f"Installed {model.NAME} {model.VERSION} at {path}  SHA-256 {model.SHA256}")


if __name__ == "__main__":
    main()

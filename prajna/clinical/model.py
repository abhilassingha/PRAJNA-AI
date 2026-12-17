"""One local CPU encoder shared across Streamlit sessions. No Hub fallback."""

import hashlib
import os
import threading
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, distribution

from prajna.validation import Invalid

MODEL = "all-MiniLM-L6-v2"
WEIGHT_SHA256 = "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"
INDEX_VERSION = MODEL + ":" + WEIGHT_SHA256[:12] + ":1"
DIM = 384
_lock = threading.RLock()


def model_path():
    try:
        return distribution("gt-all-minilm-l6-v2").locate_file(
            "gt_all_minilm_l6_v2/model"
        )
    except PackageNotFoundError:
        return None


def installed():
    folder = model_path()
    return bool(
        folder
        and all(
            (folder / f).is_file()
            for f in (
                "model.safetensors",
                "tokenizer.json",
                "modules.json",
                "config.json",
                "1_Pooling/config.json",
            )
        )
    )


@lru_cache(maxsize=1)
def _load():
    if not installed():
        raise Invalid(
            "Install the bundled MiniLM package before indexing or searching."
        )
    folder = model_path()
    with (folder / "model.safetensors").open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != WEIGHT_SHA256:
            raise Invalid(
                "The MiniLM weight checksum failed. Reinstall the pinned model package."
            )
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(min(4, torch.get_num_threads()))
    return SentenceTransformer(
        str(folder),
        local_files_only=True,
        device="cpu",
        trust_remote_code=False,
        model_kwargs={"use_safetensors": True},
    )


def encode(texts):
    with _lock:
        return (
            _load()
            .encode(
                texts,
                normalize_embeddings=True,
                convert_to_numpy=True,
                batch_size=16,
                show_progress_bar=False,
            )
            .astype("<f4")
        )


def offsets(text):
    with _lock:
        return _load().tokenizer(
            text, add_special_tokens=False, return_offsets_mapping=True, verbose=False
        )["offset_mapping"]

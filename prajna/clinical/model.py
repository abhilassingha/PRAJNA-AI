"""One local CPU encoder shared across Streamlit sessions. No Hub fallback."""

import base64
import hashlib
import os
from importlib.metadata import PackageNotFoundError, distribution

from prajna.local_models import exclusive
from prajna.local_models import lock as _lock
from prajna.validation import Invalid

MODEL = "all-MiniLM-L6-v2"
WEIGHT_SHA256 = "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"
INDEX_VERSION = MODEL + ":" + WEIGHT_SHA256[:12] + ":1"
DIM = 384


def model_path():
    try:
        return distribution("gt-all-minilm-l6-v2").locate_file(
            "gt_all_minilm_l6_v2/model"
        )
    except PackageNotFoundError:
        return None


# The pinned wheel supplies all files used for tokenisation and inference.
CONFIG_FILES = (
    "modules.json",
    "config.json",
    "config_sentence_transformers.json",
    "sentence_bert_config.json",
    "1_Pooling/config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "vocab.txt",
)


def installed():
    folder = model_path()
    return bool(
        folder
        and all((folder / f).is_file() for f in ("model.safetensors", *CONFIG_FILES))
    )


def _verify_files(folder):
    with (folder / "model.safetensors").open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != WEIGHT_SHA256:
            raise Invalid(
                "The MiniLM weight checksum failed. Reinstall the pinned model package."
            )
    # Catch damaged tokenizer and module definitions before loading them.
    records = {str(f): f.hash for f in distribution("gt-all-minilm-l6-v2").files or ()}
    for name in CONFIG_FILES:
        expected = records.get("gt_all_minilm_l6_v2/model/" + name)
        with (folder / name).open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").digest()
        checksum = base64.urlsafe_b64encode(digest).decode().rstrip("=")
        if not expected or expected.mode != "sha256" or checksum != expected.value:
            raise Invalid(
                "MiniLM configuration checksum failed. Reinstall the pinned model package."
            )


@exclusive
def _load():
    if not installed():
        raise Invalid(
            "Install the bundled MiniLM package before indexing or searching."
        )
    folder = model_path()
    try:
        _verify_files(folder)
    except (OSError, PackageNotFoundError):
        raise Invalid(
            "MiniLM files are unreadable. Reinstall the pinned model package."
        ) from None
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

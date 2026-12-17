"""Seeded holdouts and serialisable preprocessing, fitted on training indices only."""

from collections import Counter, defaultdict
from heapq import heappop, heappush
from random import Random
from statistics import fmean, median, pstdev

from .profile import MAX_CELLS, numeric, require, size


def partition(data, settings):
    target = settings["target"]
    y = data[target]
    group = settings["group"]
    method = settings["split"]
    seed, pct = settings["seed"], settings["percent"]
    require(
        type(seed) is int and 0 <= seed < 2**32 and type(pct) is int and 1 <= pct <= 99,
        "Use a 32-bit unsigned seed and a whole test percentage from 1 to 99.",
    )
    require(None not in y, "Resolve missing targets before splitting.")
    require(len(set(y)) >= 2, "Choose a nonconstant target.")
    require(
        method in ("Random", "Stratified", "Group")
        and bool(group) == (method == "Group"),
        "Use a group split when a subject field is selected.",
    )
    rng = Random(seed)
    n = len(y)
    count = max(1, min(n - 1, round(n * pct / 100)))
    if method == "Random":
        test = rng.sample(range(n), count)
    else:
        blocks = defaultdict(list)
        for i, value in enumerate(data[group] if group else y):
            require(value is not None, "Subject values cannot be missing.")
            blocks[value].append(i)
        parts = list(blocks.values())
        rng.shuffle(parts)
        if method == "Group":
            require(len(parts) >= 2, "At least two distinct groups are required.")
            test = []
            for block in parts[:-1]:
                if test and abs(len(test) + len(block) - count) >= abs(
                    len(test) - count
                ):
                    break
                test.extend(block)
        else:
            require(
                len(parts) <= min(count, n - count) and all(len(p) > 1 for p in parts),
                "Insufficient class observations or partition size for stratification.",
            )
            # Integer quotas with at least one member of every class on both sides.
            quotas = [max(1, min(len(p) - 1, len(p) * count // n)) for p in parts]
            diff = count - sum(quotas)
            # Adjust largest remainders without repeated full sorts on skewed cohorts.
            direction = 1 if diff > 0 else -1
            queue = []

            def offer(i):
                if 0 < quotas[i] + direction < len(parts[i]):
                    error = direction * (quotas[i] * n - len(parts[i]) * count)
                    heappush(queue, (error, i))

            for i in range(len(parts)):
                offer(i)
            for _ in range(abs(diff)):
                _, i = heappop(queue)
                quotas[i] += direction
                offer(i)
            test = []
            for block, k in zip(parts, quotas):
                test.extend(rng.sample(block, k))
    chosen = set(test)
    return [i for i in range(n) if i not in chosen], sorted(chosen)


def fit(data, train, settings):
    models = []
    width = 0
    for name in settings["numeric"] + settings["categorical"]:
        observed = [data[name][i] for i in train if data[name][i] is not None]
        require(
            observed,
            "A feature is entirely missing in training. Deselect it or change the split.",
        )
        if name in settings["numeric"]:
            nums = list(map(numeric, observed))
            fill = (median if settings["impute"] == "Median" else fmean)(nums)
            fitted = nums + [fill] * (len(train) - len(nums))
            center, scale = (
                (fmean(fitted), pstdev(fitted) or 1) if settings["scale"] else (0, 1)
            )
            models.append(
                {
                    "source": name,
                    "fill": fill,
                    "center": center,
                    "scale": scale,
                    "outputs": [name],
                }
            )
            width += 1
        else:
            counts = Counter(map(str, observed))
            levels = sorted(counts)
            require(
                len(levels) <= 64 and all(len(v) <= 160 for v in levels),
                "Training categories exceed 64 levels or 160 characters. Group values explicitly.",
            )
            fill = max(levels, key=counts.get)
            outputs = [f"{name}__{i + 1}" for i in range(len(levels))]
            width += len(levels)
            models.append(
                {"source": name, "fill": fill, "levels": levels, "outputs": outputs}
            )
        require(
            width < 256 and (width + 1) * size(data) <= MAX_CELLS,
            "Reduce features or levels to stay within the table limits.",
        )
    names = [settings["target"]] + [n for m in models for n in m["outputs"]]
    require(
        len({n.casefold() for n in names}) == len(names),
        "Encoding would overwrite a column. Rename the source field.",
    )
    return models


def transform(data, indices, models):
    """Reuse a fitted configuration. Unseen categories produce an all-zero block."""
    out = {}
    unknown = {}
    for m in models:
        k = m["source"]
        require(k in data, "A fitted feature is missing.")
        vals = [m["fill"] if data[k][i] is None else data[k][i] for i in indices]
        if "levels" in m:
            levels = set(m["levels"])
            vals = list(map(str, vals))
            unknown[k] = sum(v not in levels for v in vals)
            for level, name in zip(m["levels"], m["outputs"], strict=True):
                out[name] = [int(v == level) for v in vals]
        else:
            out[k] = [numeric((numeric(v) - m["center"]) / m["scale"]) for v in vals]
    return out, unknown


def prepare(data, settings, blocked=(), lineage=None):
    require(
        isinstance(settings, dict)
        and set(settings)
        == {
            "target",
            "group",
            "seed",
            "percent",
            "split",
            "numeric",
            "categorical",
            "scale",
            "impute",
        }
    )
    target, group = settings["target"], settings["group"]
    require(
        isinstance(target, str) and target in data and target not in blocked,
        "Select a non-identifier target explicitly.",
    )
    require(
        isinstance(group, str) and (not group or group in data and group != target),
        "Select a separate subject field.",
    )
    require(
        type(settings["scale"]) is bool and settings["impute"] in ("Median", "Mean")
    )
    for kind in ("numeric", "categorical"):
        require(
            isinstance(settings[kind], list)
            and all(isinstance(n, str) and n in data for n in settings[kind])
        )
    features = settings["numeric"] + settings["categorical"]
    require(
        features and len(features) == len(set(features)),
        "Select at least one feature and assign each feature once.",
    )
    lineage = lineage or {n: {n} for n in data}
    restricted = lineage[target] | (lineage[group] if group else set())
    for k in features:
        require(
            k not in blocked
            and not lineage[k] & restricted
            and data[k] != data[target]
            and (not group or data[k] != data[group]),
            "Exclude identifiers, targets, group fields, copies and their derivatives from features.",
        )
    train, test = partition(data, settings)
    models = fit(data, train, settings)
    partitions = {}
    for part, idx in [("train", train), ("test", test)]:
        out, unknown = transform(data, idx, models)
        out[target] = [data[target][i] for i in idx]
        partitions[part] = out

    def signatures(table):
        return set(zip(*(v for n, v in table.items() if n != target)))

    overlaps = len(signatures(partitions["train"]) & signatures(partitions["test"]))
    shared = [
        n
        for n in blocked
        if {data[n][i] for i in train} & {data[n][i] for i in test} - {None}
    ]
    summary = {
        "train": len(train),
        "test": len(test),
        "overlap": overlaps,
        "sharedIdentifiers": sorted(shared),
        "unseen": unknown,
        "width": len(partitions["train"]),
        "trainingClasses": len(set(partitions["train"][target])),
        "testClasses": len(set(partitions["test"][target])),
    }
    return (
        partitions,
        {
            "settings": settings,
            "models": models,
            "unknownCategory": "All zeros",
            "categoricalFill": "Training mode, lexical tie break",
        },
        summary,
    )

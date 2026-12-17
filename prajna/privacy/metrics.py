"""Equivalence-class metrics on released quasi-identifiers, with explicit null handling."""

from collections import Counter, defaultdict

from .profile import summary


def classes(rows, indices):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[i] for i in indices)].append(row)
    return groups


def distance(counts, total, reference, reference_total):
    """Categorical TV. Count overlap with a common denominator before dividing."""
    if total == 0 or reference_total == 0:
        return None
    denominator = total * reference_total
    overlap = sum(
        min(count * reference_total, reference[value] * total)
        for value, count in counts.items()
    )
    return (denominator - overlap) / denominator


def assess(rows, quasi, sensitive, target, source_indices=None):
    if not rows or not quasi:
        return None
    groups = classes(rows, quasi)
    sizes = list(map(len, groups.values()))
    small = [size for size in sizes if size < target]
    below_rows = []
    if small:
        indices = range(len(rows)) if source_indices is None else source_indices
        for index, row in zip(indices, rows, strict=True):
            size = len(groups[tuple(row[i] for i in quasi)])
            if size < target:
                below_rows.append([index + 1, size])
    metrics = []
    for index, name, categorical in sensitive:
        population = Counter(row[index] for row in rows)
        diversity = []
        distances = []
        for group in groups.values():
            counts = Counter(row[index] for row in group)
            diversity.append(len(counts) - (None in counts))
            if categorical:
                distances.append(distance(counts, len(group), population, len(rows)))
        metrics.append(
            {
                "name": name,
                "l": min(diversity),
                "t": max(distances)
                if distances and population[None] < len(rows)
                else None,
            }
        )
    return {
        "minimum": min(sizes),
        "groups": len(groups),
        "small": len(small),
        "below": sum(small),
        "belowRows": below_rows,
        "coverage": (len(rows) - sum(small)) / len(rows),
        "histogram": sorted(Counter(sizes).items()),
        "attributes": metrics,
    }


def utility(source, released, kept, retained, changes, columns):
    comparisons = []
    for j, i in enumerate(kept):
        old = [r[i] for r in source.rows]
        new = [r[j] for r in released.rows]
        a = {
            k: v
            for k, v in columns[i].items()
            if k in ("type", "mean", "sd", "distinct", "missing")
        }
        b = summary(new, categorical=a["type"] == "Categorical")
        shift = None
        if new and not (a["type"] == b["type"] == "Numeric"):
            shift = distance(Counter(new), len(new), Counter(old), len(old))
        comparisons.append(
            {"name": source.names[i], "before": a, "after": b, "shift": shift}
        )
    n = len(source.rows)
    original_cells = n * len(source.names)
    return {
        "retention": len(retained) / n,
        "suppression": 1 - len(retained) / n,
        "columns": len(kept) / len(source.names),
        "loss": 1 - (len(retained) * len(kept) - changes) / original_cells,
        "beforeMissing": sum(row.count(None) for row in source.rows) / original_cells,
        "afterMissing": sum(row[: len(kept)].count(None) for row in released.rows)
        / (len(retained) * len(kept))
        if retained
        else None,
        "fields": comparisons,
    }

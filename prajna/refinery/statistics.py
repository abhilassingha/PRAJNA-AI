"""Descriptive checks only. No clinical cutoffs or automatic exclusion."""

import re
from collections import Counter
from statistics import fmean, median, pstdev

import numpy as np

from .profile import numeric, quartiles, require, size


def outliers(values, method, threshold):
    threshold = numeric(threshold)
    require(0 < threshold <= 100, "Choose a positive threshold up to 100.")
    observed = [(i, numeric(v)) for i, v in enumerate(values) if v is not None]
    nums = [v for _, v in observed]
    require(len(nums) >= 2, "Outlier checks need two or more observed numbers.")
    center = median(nums)
    if method == "IQR":
        lo, hi = quartiles(nums)
        spread = hi - lo
    elif method == "Z-score":
        lo = hi = fmean(nums)
        spread = pstdev(nums)
    else:
        require(method == "Modified Z")
        lo = hi = center
        spread = median(abs(v - center) for v in nums) / 0.67448975
    require(
        spread > 0 or method == "IQR",
        "Zero dispersion makes this score undefined. Review the distribution or try IQR.",
    )
    low, high = lo - threshold * spread, hi + threshold * spread
    flagged = [i for i, v in observed if v < low or v > high]
    # Explicit bins avoid a zero-width floating point interval for large constants.
    if min(nums) == max(nums):
        bins, edges = np.array([len(nums)]), np.array([nums[0], nums[0]])
    else:
        edges = np.linspace(min(nums), max(nums), 13)
        bins, _ = np.histogram(nums, bins=edges)
    return {
        "low": low,
        "high": high,
        "count": len(flagged),
        "bins": bins.tolist(),
        "edges": edges.tolist(),
        "examples": [[i + 1, values[i]] for i in flagged[:20]],
    }, set(flagged)


def correlations(data, profile, target):
    names = [
        c["name"] for c in profile["columns"] if c["distribution"] and c["unique"] > 1
    ]
    if target in names:
        names.remove(target)
        names.insert(0, target)
    # Bound pairwise complete-case analysis on wide imports.
    limit = min(48, int((20_000_000 / size(data)) ** 0.5))
    arrays = {n: np.array(data[n], dtype=float) for n in names[:limit]}
    high = []
    for i, a in enumerate(arrays):
        for b in names[i + 1 : limit]:
            x, y = arrays[a], arrays[b]
            mask = np.isfinite(x) & np.isfinite(y)
            if mask.sum() < 3:
                continue
            left, right = x[mask], y[mask]
            scale1, scale2 = np.max(np.abs(left)), np.max(np.abs(right))
            if not scale1 or not scale2:
                continue
            left, right = left / scale1, right / scale2
            left -= left.mean()
            right -= right.mean()
            den = np.sqrt(np.sum(left**2) * np.sum(right**2))
            if den:
                r = float(np.sum(left * right) / den)
                if abs(r) >= 0.9:
                    high.append([a, b, round(r, 5), int(mask.sum())])
    return high, len(names) > limit


def readiness(data, profile, target="", group="", lineage=None):
    require(
        isinstance(target, str)
        and isinstance(group, str)
        and (not target or target in data)
        and (not group or group in data and group != target),
        "Choose distinct target and subject fields.",
    )
    lineage = lineage or {n: {n} for n in data}
    warnings = []
    if size(data) < 30:
        warnings.append("Small sample size (under 30 rows).")
    if profile["duplicates"]:
        warnings.append("Duplicate observations may cross partitions.")
    if profile["missing"]:
        warnings.append("Missing cells require review.")
    high, truncated = correlations(data, profile, target)
    if high:
        warnings.append(
            "Strong pairwise correlations. Review redundancy and possible leakage."
        )
    if truncated:
        warnings.append(
            "Correlation scan capped on this wide table. Target checked first when numeric."
        )
    suspects = []
    repeats = {}
    cardinal = []
    for col in profile["columns"]:
        n = col["name"]
        if col["role"] == "Direct" or n == group:
            count = size(data) - col["missing"] - col["unique"]
            if count:
                repeats[n] = count
        if "High cardinality" in col["flags"]:
            cardinal.append(n)
        if n != target and (
            re.search(
                r"outcome|target|death|discharge|post.?|label|follow.?up|mortality|result",
                n,
                re.IGNORECASE,
            )
            or target
            and (lineage[n] & lineage[target] or data[n] == data[target])
        ):
            suspects.append(n)
    if repeats:
        warnings.append(
            "Repeated identifiers may contaminate a random split. Review subject grouping."
        )
    if cardinal:
        warnings.append(
            "Review high cardinality fields for identifiers or sparse levels."
        )
    if suspects:
        warnings.append(
            "Possible target leakage or post-outcome information. Check timing and lineage."
        )
    if group and None in data[group]:
        warnings.append("Missing subject identifiers.")
    distribution = None
    if target:
        require(
            next(c["role"] for c in profile["columns"] if c["name"] == target)
            != "Direct",
            "A suspected identifier cannot serve as a target.",
        )
        counts = Counter(data[target])
        missing = counts.pop(None, 0)
        distribution = {
            "missing": missing,
            "classes": len(counts),
            "counts": [[str(k)[:100], v] for k, v in counts.most_common(50)],
        }
        if missing:
            warnings.append("Missing target values.")
        if len(counts) < 2:
            warnings.append("Constant or empty target.")
        elif min(counts.values()) < 2:
            warnings.append("Insufficient observations for stratification.")
        if counts and max(counts.values()) >= 4 * min(counts.values()):
            warnings.append("Class imbalance of at least 4 to 1.")
    else:
        warnings.append("No target selected. Target checks pending.")
    return {
        "target": target,
        "group": group,
        "distribution": distribution,
        "warnings": warnings,
        "suspects": suspects,
        "repeated": repeats,
        "highCardinality": cardinal,
        "correlations": high,
        "heuristic": "Heuristic checks cannot rule out leakage or establish clinical validity.",
    }

"""Exact, reviewer-supplied terminology. No default clinical equivalences."""

from collections import Counter, defaultdict

from .profile import numeric, require

# source to destination, multiplier then offset
UNITS = {
    "kg → g": (1000, 0),
    "g → kg": (0.001, 0),
    "mg → g": (0.001, 0),
    "g → mg": (1000, 0),
    "cm → m": (0.01, 0),
    "m → cm": (100, 0),
    "L → mL": (1000, 0),
    "mL → L": (0.001, 0),
    "°C → °F": (1.8, 32),
    "°F → °C": (5 / 9, -32 * 5 / 9),
}


def convert(v, rule):
    require(rule in UNITS, "Choose an available conversion between compatible units.")
    scale, offset = UNITS[rule]
    return numeric(numeric(v) * scale + offset)


def mapping(values, spec):
    require(
        spec["authority"].strip() and spec["version"].strip(),
        "Supply mapping provenance and version.",
    )
    choices = defaultdict(set)
    for line in spec["pairs"].splitlines():
        pair = line.split("=>")
        require(
            len(pair) == 2 and all(0 < len(p.strip()) <= 160 for p in pair),
            "Enter one source => destination pair per line.",
        )
        choices[pair[0].strip()].add(pair[1].strip())
    require(0 < len(choices) <= 200, "Supply up to 200 terms.")
    issues = Counter()
    out = []
    for v in values:
        if v is None:
            out.append(None)
            continue
        options = choices.get(str(v), set())
        if len(options) == 1:
            out.append(next(iter(options)))
        else:
            issues[("Ambiguous" if options else "Unmapped", str(v))] += 1
            out.append(v)
    return out, {
        "reviewRows": sum(issues.values()),
        "review": [[status, v[:100], n] for (status, v), n in issues.most_common(30)],
    }

"""Synthetic, explicitly paired examples for offline workflow rehearsal."""

import io
import json
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

from .corpus import build

EXAMPLES = [
    (
        "airway",
        "A 35-year-old female presented with wheezing and shortness of breath. No fever. Diagnosis: asthma. She was treated with salbutamol. She improved. If cough develops, reassess. Figure 1 shows the example marker.",
    ),
    (
        "abdomen",
        "A 42-year-old male reported abdominal pain and vomiting. He was diagnosed with appendicitis. He underwent appendectomy. He recovered. Figure 2 shows the example marker.",
    ),
    (
        "glucose",
        "Age: 61. Sex: female. Fatigue and elevated blood glucose were reported. Diagnosis: type 2 diabetes. Treatment: metformin. Figure 3 shows the example marker.",
    ),
    (
        "joint",
        "A 50-year-old male had joint pain and swelling of the left knee. Possible arthritis. No trauma. Figure 4 shows the example marker.",
    ),
]


def fixtures(folder):
    with (
        zipfile.ZipFile(folder / "PMC3.zip", "w") as z,
        (folder / "cases.jsonl").open("w") as out,
    ):
        for i, (key, text) in enumerate(EXAMPLES, 1):
            article = f"PMC30000{i}"
            path = f"PMC3/PMC30/{article}_demo{i}_undivided_1_1.webp"
            img = Image.new("RGB", (480, 256), "#101827")
            draw = ImageDraw.Draw(img)
            draw.text(
                (26, 28), f"SYNTHETIC   /   FIGURE 0{i}", fill="#f3d197", font_size=18
            )
            for n in range(i):
                draw.ellipse(
                    (30 + n * 100, 102, 106 + n * 100, 178), outline="#dac398", width=4
                )
            draw.text((26, 210), "Example marker only", font_size=14)
            buf = io.BytesIO()
            img.save(buf, "WEBP", lossless=True)
            z.writestr(path, buf.getvalue())
            figure = {
                "archive": "PMC3.zip",
                "path": path,
                "figure": f"demo{i}",
                "reference": f"Figure {i}",
                "caption": f"Synthetic illustration with {i} circular marker(s).",
                "type": "Illustration",
                "subtype": "Geometric marker",
                "confirmed": True,
            }
            print(
                json.dumps(
                    {
                        "article": article,
                        "case_id": key,
                        "text": text,
                        "figures": [figure],
                    }
                ),
                file=out,
            )


def prepare(root):
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=root))
    fixtures(folder)
    return build(
        root,
        [folder / "PMC3.zip"],
        cases=folder / "cases.jsonl",
        per_folder=0,
        other=True,
    )

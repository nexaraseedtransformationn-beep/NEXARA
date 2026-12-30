import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path

ROOT = Path(".")
manifest = json.loads(
    (ROOT / "nexara_manifest.json").read_text(encoding="utf-8")
)

errors = []
valid = 0
all_bounds = []

for index, item in enumerate(manifest["characters"], 1):
    path = ROOT / "font_build/trace" / f"{item['id']}.svg"

    try:
        svg = ET.parse(path).getroot()

        group = next(
            (e for e in svg.iter()
             if e.tag.split("}")[-1] == "g"),
            None
        )

        if group is None:
            raise ValueError("Grup transformasi tidak ditemukan")

        transform = group.get("transform", "")
        translate = re.search(r"translate\(([^)]+)\)", transform)
        scale = re.search(r"scale\(([^)]+)\)", transform)

        if not translate or not scale:
            raise ValueError(f"Transformasi tidak dikenali: {transform}")

        tx, ty = map(
            float, translate.group(1).replace(",", " ").split()
        )
        sx, sy = map(
            float, scale.group(1).replace(",", " ").split()
        )

        matrix = (sx, 0, 0, sy, tx, ty)

        paths = [
            e for e in svg.iter()
            if e.tag.split("}")[-1] == "path" and e.get("d")
        ]

        if not paths:
            raise ValueError("Path kosong")

        pen = BoundsPen(None)

        for element in paths:
            transformed = TransformPen(pen, matrix)
            parse_path(element.get("d"), transformed)

        bounds = pen.bounds

        if bounds is None:
            raise ValueError("Geometri tidak memiliki batas")

        xmin, ymin, xmax, ymax = bounds

        if not all(map(
            lambda value: value == value and abs(value) != float("inf"),
            bounds
        )):
            raise ValueError("Koordinat tidak valid")

        if xmax <= xmin or ymax <= ymin:
            raise ValueError(f"Ukuran tidak valid: {bounds}")

        all_bounds.append((xmax - xmin, ymax - ymin))
        valid += 1

    except Exception as error:
        errors.append((item["id"], str(error)))

print("=== AUDIT GEOMETRI NEXARA ===")
print("Total glyph:", len(manifest["characters"]))
print("Geometri valid:", valid)
print("Geometri bermasalah:", len(errors))

if all_bounds:
    print("Lebar terkecil:", round(min(x[0] for x in all_bounds), 2))
    print("Lebar terbesar:", round(max(x[0] for x in all_bounds), 2))
    print("Tinggi terkecil:", round(min(x[1] for x in all_bounds), 2))
    print("Tinggi terbesar:", round(max(x[1] for x in all_bounds), 2))

for gid, error in errors:
    print("[GAGAL]", gid, error)

if valid != 162 or errors:
    raise SystemExit("AUDIT GEOMETRI GAGAL")

print("\nAUDIT GEOMETRI BERHASIL")

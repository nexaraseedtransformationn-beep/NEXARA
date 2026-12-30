import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

ROOT = Path(".")
BUILD = ROOT / "font_build"
UNITS = 1000
MARGIN = 100

manifest = json.loads(
    (ROOT / "nexara_manifest.json").read_text(encoding="utf-8")
)
items = manifest["characters"]

glyph_order = [".notdef"]
cmap = {}
glyphs = {}
metrics = {}
errors = []

for item in items:
    codepoint = int(item["codepoint"].replace("U+", ""), 16)
    glyph_name = f"uni{codepoint:04X}"

    try:
        svg = ET.parse(
            BUILD / "trace" / f"{item['id']}.svg"
        ).getroot()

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
            raise ValueError(f"Transformasi tidak dikenal: {transform}")

        tx, ty = map(
            float, translate.group(1).replace(",", " ").split()
        )
        sx, sy = map(
            float, scale.group(1).replace(",", " ").split()
        )

        source_matrix = (sx, 0, 0, sy, tx, ty)

        paths = [
            e for e in svg.iter()
            if e.tag.split("}")[-1] == "path" and e.get("d")
        ]

        bounds_pen = BoundsPen(None)

        for element in paths:
            parse_path(
                element.get("d"),
                TransformPen(bounds_pen, source_matrix)
            )

        bounds = bounds_pen.bounds

        if bounds is None:
            raise ValueError("Outline kosong")

        xmin, ymin, xmax, ymax = bounds
        width = xmax - xmin
        height = ymax - ymin

        factor = min(
            (UNITS - 2 * MARGIN) / width,
            (UNITS - 2 * MARGIN) / height
        )

        offset_x = (UNITS - width * factor) / 2 - xmin * factor
        offset_y = (UNITS - height * factor) / 2 - ymin * factor

        normalize_matrix = (
            factor, 0, 0, factor, offset_x, offset_y
        )

        pen = TTGlyphPen(None)
        quadratic_pen = Cu2QuPen(pen, max_err=1.0)

        for element in paths:
            normalized = TransformPen(
                quadratic_pen,
                normalize_matrix
            )
            transformed = TransformPen(
                normalized,
                source_matrix
            )
            parse_path(element.get("d"), transformed)

        glyphs[glyph_name] = pen.glyph()
        glyph_order.append(glyph_name)
        cmap[codepoint] = glyph_name
        metrics[glyph_name] = (UNITS, 0)

    except Exception as error:
        errors.append((item["id"], str(error)))

if errors:
    for gid, error in errors:
        print("[GAGAL]", gid, error)
    raise SystemExit("PEMBANGUNAN FONT GAGAL")

glyphs[".notdef"] = TTGlyphPen(None).glyph()
metrics[".notdef"] = (UNITS, 0)

fb = FontBuilder(UNITS, isTTF=True)
fb.setupGlyphOrder(glyph_order)
fb.setupCharacterMap(cmap)
fb.setupGlyf(glyphs)
fb.setupHorizontalMetrics(metrics)
fb.setupHorizontalHeader(ascent=900, descent=-200)
fb.setupNameTable({
    "familyName": "NEXARA",
    "styleName": "Regular",
    "uniqueFontIdentifier": "NEXARA-Font-Development-001",
    "fullName": "NEXARA Regular",
    "psName": "NEXARA-Regular",
    "version": "Version 0.3"
})
fb.setupOS2(
    sTypoAscender=900,
    sTypoDescender=-200,
    usWinAscent=900,
    usWinDescent=200
)
fb.setupPost()
fb.setupMaxp()

output = BUILD / "NEXARA-Regular.ttf"
fb.save(output)

font = TTFont(output)
font_cmap = font.getBestCmap()

if len(font_cmap) != len(items):
    raise SystemExit(
        f"AUDIT GAGAL: cmap berisi {len(font_cmap)} karakter"
    )

for item in items:
    cp = int(item["codepoint"].replace("U+", ""), 16)
    if cp not in font_cmap:
        raise SystemExit(f"Unicode hilang: U+{cp:04X}")

print("=== FONT NEXARA BERHASIL DIBANGUN ===")
print("Nama:", font["name"].getDebugName(1))
print("Versi:", font["name"].getDebugName(5))
print("Jumlah glyph:", len(items))
print("Jumlah Unicode:", len(font_cmap))
print("Ukuran font:", output.stat().st_size, "bytes")
print("File:", output)
print("\nAUDIT FONT BERHASIL")

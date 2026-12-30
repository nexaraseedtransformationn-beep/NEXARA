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

ROOT = Path(".")
UNITS = 1000
MARGIN = 100

manifest = json.loads(
    (ROOT / "nexara_manifest.json").read_text(encoding="utf-8")
)

item = next(
    x for x in manifest["characters"]
    if x["id"] == "NX-A01U"
)

codepoint = int(item["codepoint"].replace("U+", ""), 16)
glyph_name = f"uni{codepoint:04X}"

svg = ET.parse(
    ROOT / "font_work_test/NX-A01U_trace.svg"
).getroot()

# Ambil transformasi induk SVG
group = next(
    (e for e in svg.iter()
     if e.tag.split("}")[-1] == "g"),
    None
)

if group is None:
    raise ValueError("Grup transformasi SVG tidak ditemukan")

transform = group.get("transform", "")
translate = re.search(r"translate\(([^)]+)\)", transform)
scale_match = re.search(r"scale\(([^)]+)\)", transform)

if not translate or not scale_match:
    raise ValueError(f"Transformasi tidak dikenali: {transform}")

tx, ty = map(float, translate.group(1).replace(",", " ").split())
sx, sy = map(float, scale_match.group(1).replace(",", " ").split())

group_matrix = (sx, 0, 0, sy, tx, ty)

print("Transformasi induk:", group_matrix)

paths = [
    e for e in svg.iter()
    if e.tag.endswith("path") and e.get("d")
]

if not paths:
    raise ValueError("Tidak ada path SVG")

# Ukur batas setelah transformasi induk
bounds_pen = BoundsPen(None)

for element in paths:
    transformed = TransformPen(bounds_pen, group_matrix)
    parse_path(element.get("d"), transformed)

bounds = bounds_pen.bounds

if bounds is None:
    raise ValueError("Outline tidak memiliki batas")

xmin, ymin, xmax, ymax = bounds
width = xmax - xmin
height = ymax - ymin

if width <= 0 or height <= 0:
    raise ValueError("Ukuran outline tidak valid")

# Normalisasi ke area font
factor = min(
    (UNITS - 2 * MARGIN) / width,
    (UNITS - 2 * MARGIN) / height
)

offset_x = MARGIN - xmin * factor
offset_y = MARGIN - ymin * factor

normalize_matrix = (
    factor, 0, 0, factor,
    offset_x, offset_y
)

print("Batas asli:", bounds)
print("Skala:", factor)
print("Ukuran akhir:", width * factor, height * factor)

# Bangun outline quadratic
pen = TTGlyphPen(None)
quadratic_pen = Cu2QuPen(pen, max_err=1.0)

for element in paths:
    normalized = TransformPen(
        quadratic_pen,
        normalize_matrix
    )
    transformed = TransformPen(
        normalized,
        group_matrix
    )
    parse_path(element.get("d"), transformed)

glyph = pen.glyph()

# Buat font TTF
fb = FontBuilder(UNITS, isTTF=True)

fb.setupGlyphOrder([".notdef", glyph_name])
fb.setupCharacterMap({codepoint: glyph_name})

fb.setupGlyf({
    ".notdef": TTGlyphPen(None).glyph(),
    glyph_name: glyph
})

fb.setupHorizontalMetrics({
    ".notdef": (UNITS, 0),
    glyph_name: (UNITS, 0)
})

fb.setupHorizontalHeader(ascent=900, descent=-200)

fb.setupNameTable({
    "familyName": "NEXARA",
    "styleName": "Regular",
    "uniqueFontIdentifier": "NEXARA-Test-002",
    "fullName": "NEXARA Test Font",
    "psName": "NEXARA-Test",
    "version": "Version 0.2"
})

fb.setupOS2(
    sTypoAscender=900,
    sTypoDescender=-200,
    usWinAscent=900,
    usWinDescent=200
)

fb.setupPost()
fb.setupMaxp()

output = ROOT / "font_work_test/NEXARA_Test.ttf"
fb.save(output)

print("\nFONT BERHASIL DIBUAT")
print("Glyph:", item["name"])
print("Unicode:", hex(codepoint))
print("Jumlah path:", len(paths))
print("Output:", output)

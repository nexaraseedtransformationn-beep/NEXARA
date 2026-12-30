import json
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

root = Path(".")
items = json.loads(
    Path("nexara_manifest.json").read_text(encoding="utf-8")
)["characters"]

font = TTFont("font_build/NEXARA-Regular.ttf")
glyf = font["glyf"]
cmap = font.getBestCmap()

records = []
errors = []

for item in items:
    cp = int(item["codepoint"].replace("U+", ""), 16)
    name = cmap.get(cp)

    if not name:
        errors.append(f"Unicode hilang: {item['id']}")
        continue

    glyph = glyf[name]
    pen = BoundsPen(glyf)
    glyph.draw(pen, glyf)

    if pen.bounds is None:
        errors.append(f"Outline kosong: {item['id']}")
        continue

    x0, y0, x1, y1 = pen.bounds
    width = x1 - x0
    height = y1 - y0

    records.append({
        "id": item["id"],
        "category": item["category"],
        "width": width,
        "height": height,
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "contours": glyph.numberOfContours
    })

print("=== AUDIT KUALITAS FONT ===")
print("Glyph diperiksa:", len(records))
print("Outline bermasalah:", len(errors))

for category in sorted(set(x["category"] for x in records)):
    group = [x for x in records if x["category"] == category]
    print(
        f"{category:14} jumlah={len(group):2} "
        f"lebar={min(x['width'] for x in group):.0f}-"
        f"{max(x['width'] for x in group):.0f} "
        f"tinggi={min(x['height'] for x in group):.0f}-"
        f"{max(x['height'] for x in group):.0f}"
    )

print("\n=== 15 GLYPH TERKECIL ===")
for x in sorted(records, key=lambda x: x["width"] * x["height"])[:15]:
    print(
        x["id"], x["category"],
        f"lebar={x['width']:.0f}",
        f"tinggi={x['height']:.0f}",
        f"kontur={x['contours']}"
    )

print("\n=== 15 GLYPH TERBESAR ===")
for x in sorted(records, key=lambda x: x["width"] * x["height"], reverse=True)[:15]:
    print(
        x["id"], x["category"],
        f"lebar={x['width']:.0f}",
        f"tinggi={x['height']:.0f}",
        f"kontur={x['contours']}"
    )

for error in errors:
    print("[GAGAL]", error)

if errors or len(records) != 162:
    raise SystemExit("AUDIT KUALITAS GAGAL")

print("\nAUDIT KUALITAS GEOMETRI BERHASIL")

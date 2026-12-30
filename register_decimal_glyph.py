import json
import csv
import io
import os
from pathlib import Path

ROOT = Path(".")
GLYPH_ID = "NX-P21"
CODEPOINT = "U+E0A2"
GLYPH_CHAR = chr(int(CODEPOINT[2:], 16))

manifest_path = ROOT / "nexara_manifest.json"
inventory_path = ROOT / "nexara_inventory.csv"
svg_path = ROOT / "glyphs" / f"{GLYPH_ID}.svg"

keyboard_paths = [
    ROOT / "keyboard" / "keyboard_layout.json",
    ROOT / "android-ime" / "assets" / "keyboard_layout.json",
]

# ---------- PREFLIGHT ----------
for path in [manifest_path, inventory_path, *keyboard_paths]:
    if not path.exists():
        raise SystemExit(f"FILE TIDAK DITEMUKAN: {path}")

if svg_path.exists():
    raise SystemExit(f"SVG SUDAH ADA: {svg_path}")

manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
items = manifest["characters"]

if any(x["id"] == GLYPH_ID for x in items):
    raise SystemExit("ID SUDAH TERDAFTAR")

if any(x["codepoint"] == CODEPOINT for x in items):
    raise SystemExit("CODEPOINT SUDAH DIGUNAKAN")

template = next(
    (x for x in items if x["id"] == "NX-P20"),
    None
)

if template is None:
    raise SystemExit("TEMPLATE NX-P20 TIDAK DITEMUKAN")

keyboards = []
for path in keyboard_paths:
    data = json.loads(path.read_text(encoding="utf-8"))
    category = next(
        (x for x in data["categories"]
         if x["id"] == "punctuation"),
        None
    )
    if category is None:
        raise SystemExit(f"KATEGORI PUNCTUATION HILANG: {path}")
    if any(k["id"] == GLYPH_ID for k in category["keys"]):
        raise SystemExit(f"GLYPH SUDAH ADA DI KEYBOARD: {path}")
    keyboards.append((path, data, category))

# ---------- NEW MANIFEST ENTRY ----------
new_item = dict(template)
new_item.update({
    "id": GLYPH_ID,
    "category": "punctuation",
    "name": "Veyrel",
    "pronunciation": "vey-rel",
    "function": "decimal_separator",
    "codepoint": CODEPOINT,
    "svg_file": f"glyphs/{GLYPH_ID}.svg",
})

position = next(
    i for i, x in enumerate(items)
    if x["id"] == "NX-P20"
)
items.insert(position + 1, new_item)

manifest["glyph_count"] = len(items)
manifest["encoding"] = "Private Use Area mapping U+E000..U+E0A2 (project-local; not Unicode-standardized)"

# ---------- ORGANIC GLYPH SVG ----------
svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
<path d="M 77 48 C 103 55, 127 73, 121 94 C 116 112, 88 116, 83 137 C 80 150, 91 160, 108 163"
fill="none" stroke="#111111" stroke-width="11"
stroke-linecap="round" stroke-linejoin="round"/>
<path d="M 105 43 C 116 35, 130 39, 134 50 C 137 61, 126 69, 115 65 C 104 61, 98 51, 105 43 Z"
fill="none" stroke="#111111" stroke-width="8"
stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="108" cy="163" r="6" fill="#111111"/>
</svg>
'''

# ---------- KEYBOARD ENTRIES ----------
for path, data, category in keyboards:
    key = dict(next(
        k for k in category["keys"]
        if k["id"] == "NX-P20"
    ))
    key.update({
        "id": GLYPH_ID,
        "glyph": GLYPH_CHAR,
        "codepoint": CODEPOINT,
        "name": "Veyrel",
        "pronunciation": "vey-rel",
        "function": "decimal_separator",
    })
    index = next(
        i for i, k in enumerate(category["keys"])
        if k["id"] == "NX-P20"
    )
    category["keys"].insert(index + 1, key)

# ---------- INVENTORY ----------
text = inventory_path.read_text(encoding="utf-8-sig")
reader = csv.DictReader(io.StringIO(text))
rows = list(reader)
fields = reader.fieldnames

if not fields:
    raise SystemExit("HEADER INVENTORY TIDAK VALID")

if any(row.get("id") == GLYPH_ID for row in rows):
    raise SystemExit("ID SUDAH ADA DI INVENTORY")

new_row = {
    "id": GLYPH_ID,
    "category": "punctuation",
    "name": "Veyrel",
    "pronunciation": "vey-rel",
    "function": "decimal_separator",
    "codepoint": CODEPOINT,
    "svg_file": f"glyphs/{GLYPH_ID}.svg",
}
rows.append(new_row)

output = io.StringIO()
writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
writer.writeheader()
writer.writerows(rows)
inventory_output = "\ufeff" + output.getvalue()

# ---------- WRITE FILES ----------
def atomic_write(path, content):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(content, encoding="utf-8")
    os.replace(temp, path)

atomic_write(svg_path, svg)
atomic_write(
    manifest_path,
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
)
atomic_write(inventory_path, inventory_output)

for path, data, category in keyboards:
    atomic_write(
        path,
        json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )

print("REGISTRASI GLYPH BERHASIL")
print("ID:", GLYPH_ID)
print("Nama: Veyrel")
print("Fungsi: decimal_separator")
print("Codepoint:", CODEPOINT)
print("Total glyph:", len(items))
print("Keyboard diperbarui:", len(keyboard_paths))
print("SVG:", svg_path)

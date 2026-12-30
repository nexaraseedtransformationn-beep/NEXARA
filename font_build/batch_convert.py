import json
import subprocess
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(".")
BUILD = ROOT / "font_build"

manifest = json.loads(
    (ROOT / "nexara_manifest.json").read_text(encoding="utf-8")
)

items = manifest["characters"]
success = 0
errors = []

for index, item in enumerate(items, 1):
    gid = item["id"]
    source = ROOT / item["svg_file"]

    png = BUILD / "png" / f"{gid}.png"
    pbm = BUILD / "pbm" / f"{gid}.pbm"
    traced = BUILD / "trace" / f"{gid}.svg"

    try:
        cairosvg.svg2png(
            url=str(source),
            write_to=str(png),
            output_width=800,
            output_height=800,
            background_color="#ffffff"
        )

        image = Image.open(png).convert("L")
        bitmap = image.point(
            lambda pixel: 0 if pixel < 128 else 255
        ).convert("1")
        bitmap.save(pbm)

        subprocess.run(
            [
                "potrace",
                "-s",
                "-o", str(traced),
                str(pbm)
            ],
            check=True,
            capture_output=True,
            text=True
        )

        if not traced.exists() or traced.stat().st_size == 0:
            raise RuntimeError("Hasil tracing kosong")

        success += 1

        if index % 10 == 0 or index == len(items):
            print(f"[{index}/{len(items)}] Berhasil: {gid}")

    except Exception as error:
        errors.append((gid, str(error)))
        print(f"[GAGAL] {gid}: {error}")

print("\n=== HASIL KONVERSI ===")
print("Total:", len(items))
print("Berhasil:", success)
print("Gagal:", len(errors))

for gid, error in errors:
    print("[MASALAH]", gid, error)

if success != len(items):
    raise SystemExit("KONVERSI BELUM LENGKAP")

print("\nKONVERSI 162 GLYPH BERHASIL")

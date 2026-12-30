import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "nexara_manifest.json"

def load_glyphs():
    with open(MANIFEST, "r", encoding="utf-8") as f:
        data = json.load(f)

    glyphs = {}

    for item in data["characters"]:
        codepoint = int(item["codepoint"].replace("U+", ""), 16)
        char = chr(codepoint)
        glyphs[char] = item

    return glyphs

def tokenize(source):
    glyphs = load_glyphs()
    tokens = []

    for char in source:
        if char.isspace():
            continue

        item = glyphs.get(char)

        if item:
            tokens.append({
                "glyph": char,
                "id": item["id"],
                "name": item["name"],
                "category": item["category"]
            })
        else:
            tokens.append({
                "glyph": char,
                "id": "UNRECOGNIZED",
                "name": "UNKNOWN",
                "category": "ERROR"
            })

    return tokens

if __name__ == "__main__":
    glyphs = load_glyphs()

    print("NEXARA GLYPH LOADER")
    print("Jumlah glyph:", len(glyphs))

    sample = next(iter(glyphs))
    print("Tes karakter pertama:")

    for token in tokenize(sample):
        print(token)

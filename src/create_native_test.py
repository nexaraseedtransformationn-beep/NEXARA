import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
data = json.loads((root / "nexara_manifest.json").read_text(encoding="utf-8"))
by_id = {x["id"]: chr(int(x["codepoint"][2:], 16)) for x in data["characters"]}

def g(code):
    return by_id[code]

def number(n):
    return "".join(g(f"NX-D{int(d):02d}") for d in str(n))

def name(s):
    result = ""
    for c in s:
        item = next(
            x for x in data["characters"]
            if x.get("latin_reference", "").lower() == c.lower()
            and x["category"] == ("uppercase" if c.isupper() else "lowercase")
        )
        result += chr(int(item["codepoint"][2:], 16))
    return result

program = (
    g("NX-E01")
    + g("NX-C01") + name("nilai") + g("NX-M08")
    + number(40) + g("NX-M01") + number(2) + g("NX-P01")
    + g("NX-C27") + name("nilai") + g("NX-P01")
    + g("NX-E02")
)

(root / "examples" / "native_42.nx").write_text(program, encoding="utf-8")
print("Program NEXARA Native dibuat.")
print("Jumlah karakter:", len(program))

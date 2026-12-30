import json
import sys
import io
import contextlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import nexara_native as nx

data = json.loads((ROOT / "nexara_manifest.json").read_text(encoding="utf-8"))
by_id = {x["id"]: chr(int(x["codepoint"][2:], 16)) for x in data["characters"]}

def g(code):
    return by_id[code]

def num(n):
    return "".join(g(f"NX-D{int(d):02d}") for d in str(n))

def name(s):
    result = ""
    for c in s:
        category = "uppercase" if c.isupper() else "lowercase"
        item = next(
            x for x in data["characters"]
            if x.get("latin_reference", "").lower() == c.lower()
            and x["category"] == category
        )
        result += chr(int(item["codepoint"][2:], 16))
    return result

def program(*statements):
    return g("NX-E01") + "".join(statements) + g("NX-E02")

def declaration(variable, expression):
    return g("NX-C01") + name(variable) + g("NX-M08") + expression + g("NX-P01")

def output(expression):
    return g("NX-C27") + expression + g("NX-P01")

tests = [
    (
        "Variabel dan penjumlahan",
        program(
            declaration("nilai", num(40) + g("NX-M01") + num(2)),
            output(name("nilai"))
        ),
        "42"
    ),
    (
        "Prioritas perkalian",
        program(output(
            num(2) + g("NX-M01") + num(3) + g("NX-M03") + num(4)
        )),
        "14"
    ),
    (
        "Pengelompokan matematika",
        program(output(
            g("NX-P04") + num(2) + g("NX-M01") + num(3)
            + g("NX-P05") + g("NX-M03") + num(4)
        )),
        "20"
    ),
]

passed = 0

for title, source, expected in tests:
    result = io.StringIO()
    try:
        with contextlib.redirect_stdout(result):
            nx.run(source)

        actual = result.getvalue().strip()

        if actual == expected:
            print("[LULUS]", title, "=>", actual)
            passed += 1
        else:
            print("[GAGAL]", title, "| Hasil:", actual)
    except Exception as e:
        print("[ERROR]", title, "|", repr(e))

print(f"\nHASIL: {passed}/{len(tests)} pengujian lulus")

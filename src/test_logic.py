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

def program(expr):
    return g("NX-E01") + g("NX-C27") + expr + g("NX-P01") + g("NX-E02")

tests = [
    ("True", g("NX-L01"), "True"),
    ("False", g("NX-L02"), "False"),
    ("Equal", num(5)+g("NX-M08")+num(5), "True"),
    ("Greater", num(8)+g("NX-M10")+num(3), "True"),
    ("AND", g("NX-L01")+g("NX-L03")+g("NX-L02"), "False"),
    ("OR", g("NX-L01")+g("NX-L04")+g("NX-L02"), "True"),
    ("NOT", g("NX-L05")+g("NX-L02"), "True"),
]

passed = 0
for title, expr, expected in tests:
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output):
            nx.run(program(expr))
        actual = output.getvalue().strip()
        if actual == expected:
            print("[LULUS]", title, "=>", actual)
            passed += 1
        else:
            print("[GAGAL]", title, "=>", actual)
    except Exception as e:
        print("[ERROR]", title, repr(e))

print(f"\nHASIL: {passed}/{len(tests)} pengujian lulus")

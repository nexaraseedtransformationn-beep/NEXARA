import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nexara_native as nx

def g(gid):
    return nx.glyph(gid)

def var(name):
    return "".join(
        chr(int(x["codepoint"][2:], 16))
        for ch in name
        for x in nx.DATA["characters"]
        if x["category"] == "lowercase"
        and x["latin_reference"] == ch
    )

def num(n):
    return "".join(g(f"NX-D{d:02d}") for d in map(int, str(n)))

def run_list_test(name, source, expected):
    output = []
    old_print = __builtins__.print
    try:
        import builtins
        builtins.print = lambda value: output.append(value)
        nx.run(source)
    finally:
        builtins.print = old_print

    result = output[-1] if output else None
    if result == expected:
        print(f"[LULUS] {name} => {result}")
    else:
        print(f"[GAGAL] {name} => {result}, diharapkan {expected}")
        raise SystemExit(1)

E, Z = g("NX-E01"), g("NX-E02")
C, O, P = g("NX-C12"), g("NX-C27"), g("NX-C15")
EQ, END, OPEN, CLOSE = g("NX-M08"), g("NX-P01"), g("NX-P04"), g("NX-P05")
SEP = g("NX-P10")
a = var("data")
i = var("hasil")

run_list_test(
    "Buat dan baca elemen",
    E + C + a + EQ + OPEN + num(10) + SEP + num(20) + SEP + num(30) + CLOSE + END
    + O + P + a + OPEN + num(1) + CLOSE + END + Z,
    20
)

run_list_test(
    "Ubah elemen",
    E + C + a + EQ + OPEN + num(10) + SEP + num(20) + CLOSE + END
    + P + a + OPEN + num(1) + CLOSE + EQ + num(42) + END
    + O + P + a + OPEN + num(1) + CLOSE + END + Z,
    42
)

run_list_test(
    "Gunakan elemen dalam perhitungan",
    E + C + a + EQ + OPEN + num(10) + SEP + num(20) + CLOSE + END
    + g("NX-C01") + i + EQ + P + a + OPEN + num(0) + CLOSE
    + g("NX-M01") + P + a + OPEN + num(1) + CLOSE + END
    + O + i + END + Z,
    30
)

print("HASIL: 3/3 pengujian LIST lulus")

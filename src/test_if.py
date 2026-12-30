import io
import contextlib
import sys

sys.path.insert(0, "src")
import nexara_native as nx

def g(x):
    return nx.glyph(x)

def num(n):
    return "".join(g(f"NX-D{int(d):02d}") for d in str(n))

def program(condition, yes, no=None):
    s = g("NX-E01")
    s += g("NX-L13") + condition + g("NX-C10")
    s += yes + g("NX-C11")

    if no is not None:
        s += g("NX-L14") + g("NX-C10")
        s += no + g("NX-C11")

    return s + g("NX-E02")

def output(value):
    return g("NX-C27") + value + g("NX-P01")

tests = [
    ("IF benar", g("NX-L01"), output(num(42)), None, "42"),
    ("IF salah", g("NX-L02"), output(num(42)), None, ""),
    ("IF ELSE benar", g("NX-L01"), output(num(1)), output(num(2)), "1"),
    ("IF ELSE salah", g("NX-L02"), output(num(1)), output(num(2)), "2"),
    ("Perbandingan", num(8)+g("NX-M10")+num(3), output(num(99)), output(num(0)), "99"),
]

passed = 0

for title, condition, yes, no, expected in tests:
    result = io.StringIO()
    try:
        with contextlib.redirect_stdout(result):
            nx.run(program(condition, yes, no))

        actual = result.getvalue().strip()
        if actual == expected:
            print("[LULUS]", title, "=>", actual)
            passed += 1
        else:
            print("[GAGAL]", title, "=>", repr(actual))
    except Exception as e:
        print("[ERROR]", title, repr(e))

print(f"\nHASIL: {passed}/{len(tests)} pengujian lulus")

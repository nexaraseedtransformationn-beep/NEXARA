import io
import contextlib
import sys

sys.path.insert(0, "src")
import nexara_native as nx

def g(x):
    return nx.glyph(x)

def num(n):
    return "".join(g(f"NX-D{int(d):02d}") for d in str(n))

def var(name):
    result = ""
    for char in name:
        item = next(
            x for x in nx.DATA["characters"]
            if x["category"] == "lowercase"
            and x["latin_reference"].lower() == char.lower()
        )
        result += nx.glyph(item["id"])
    return result

def program(body):
    return g("NX-E01") + body + g("NX-E02")

def function(name, params, body):
    s = g("NX-C03") + var(name) + g("NX-P04")
    s += g("NX-P10").join(var(x) for x in params)
    return s + g("NX-P05") + g("NX-C10") + body + g("NX-C11")

def call(name, args):
    return g("NX-C04") + var(name) + g("NX-P04")
    # Digabungkan oleh helper di bawah

def invoke(name, args):
    s = g("NX-C04") + var(name) + g("NX-P04")
    s += g("NX-P10").join(args)
    return s + g("NX-P05")

def output(value):
    return g("NX-C27") + value + g("NX-P01")

def ret(value):
    return g("NX-C05") + value + g("NX-P01")

tests = [
    (
        "Fungsi tanpa parameter",
        function("hasil", [], ret(num(42))) +
        output(invoke("hasil", [])),
        "42"
    ),
    (
        "Fungsi dengan parameter",
        function("jumlah", ["a", "b"],
                 ret(var("a") + g("NX-M01") + var("b"))) +
        output(invoke("jumlah", [num(20), num(22)])),
        "42"
    ),
    (
        "Fungsi dipanggil dalam perhitungan",
        function("kali", ["a"], ret(var("a") + g("NX-M03") + num(2))) +
        output(invoke("kali", [num(21)]) + g("NX-M01") + num(1)),
        "43"
    ),
]

passed = 0
for title, body, expected in tests:
    result = io.StringIO()
    try:
        with contextlib.redirect_stdout(result):
            nx.run(program(body))
        actual = result.getvalue().strip()
        if actual == expected:
            print("[LULUS]", title, "=>", actual)
            passed += 1
        else:
            print("[GAGAL]", title, "=>", repr(actual))
    except Exception as e:
        print("[ERROR]", title, repr(e))

print(f"\nHASIL: {passed}/{len(tests)} pengujian lulus")

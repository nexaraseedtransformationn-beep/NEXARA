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

def invoke(name, args):
    s = g("NX-C04") + var(name) + g("NX-P04")
    s += g("NX-P10").join(args)
    return s + g("NX-P05")

def output(value):
    return g("NX-C27") + value + g("NX-P01")

def ret(value):
    return g("NX-C05") + value + g("NX-P01")

def function(name, params, body):
    s = g("NX-C03") + var(name) + g("NX-P04")
    s += g("NX-P10").join(var(x) for x in params)
    return s + g("NX-P05") + g("NX-C10") + body + g("NX-C11")

def factorial():
    n = var("n")
    condition = n + g("NX-M13") + num(1)

    yes = ret(num(1))
    no = ret(
        n + g("NX-M03") +
        invoke("faktorial", [n + g("NX-M02") + num(1)])
    )

    body = (
        g("NX-L13") + condition +
        g("NX-C10") + yes + g("NX-C11") +
        g("NX-L14") + g("NX-C10") + no + g("NX-C11")
    )

    return function("faktorial", ["n"], body)

tests = [
    ("Faktorial 1", 1, "1"),
    ("Faktorial 3", 3, "6"),
    ("Faktorial 5", 5, "120"),
    ("Faktorial 7", 7, "5040"),
]

passed = 0

for title, value, expected in tests:
    result = io.StringIO()
    try:
        source = program(
            factorial() +
            output(invoke("faktorial", [num(value)]))
        )
        with contextlib.redirect_stdout(result):
            nx.run(source)

        actual = result.getvalue().strip()
        if actual == expected:
            print("[LULUS]", title, "=>", actual)
            passed += 1
        else:
            print("[GAGAL]", title, "=>", repr(actual))
    except Exception as e:
        print("[ERROR]", title, repr(e))

print(f"\nHASIL: {passed}/{len(tests)} pengujian lulus")

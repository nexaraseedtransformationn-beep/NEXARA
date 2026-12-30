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
    return "".join(g("NX-A01U") for _ in name)

def program(body):
    return g("NX-E01") + body + g("NX-E02")

def declare(name, value):
    return g("NX-C01") + var(name) + g("NX-M08") + value + g("NX-P01")

def output(value):
    return g("NX-C27") + value + g("NX-P01")

def loop(condition, body):
    return g("NX-C06") + condition + g("NX-C10") + body + g("NX-C11")

tests = []

# Uji loop tiga kali: 0, 1, 2
i = var("i")
init = declare("i", num(0))
condition = i + g("NX-M11") + num(3)
increment = declare("i", i + g("NX-M01") + num(1))
body = output(i) + increment
tests.append(("LOOP tiga kali", init + loop(condition, body), "0\n1\n2"))

# Uji BREAK: hanya mencetak angka 7 satu kali
break_body = output(num(7)) + g("NX-C07") + g("NX-P01")
tests.append(("BREAK", loop(g("NX-L01"), break_body), "7"))

# Uji kondisi awal salah: tidak mencetak apa pun
tests.append(("LOOP kondisi salah", loop(g("NX-L02"), output(num(9))), ""))

passed = 0

for title, body, expected in tests:
    result = io.StringIO()
    try:
        with contextlib.redirect_stdout(result):
            nx.run(program(body))
        actual = result.getvalue().strip()
        if actual == expected:
            print("[LULUS]", title, "=>", repr(actual))
            passed += 1
        else:
            print("[GAGAL]", title, "=>", repr(actual))
    except Exception as e:
        print("[ERROR]", title, repr(e))

print(f"\nHASIL: {passed}/{len(tests)} pengujian lulus")

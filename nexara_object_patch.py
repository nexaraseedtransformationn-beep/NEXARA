from pathlib import Path

p = Path("src/nexara_native.py")
s = p.read_text(encoding="utf-8")

expr_anchor = '''        elif t == ("PROGRAMMING", "NX-C15"):
            name = self.take("IDENT")[1]
            if name not in self.env or not isinstance(self.env[name], list):
'''
expr_new = '''        elif t == ("PROGRAMMING", "NX-C14"):
            name = self.take("IDENT")[1]
            if name not in self.env or not isinstance(self.env[name], dict):
                raise TypeError(f"OBJECT tidak ditemukan: {name}")
            self.take("PUNCTUATION", "NX-P04")
            prop = self.take("IDENT")[1]
            self.take("PUNCTUATION", "NX-P05")
            if prop not in self.env[name]:
                raise NameError(f"PROPERTY tidak ditemukan: {prop}")
            left = self.env[name][prop]

        elif t == ("PROGRAMMING", "NX-C15"):
            name = self.take("IDENT")[1]
            if name not in self.env or not isinstance(self.env[name], list):
'''

stmt_anchor = '''        elif t == ("PROGRAMMING", "NX-C15"):
            self.take()
            name = self.take("IDENT")[1]
            if name not in self.env or not isinstance(self.env[name], list):
'''
stmt_new = '''        elif t == ("PROGRAMMING", "NX-C13"):
            self.take()
            name = self.take("IDENT")[1]
            self.take("MATHEMATICS", "NX-M08")
            self.take("PUNCTUATION", "NX-P04")
            properties = {}
            if self.peek() != ("PUNCTUATION", "NX-P05"):
                while True:
                    prop = self.take("IDENT")[1]
                    self.take("MATHEMATICS", "NX-M08")
                    if prop in properties:
                        raise SyntaxError(f"PROPERTY duplikat: {prop}")
                    properties[prop] = self.expression()
                    if self.peek() != ("PUNCTUATION", "NX-P10"):
                        break
                    self.take()
            self.take("PUNCTUATION", "NX-P05")
            self.take("PUNCTUATION", "NX-P01")
            if execute:
                self.env[name] = properties

        elif t == ("PROGRAMMING", "NX-C14"):
            self.take()
            name = self.take("IDENT")[1]
            if name not in self.env or not isinstance(self.env[name], dict):
                raise TypeError(f"OBJECT tidak ditemukan: {name}")
            self.take("PUNCTUATION", "NX-P04")
            prop = self.take("IDENT")[1]
            self.take("PUNCTUATION", "NX-P05")
            self.take("MATHEMATICS", "NX-M08")
            value = self.expression()
            self.take("PUNCTUATION", "NX-P01")
            if execute:
                if prop not in self.env[name]:
                    raise NameError(f"PROPERTY tidak ditemukan: {prop}")
                self.env[name][prop] = value

        elif t == ("PROGRAMMING", "NX-C15"):
            self.take()
            name = self.take("IDENT")[1]
            if name not in self.env or not isinstance(self.env[name], list):
'''

if s.count(expr_anchor) != 1 or s.count(stmt_anchor) != 1:
    raise SystemExit("GAGAL: posisi kode tidak cocok. File asli tidak diubah.")

s = s.replace(expr_anchor, expr_new, 1)
s = s.replace(stmt_anchor, stmt_new, 1)
p.write_text(s, encoding="utf-8")
print("[OK] OBJECT dan PROPERTY ditambahkan.")

test = r'''import sys
import builtins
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
        if x["category"] == "lowercase" and x["latin_reference"] == ch
    )

def num(n):
    return "".join(g(f"NX-D{d:02d}") for d in map(int, str(n)))

def check(name, source, expected):
    output = []
    old_print = builtins.print
    try:
        builtins.print = lambda *a, **k: output.append(" ".join(map(str, a)))
        nx.run(source)
    finally:
        builtins.print = old_print
    result = output[-1] if output else None
    if result == str(expected):
        print(f"[LULUS] {name} => {result}")
    else:
        print(f"[GAGAL] {name} => {result}, diharapkan {expected}")
        raise SystemExit(1)

E, Z = g("NX-E01"), g("NX-E02")
OBJ, PROP, OUT = g("NX-C13"), g("NX-C14"), g("NX-C27")
EQ, END = g("NX-M08"), g("NX-P01")
OPEN, CLOSE, SEP = g("NX-P04"), g("NX-P05"), g("NX-P10")
QUOTE = g("NX-P08")

obj, nama, umur = var("profil"), var("nama"), var("umur")
create = (
    E + OBJ + obj + EQ + OPEN +
    nama + EQ + QUOTE + "Agus" + QUOTE + SEP +
    umur + EQ + num(31) + CLOSE + END
)

check("OBJECT dan PROPERTY teks",
      create + OUT + PROP + obj + OPEN + nama + CLOSE + END + Z, "Agus")
check("PROPERTY angka",
      create + OUT + PROP + obj + OPEN + umur + CLOSE + END + Z, "31")

change = PROP + obj + OPEN + umur + CLOSE + EQ + num(32) + END
check("Ubah PROPERTY",
      create + change + OUT + PROP + obj + OPEN + umur + CLOSE + END + Z, "32")

check("PROPERTY dalam perhitungan",
      create + OUT + PROP + obj + OPEN + umur + CLOSE +
      g("NX-M01") + num(1) + END + Z, "32")

print("OBJECT TEST: 4/4 LULUS")
'''
Path("src/test_object.py").write_text(test, encoding="utf-8")
print("[OK] Tes OBJECT dibuat.")

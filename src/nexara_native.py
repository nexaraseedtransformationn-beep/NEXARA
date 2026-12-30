#!/usr/bin/env python3
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "nexara_manifest.json").read_text(encoding="utf-8"))

BY_ID = {x["id"]: x for x in DATA["characters"]}
BY_CHAR = {
    chr(int(x["codepoint"][2:], 16)): x
    for x in DATA["characters"]
}

def glyph(gid):
    return chr(int(BY_ID[gid]["codepoint"][2:], 16))

def lex(source):
    result = []
    i = 0

    while i < len(source):
        c = source[i]

        if c.isspace():
            i += 1
            continue

        item = BY_CHAR.get(c)
        if item is None:
            raise SyntaxError(f"Karakter tidak dikenal pada posisi {i}: {c!r}")

        category = item["category"]

        if category == "digit":
            digits = []
            while i < len(source):
                x = BY_CHAR.get(source[i])
                if not x or x["category"] != "digit":
                    break
                digits.append(str(x["function"][-1]))
                i += 1
            result.append(("NUMBER", int("".join(digits))))
            continue

        if category in ("uppercase", "lowercase"):
            letters = []
            while i < len(source):
                x = BY_CHAR.get(source[i])
                if not x or x["category"] not in ("uppercase", "lowercase"):
                    break
                letters.append(x["latin_reference"])
                i += 1
            result.append(("IDENT", "".join(letters)))
            continue

        if item["id"] == "NX-P08":
            i += 1
            chars = []
            while i < len(source) and source[i] != glyph("NX-P08"):
                chars.append(source[i])
                i += 1
            if i >= len(source):
                raise SyntaxError("Teks belum ditutup dengan glyph kutip")
            i += 1
            result.append(("STRING", "".join(chars)))
            continue

        result.append((category.upper(), item["id"]))
        i += 1

    return result

class LoopBreak(Exception):
    pass

class FunctionReturn(Exception):
    def __init__(self, value):
        self.value = value

class Parser:
    def __init__(self, tokens, env=None, functions=None):
        self.t = tokens
        self.p = 0
        self.env = {} if env is None else env
        self.functions = {} if functions is None else functions

    def peek(self):
        return self.t[self.p] if self.p < len(self.t) else None

    def take(self, kind=None, value=None):
        t = self.peek()
        if t is None:
            raise SyntaxError("Program berakhir terlalu cepat")
        if kind is not None and t[0] != kind:
            raise SyntaxError(f"Token {kind} diharapkan, ditemukan {t}")
        if value is not None and t[1] != value:
            raise SyntaxError(f"{value} diharapkan, ditemukan {t}")
        self.p += 1
        return t

    def expression(self, minimum=0):
        t = self.take()

        if t[0] in ("NUMBER", "STRING"):
            left = t[1]

        elif t == ("PROGRAMMING", "NX-C04"):
            name = self.take("IDENT")[1]
            if name not in self.functions:
                raise NameError(f"Fungsi belum dibuat: {name}")

            self.take("PUNCTUATION", "NX-P04")
            args = []
            if self.peek() != ("PUNCTUATION", "NX-P05"):
                args.append(self.expression())
                while self.peek() == ("PUNCTUATION", "NX-P10"):
                    self.take()
                    args.append(self.expression())
            self.take("PUNCTUATION", "NX-P05")

            params, body = self.functions[name]
            if len(args) != len(params):
                raise TypeError(
                    f"Fungsi {name} membutuhkan {len(params)} parameter, "
                    f"menerima {len(args)}"
                )

            worker = Parser(
                body,
                env=dict(zip(params, args)),
                functions=self.functions
            )
            try:
                worker.execute_body()
                left = None
            except FunctionReturn as result:
                left = result.value

        elif t == ("PROGRAMMING", "NX-C14"):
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
                raise TypeError(f"Daftar tidak ditemukan: {name}")
            self.take("PUNCTUATION", "NX-P04")
            index = self.expression()
            self.take("PUNCTUATION", "NX-P05")
            left = self.env[name][index]

        elif t == ("LOGIC", "NX-L01"):
            left = True
        elif t == ("LOGIC", "NX-L02"):
            left = False

        elif t[0] == "IDENT":
            if t[1] not in self.env:
                raise NameError(f"Variabel belum dibuat: {t[1]}")
            left = self.env[t[1]]

        elif t == ("MATHEMATICS", "NX-M19"):
            left = -self.expression(60)

        elif t == ("LOGIC", "NX-L05"):
            left = not self.expression(60)

        elif t == ("PUNCTUATION", "NX-P04"):
            left = self.expression()
            self.take("PUNCTUATION", "NX-P05")

        else:
            raise SyntaxError(f"Ekspresi tidak valid: {t}")

        precedence = {
            "NX-L04": 5,
            "NX-L06": 7,
            "NX-L03": 10,
            "NX-M08": 20,
            "NX-M09": 20,
            "NX-M10": 20,
            "NX-M11": 20,
            "NX-M12": 20,
            "NX-M13": 20,
            "NX-M01": 30,
            "NX-M02": 30,
            "NX-M03": 40,
            "NX-M04": 40,
            "NX-M07": 40,
            "NX-M05": 50
        }

        while self.peek() and self.peek()[0] in ("MATHEMATICS", "LOGIC"):
            op = self.peek()[1]
            level = precedence.get(op, -1)
            if level < minimum:
                break

            self.take()
            right = self.expression(level + 1)

            if op == "NX-M01": left = left + right
            elif op == "NX-M02": left = left - right
            elif op == "NX-M03": left = left * right
            elif op == "NX-M04": left = left / right
            elif op == "NX-M05": left = left ** right
            elif op == "NX-M07": left = left % right
            elif op == "NX-M08": left = left == right
            elif op == "NX-M09": left = left != right
            elif op == "NX-M10": left = left > right
            elif op == "NX-M11": left = left < right
            elif op == "NX-M12": left = left >= right
            elif op == "NX-M13": left = left <= right
            elif op == "NX-L03": left = bool(left) and bool(right)
            elif op == "NX-L04": left = bool(left) or bool(right)
            elif op == "NX-L06": left = bool(left) != bool(right)

        return left

    def extract_block(self):
        self.take("PROGRAMMING", "NX-C10")
        start = self.p
        depth = 1

        while self.p < len(self.t):
            t = self.t[self.p]
            if t == ("PROGRAMMING", "NX-C10"):
                depth += 1
            elif t == ("PROGRAMMING", "NX-C11"):
                depth -= 1
                if depth == 0:
                    body = self.t[start:self.p]
                    self.p += 1
                    return body
            self.p += 1

        raise SyntaxError("Blok belum ditutup")

    def execute_body(self):
        while self.peek() is not None:
            self.statement()

    def statement(self, execute=True):
        t = self.peek()

        if t == ("PROGRAMMING", "NX-C03"):
            self.take()
            name = self.take("IDENT")[1]
            self.take("PUNCTUATION", "NX-P04")

            params = []
            if self.peek() != ("PUNCTUATION", "NX-P05"):
                params.append(self.take("IDENT")[1])
                while self.peek() == ("PUNCTUATION", "NX-P10"):
                    self.take()
                    params.append(self.take("IDENT")[1])

            self.take("PUNCTUATION", "NX-P05")
            body = self.extract_block()

            if len(params) != len(set(params)):
                raise SyntaxError("Nama parameter tidak boleh duplikat")

            if execute:
                self.functions[name] = (params, body)

        elif t == ("PROGRAMMING", "NX-C05"):
            self.take()
            value = self.expression()
            self.take("PUNCTUATION", "NX-P01")
            if execute:
                raise FunctionReturn(value)

        elif t == ("PROGRAMMING", "NX-C01"):
            self.take()
            name = self.take("IDENT")[1]
            self.take("MATHEMATICS", "NX-M08")

            value = self.expression()

            self.take("PUNCTUATION", "NX-P01")
            if execute:
                self.env[name] = value

        elif t == ("PROGRAMMING", "NX-C12"):
            self.take()
            name = self.take("IDENT")[1]
            self.take("MATHEMATICS", "NX-M08")
            self.take("PUNCTUATION", "NX-P04")
            values = []

            if self.peek() != ("PUNCTUATION", "NX-P05"):
                values.append(self.expression())
                while self.peek() == ("PUNCTUATION", "NX-P10"):
                    self.take()
                    values.append(self.expression())

            self.take("PUNCTUATION", "NX-P05")
            self.take("PUNCTUATION", "NX-P01")

            if execute:
                self.env[name] = values

        elif t == ("PROGRAMMING", "NX-C13"):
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
                raise TypeError(f"Daftar tidak ditemukan: {name}")

            self.take("PUNCTUATION", "NX-P04")
            index = self.expression()
            self.take("PUNCTUATION", "NX-P05")
            self.take("MATHEMATICS", "NX-M08")
            value = self.expression()
            self.take("PUNCTUATION", "NX-P01")

            if execute:
                self.env[name][index] = value

        elif t == ("PROGRAMMING", "NX-C27"):
            self.take()
            value = self.expression()
            self.take("PUNCTUATION", "NX-P01")
            if execute:
                print(value)

        elif t == ("PROGRAMMING", "NX-C07"):
            self.take()
            self.take("PUNCTUATION", "NX-P01")
            if execute:
                raise LoopBreak()

        elif t == ("PROGRAMMING", "NX-C06"):
            self.take()
            condition_start = self.p
            self.expression()
            condition_tokens = self.t[condition_start:self.p]
            body = self.extract_block()

            if execute:
                while True:
                    checker = Parser(
                        condition_tokens,
                        env=self.env,
                        functions=self.functions
                    )
                    condition = checker.expression()
                    if checker.peek() is not None:
                        raise SyntaxError("Ekspresi kondisi LOOP tidak valid")
                    if not condition:
                        break

                    worker = Parser(
                        body,
                        env=self.env,
                        functions=self.functions
                    )
                    try:
                        worker.execute_body()
                    except LoopBreak:
                        break

        elif t == ("LOGIC", "NX-L13"):
            self.take()
            condition = self.expression()
            body = self.extract_block()

            if execute and condition:
                Parser(body, env=self.env, functions=self.functions).execute_body()

            if self.peek() == ("LOGIC", "NX-L14"):
                self.take()
                alternative = self.extract_block()
                if execute and not condition:
                    Parser(
                        alternative,
                        env=self.env,
                        functions=self.functions
                    ).execute_body()

        else:
            raise SyntaxError(f"Instruksi belum didukung: {t}")

    def run(self):
        self.take("CONTROL", "NX-E01")
        while self.peek() != ("CONTROL", "NX-E02"):
            if self.peek() is None:
                raise SyntaxError("Program belum memiliki akhir")
            self.statement()
        self.take("CONTROL", "NX-E02")
        if self.peek() is not None:
            raise SyntaxError("Ada karakter setelah akhir program")

def run(source):
    Parser(lex(source)).run()

def main():
    if len(sys.argv) != 2:
        print("Gunakan: python src/nexara_native.py file.nx")
        raise SystemExit(2)
    run(Path(sys.argv[1]).read_text(encoding="utf-8"))

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""NEXARA reference interpreter (draft 0.1.0).
This is a real prototype for a small, explicitly documented subset of NEXARA.
It consumes project-local Private Use Area glyphs mapped in nexara_manifest.json.
"""
from __future__ import annotations
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "nexara_manifest.json").read_text(encoding="utf-8"))
BY_ID = {x["id"]: x for x in MANIFEST["characters"]}
BY_CHAR = {chr(int(x["codepoint"][2:], 16)): x for x in MANIFEST["characters"]}

def lex(source: str):
    """Split NEXARA source into known glyph tokens, quoted strings, numbers and names."""
    tokens, i = [], 0
    glyphs = sorted(BY_CHAR, key=len, reverse=True)
    while i < len(source):
        c = source[i]
        if c.isspace():
            i += 1; continue
        if c in ('"', "'"):
            quote=c; i+=1; buf=[]
            while i < len(source) and source[i] != quote:
                if source[i] == "\\" and i+1 < len(source):
                    i+=1
                buf.append(source[i]); i+=1
            if i >= len(source):
                raise SyntaxError("Unterminated string literal")
            i+=1; tokens.append(("STRING","".join(buf))); continue
        if c.isdigit():
            j=i+1
            while j<len(source) and (source[j].isdigit() or source[j]=="."): j+=1
            tokens.append(("NUMBER",source[i:j])); i=j; continue
        if c.isalpha() or c=="_":
            j=i+1
            while j<len(source) and (source[j].isalnum() or source[j]=="_"): j+=1
            tokens.append(("IDENT",source[i:j])); i=j; continue
        if c in BY_CHAR:
            tokens.append(("GLYPH",BY_CHAR[c]["id"])); i+=1; continue
        raise SyntaxError(f"Unknown character at offset {i}: {c!r}")
    return tokens

def run(source: str):
    ts=lex(source); pos=0; env={}
    def peek(): return ts[pos] if pos<len(ts) else None
    def take(kind=None, value=None):
        nonlocal pos
        t=peek()
        if t is None: raise SyntaxError("Unexpected end of source")
        if kind and t[0]!=kind: raise SyntaxError(f"Expected {kind}, got {t}")
        if value and t[1]!=value: raise SyntaxError(f"Expected {value}, got {t}")
        pos+=1; return t
    def glyph(gid):
        t=take("GLYPH")
        if t[1]!=gid: raise SyntaxError(f"Expected {gid}, got {t[1]}")
    def expression():
        t=peek()
        if t is None: raise SyntaxError("Expected expression")
        if t[0]=="STRING": return take()[1]
        if t[0]=="NUMBER":
            raw=take()[1]
            return float(raw) if "." in raw else int(raw)
        if t[0]=="IDENT":
            name=take()[1]
            if name not in env: raise NameError(f"Undefined variable: {name}")
            return env[name]
        raise SyntaxError(f"Unsupported expression: {t}")
    # Grammar:
    # START [OUTPUT QUOTE string QUOTE END_STMT]* END
    # START [DECLARE IDENT EQUAL expression END_STMT]*
    # Output glyph NX-C27; declaration NX-C01; assignment/equality NX-M08.
    # Quote NX-P08; statement end NX-P01.
    if not ts: return
    glyph("NX-E01")
    while pos<len(ts):
        t=peek()
        if t==("GLYPH","NX-E02"):
            take(); break
        if t==("GLYPH","NX-C27"):
            take()
            value=expression()
            glyph("NX-P01")
            print(value)
        elif t==("GLYPH","NX-C01"):
            take()
            name=take("IDENT")[1]
            glyph("NX-M08")
            env[name]=expression()
            glyph("NX-P01")
        else:
            raise SyntaxError(f"Unsupported statement at token {pos}: {t}")
    if pos != len(ts):
        raise SyntaxError("Unexpected tokens after program end")

def main():
    if len(sys.argv)!=2:
        print("Usage: python nexara.py path/to/program.nx"); raise SystemExit(2)
    path=pathlib.Path(sys.argv[1])
    run(path.read_text(encoding="utf-8"))

if __name__=="__main__":
    main()

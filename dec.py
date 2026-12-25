#!/usr/bin/env python3
"""Decompile a function via zword to a text file and print it (or grep lines)."""
import subprocess, sys, os, re

H = r"C:\Users\Diego\Documents\bigfootfix"
ZW = os.path.join(H, "zword", "zword.exe")
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"

def decompile(addr, outname=None):
    if isinstance(addr, str):
        addr = int(addr, 16)
    p = subprocess.run([ZW, "decompile", EXE, hex(addr), "--text"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    txt = p.stdout + ("\n" + p.stderr if p.stderr.strip() else "")
    if outname:
        out = os.path.join(H, outname)
        with open(out, "w", encoding="utf-8") as f:
            f.write(txt)
    return txt

if __name__ == "__main__":
    addr = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    txt = decompile(addr, out)
    print(f"chars: {len(txt)} lines: {txt.count(chr(10))}")
    if len(sys.argv) > 3:
        pat = sys.argv[3]
        for i, line in enumerate(txt.splitlines(), 1):
            if re.search(pat, line):
                print(f"{i}: {line.strip()}")
    elif len(sys.argv) <= 2:
        print(txt[:4000])

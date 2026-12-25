"""List all g_14... references in a decompile file with resolved wide strings."""
import re, sys, os
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
from zstr import wstr_at_zword

def scan(path):
    txt = open(path, encoding='utf-8', errors='replace').read()
    lines = txt.splitlines()
    seen = {}
    for ln, line in enumerate(lines, 1):
        for m in re.finditer(r'g_([0-9a-fA-F]+)', line):
            z = int(m.group(1), 16)
            if z < 0x140000000:
                z += 0x140000000
            key = (z, ln)
            if key in seen:
                continue
            seen[key] = True
            s = wstr_at_zword(z)
            # only print if looks like a readable short string (keys) or all
            printable = sum(1 for c in s if 32 <= ord(c) < 127)
            if printable >= len(s) - 1 and 2 <= len(s) <= 60:
                print(f"{ln:4d}: 0x{z:X} {s!r}")
            elif len(sys.argv) > 2 and sys.argv[2] == 'all':
                print(f"{ln:4d}: 0x{z:X} {s[:40]!r}")

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    scan(sys.argv[1])

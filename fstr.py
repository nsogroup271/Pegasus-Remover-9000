import sys, struct

EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
BASE = 0x140000000
d = open(EXE, 'rb').read()

def at(rva, n=64):
    off = rva - BASE
    return d[off:off+n]

def wstr(rva, maxlen=120):
    raw = at(rva, maxlen*2)
    out = []
    for i in range(0, len(raw), 2):
        ch = raw[i] | (raw[i+1] << 8)
        if ch == 0:
            break
        out.append(chr(ch) if 32 <= ch < 0x10000 else '.')
    return ''.join(out)

def guess(rva):
    raw = at(rva, 16)
    # raw UTF-16 literal?
    txt = wstr(rva)
    if len(txt) >= 1 and all(32 <= ord(c) < 126 for c in txt):
        print(f"0x{rva:X}: literal? {txt!r}")
        return
    # FString struct: ptr(q), len(i), cap(i)
    ptr, ln, cap = struct.unpack('<Qii', raw)
    print(f"0x{rva:X}: u64=0x{ptr:X} i32a={ln} i32b={cap}")
    if BASE <= ptr < BASE + len(d) and 0 < ln < 200:
        print(f"   -> FString @0x{ptr:X}: {wstr(ptr, ln+2)!r}")
    else:
        b = at(rva, 24)
        print("   hex:", b.hex(' '))

for a in sys.argv[1:]:
    guess(int(a, 16))

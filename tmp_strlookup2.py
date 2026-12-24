EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
DATA = open(EXE, "rb").read()
def dump(va, n=64):
    off = va - 0x140000E00
    print(hex(va), "off", hex(off))
    print("  raw:", DATA[off:off+n])
    # try utf16 until null
    out=[]
    for i in range(n):
        ch = DATA[off+2*i] | (DATA[off+2*i+1]<<8)
        if ch == 0 or off+2*i+1 >= len(DATA): break
        out.append(ch)
    print("  u16:", repr("".join(chr(c) if 32 <= c < 127 else f"\\u{c:04x}" for c in out)))
for va in [0x149c898c8, 0x149c898e8, 0x149c89910, 0x149c89930, 0x149c89990]:
    dump(va)

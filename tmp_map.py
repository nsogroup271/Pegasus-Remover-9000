import re
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
DATA = open(EXE, "rb").read()
def s(va):
    off = va - 0x140000E00
    if off < 0 or off >= len(DATA): return None
    raw = DATA[off:off+120]
    out=[]
    for i in range(60):
        ch = raw[2*i] | (raw[2*i+1]<<8)
        if ch == 0: break
        if ch < 32 or ch > 126: return None
        out.append(chr(ch))
    return "".join(out) or None
txt = open(r"C:\Users\Diego\Documents\bigfootfix\dec_1466CB77F_ann.txt", encoding="utf-8", errors="replace").read()
vas = sorted(set(int(m,16) for m in re.findall(r"g_(149c8[0-9a-f]{4})", txt)))
for va in vas:
    print(hex(va), "->", repr(s(va)))

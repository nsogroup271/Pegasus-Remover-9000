import sys
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
DATA = open(EXE, "rb").read()
def s(va):
    off = va - 0x140000E00
    if off < 0 or off >= len(DATA): return "<out of range>"
    # utf16
    out=[]
    for i in range(200):
        if off+2*i+1 >= len(DATA): break
        ch = DATA[off+2*i] | (DATA[off+2*i+1]<<8)
        if ch == 0: break
        if ch < 32 or ch > 126: break
        out.append(chr(ch))
    u="".join(out)
    if u: return "utf16:"+u
    raw = DATA[off:off+200]
    e = raw.find(b"\x00")
    return "ascii:"+raw[:e].decode("ascii","replace")
for va in [0x149c73c68,0x149c89990,0x149c89910,0x149c898c8,0x149c89930,0x149c899c0]:
    print(hex(va), "->", s(va))

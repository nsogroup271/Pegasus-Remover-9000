import re
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE,"rb").read()
DELTA = 0x140000E00
def wstr(off, maxlen=140):
    out=[]
    for i in range(maxlen):
        ch = d[off+2*i] | (d[off+2*i+1]<<8)
        if ch == 0: break
        if ch < 32 or ch > 0x7e: return None
        out.append(chr(ch))
    return "".join(out) if len(out) >= 2 else None
va0, va1 = 0x149c82000, 0x149c84a00
i = va0 - DELTA
while i < va1 - DELTA:
    s = wstr(i)
    if s:
        print(hex(DELTA + i), repr(s))
        i += (len(s)+1)*2
    else:
        i += 2

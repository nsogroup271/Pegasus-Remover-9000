import re
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE,"rb").read()
def wstr(off, maxlen=160):
    out=[]
    for i in range(maxlen):
        ch = d[off+2*i] | (d[off+2*i+1]<<8)
        if ch == 0: break
        if ch < 32 or ch > 0x7e: return None
        out.append(chr(ch))
    return "".join(out) if len(out) >= 3 else None
start, end = 0x9c83b00, 0x9c84900
i = start
res=[]
while i < end:
    s = wstr(i)
    if s:
        res.append((0x140000E00 + i, s))
        i += (len(s)+1)*2
    else:
        i += 2
for va, s in res:
    print(hex(va), repr(s))

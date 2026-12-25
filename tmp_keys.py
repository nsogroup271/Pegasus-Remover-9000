EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
DATA = open(EXE, "rb").read()
def s(va):
    off = va - 0x140000E00
    raw = DATA[off:off+80]
    out=[]
    for i in range(40):
        ch = raw[2*i] | (raw[2*i+1]<<8)
        if ch == 0: break
        out.append(chr(ch))
    return "".join(out)
for va in [0x149c7dab8,0x149c8a7b0,0x149c8a7c8,0x149c8a7e8,0x149c755f8,0x149c8a810]:
    print(hex(va), repr(s(va)))

import struct
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE,"rb").read()
def text_at(va, hdr=0x18):
    off = va - 0x140000E00 + hdr
    out=[]
    for i in range(120):
        ch = d[off+2*i] | (d[off+2*i+1]<<8)
        if ch == 0: break
        out.append(chr(ch))
    return "".join(out)
for va in (0x149c7eb18, 0x149c7eb70, 0x149c7ec20, 0x149c7e860, 0x149c7e7d0, 0x149c7ece0, 0x149c7ed00, 0x149c7eda8, 0x149c7edc0, 0x149c7bca0, 0x149c7c1c8, 0x149c87810):
    try:
        print(hex(va), repr(text_at(va)))
    except Exception as e:
        print(hex(va), "err", e)

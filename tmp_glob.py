import struct
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE,"rb").read()
pe = struct.unpack_from("<I", d, 0x3c)[0]
nsec = struct.unpack_from("<H", d, pe+6)[0]
opt = struct.unpack_from("<H", d, pe+20)[0]
sec = pe+24+opt
secs=[]
for i in range(nsec):
    o = sec+i*40
    name = d[o:o+8].rstrip(b"\0").decode()
    vsize, va, rsize, roff = struct.unpack_from("<IIII", d, o+8)
    secs.append((name, va, vsize, roff, rsize))
def rva2off(rva):
    for name, va, vsize, roff, rsize in secs:
        if va <= rva < va + max(vsize, rsize):
            return roff + (rva - va), name
    return None, None
for rva in (0xb454a10, 0xb454a18, 0xb454a20, 0xb454a28):
    off, name = rva2off(rva)
    raw = d[off:off+16] if off else b""
    print(hex(rva), name, hex(off) if off else None, raw.hex(), raw)

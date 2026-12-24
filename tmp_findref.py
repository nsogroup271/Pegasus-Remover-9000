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
def sec_of(rva):
    for s in secs:
        if s[1] <= rva < s[1]+max(s[2],s[3]): return s
    return None
text = sec_of(0x1000)
name, va, vsize, roff, rsize = text
base = 0x140000000 + va
data = d[roff:roff+min(vsize, rsize)]
targets = {0x149c7eb18, 0x149c7eb30}
# records are 16-byte aligned structs; also check records around (the FString record might start at 0x149c7eb20 etc.)
# scan for disp32 whose computed address hits 0x149c7e000-0x149c7f000 range
hits = {}
for i in range(len(data)-4):
    disp = struct.unpack_from("<i", data, i)[0]
    tgt = base + i + 4 + disp
    if 0x149c7eb00 <= tgt <= 0x149c7eb60:
        hits.setdefault(tgt, []).append(0x140000000+va+i)
for t, locs in sorted(hits.items()):
    print(hex(t), [hex(x) for x in locs[:6]])

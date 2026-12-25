import struct, sys

EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE, 'rb').read()

pe = struct.unpack_from('<I', d, 0x3C)[0]
nsec = struct.unpack_from('<H', d, pe + 6)[0]
opt_size = struct.unpack_from('<H', d, pe + 20)[0]
opt = pe + 24
sec_off = opt + opt_size
secs = []
for i in range(nsec):
    o = sec_off + i * 40
    name = d[o:o+8].rstrip(b'\0').decode('ascii', 'replace')
    vsize, vaddr, rsize, raddr = struct.unpack_from('<IIII', d, o + 8)
    secs.append((name, vaddr, vsize, raddr, rsize))

def rva2off(rva):
    for name, va, vs, ra, rs in secs:
        if va <= rva < va + max(vs, rs):
            return ra + (rva - va)
    raise ValueError(f"rva 0x{rva:X} not in any section")

def wstr(rva, maxlen=200):
    off = rva2off(rva)
    out = []
    for _ in range(maxlen):
        ch = d[off] | (d[off + 1] << 8)
        if ch == 0:
            break
        out.append(chr(ch) if 32 <= ch < 0x10000 else '.')
        off += 2
    return ''.join(out)

if __name__ == '__main__':
    if '--sections' in sys.argv:
        for s in secs:
            print(f"{s[0]:10s} va=0x{s[1]:X} vs=0x{s[2]:X} raw=0x{s[3]:X} rs=0x{s[4]:X}")
    for a in sys.argv[1:]:
        if a.startswith('0x'):
            rva = int(a, 16)
            off = rva2off(rva)
            txt = wstr(rva)
            print(f"0x{rva:X} -> file 0x{off:X}: {txt!r}")

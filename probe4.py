import struct, sys
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref
d = xref.d

def wstr_near(off):
    s = off
    while s >= 2 and d[s - 2] != 0 and 32 <= d[s - 2] < 127 and d[s - 1] == 0:
        s -= 2
    e = off
    while e + 1 < len(d) and (d[e] != 0 or d[e + 1] != 0):
        e += 2
    try:
        return d[s:e].decode('utf-16-le', 'replace')
    except Exception:
        return '?'

for fo in [int(a, 16) for a in sys.argv[1:]]:
    print(hex(fo), 'full:', repr(wstr_near(fo)))
    z = 0x140000E00 + fo
    pat = struct.pack('<Q', z)
    hits = []
    i = 0
    while True:
        k = d.find(pat, i)
        if k < 0:
            break
        hits.append(k)
        i = k + 1
    print('   ptr hits:', [hex(x) for x in hits[:10]])
    for p in hits[:4]:
        q1 = struct.unpack_from('<Q', d, p + 8)[0]
        q2 = struct.unpack_from('<Q', d, p + 16)[0]
        print(f'      @0x{p:X} +8=0x{q1:X} +16=0x{q2:X}')

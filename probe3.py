import sys, struct
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref
d = xref.d

def raw_find(val, size=8):
    pat = struct.pack('<Q' if size == 8 else '<I', val)
    out = []
    i = 0
    while True:
        k = d.find(pat, i)
        if k < 0:
            break
        out.append(k)
        i = k + 1
    return out

for label, rva in [('accessToken', 0x9C73E90), ('descriptor', 0x9C76338), ('inv_fmt', 0x149C76350)]:
    z = rva if rva >= 0x140000000 else 0x140000000 + rva
    hits = raw_find(z, 8)
    text_hits = [h for h in hits if 0x600 <= h < 0x851F200]
    print(label, hex(z), 'total qword matches', len(hits), 'in .text', [hex(h) for h in text_hits[:8]], 'sample', [hex(h) for h in hits[:8]])
    # also 32-bit rva
    r = z - 0x140000000
    hits4 = raw_find(r, 4)
    t4 = [h for h in hits4 if 0x600 <= h < 0x851F200]
    print('   32-bit rva matches in .text:', [hex(h) for h in t4[:8]], 'total', len(hits4))

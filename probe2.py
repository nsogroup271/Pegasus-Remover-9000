import sys, struct
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref
d = xref.d

def xrefs_labeled(rva, label=''):
    res = xref.find_xrefs([rva])
    hits = res.get(rva, [])
    print(f'== {label} RVA 0x{rva:X} zword 0x{0x140000000+rva:X}: {len(hits)} xrefs')
    for i in hits:
        end_rva = i + 4 - xref._IDX[1] + xref._IDX[0]
        insn = end_rva - 4
        fr = xref.func_of(insn)
        if fr:
            print(f'   func 0x{0x140000000+fr[0]:X}-0x{0x140000000+fr[1]:X} (off +0x{insn-fr[0]:X}) insn_rva 0x{insn:X}')
        else:
            print(f'   insn_rva 0x{insn:X} (no func)')

# known: accessToken literal
xrefs_labeled(0x9c73090 + 0xE00, 'accessToken')
# qword pointers to descriptor 0x9C76338
for val in [0x140000000 + 0x9C76338, 0x140000000 + 0x9C76350]:
    pat = struct.pack('<Q', val)
    out = []
    i = 0
    while True:
        k = d.find(pat, i)
        if k < 0:
            break
        out.append(k)
        i = k + 1
    print(f'qword ptrs to 0x{val:X}:', [hex(x) for x in out[:10]])

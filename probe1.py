import sys, struct
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref
d = xref.d
base = 0x9c75500
for o in range(base, base + 0xa0, 16):
    chunk = d[o:o+16]
    txt = ''.join(chr(c) if 32 <= c < 127 else '.' for c in chunk)
    print(f'{o:X}: {chunk.hex(" ")}  {txt}')
for o in range(base, base + 0xa0, 8):
    q = struct.unpack_from('<Q', d, o)[0]
    print(f'  qword@file 0x{o:X} (rva 0x{o+0xE00:X}) = 0x{q:X}')
target_rva = 0x9c75538 + 0xE00
res = xref.find_xrefs([target_rva])
hits = res.get(target_rva, [])
print('xrefs to ptr slot:', len(hits))
for i in hits:
    end_rva = i + 4 - xref._IDX[1] + xref._IDX[0]
    insn = end_rva - 4
    fr = xref.func_of(insn)
    print('   ', hex(0x140000000 + fr[0]) if fr else None, 'off', hex(insn - fr[0]) if fr else '')

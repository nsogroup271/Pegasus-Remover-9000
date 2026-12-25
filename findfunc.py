"""Given zword-style addresses (0x140000000 + RVA) or file offsets prefixed with 'f:', list code functions referencing them."""
import sys
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref

def zword_addr(a):
    a = int(a, 16) if isinstance(a, str) else a
    if a >= 0x140000000:
        return a
    return a + 0x140000000

def report(targets):
    # targets: list of (label, zword_addr)
    want = {}
    for label, z in targets:
        want[z - 0x140000000] = label
    res = xref.find_xrefs(list(want.keys()))
    for rva, label in want.items():
        hits = res.get(rva, [])
        print(f'== {label} zword 0x{0x140000000+rva:X} : {len(hits)} xrefs')
        seen = set()
        for i in hits:
            end_rva = xref._IDX[0] + i + 4
            insn = end_rva - 4
            fr = xref.func_of(insn)
            if fr:
                f = 0x140000000 + fr[0]
                print(f'   func 0x{f:X}-0x{0x140000000+fr[1]:X} (hit +0x{insn-fr[0]:X})')
            else:
                print(f'   insn 0x{0x140000000+insn:X} (no func)')

if __name__ == '__main__':
    ts = []
    for a in sys.argv[1:]:
        ts.append((a, zword_addr(a)))
    report(ts)

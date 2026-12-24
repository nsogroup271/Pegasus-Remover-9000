import sys, struct
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

d = xref.d

def sec(name):
    for s in xref.secs:
        if s[0] == name:
            return s
    raise KeyError(name)

def rva2off(rva):
    for name, va, vs, ra, rs in xref.secs:
        if va <= rva < va + max(vs, rs):
            return ra + (rva - va)
    raise ValueError(hex(rva))

def disas(func_rva, size=0x180, show=40):
    off = rva2off(func_rva)
    code = d[off:off + size]
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    n = 0
    for ins in md.disasm(code, 0x140000000 + func_rva):
        n += 1
        print(f"0x{ins.address:X}  {ins.mnemonic:8s} {ins.op_str}")
        if n >= show:
            break

if __name__ == "__main__":
    fr = int(sys.argv[1], 16)
    if fr >= 0x140000000:
        fr -= 0x140000000
    size = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x180
    show = int(sys.argv[3]) if len(sys.argv) > 3 else 60
    disas(fr, size, show)

"""Find RIP-relative xrefs to VAs/RVAs in BIGFOOT-Win64-Shipping.exe and map them to functions via .pdata."""
import bisect, struct, sys
import numpy as np

EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE, "rb").read()

pe = struct.unpack_from("<I", d, 0x3C)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
opt_size = struct.unpack_from("<H", d, pe + 20)[0]
opt = pe + 24
sec_off = opt + opt_size
secs = []
for i in range(nsec):
    o = sec_off + i * 40
    name = d[o:o+8].rstrip(b"\0").decode("ascii", "replace")
    vsize, vaddr, rsize, raddr = struct.unpack_from("<IIII", d, o + 8)
    secs.append((name, vaddr, vsize, raddr, rsize))

def find_sec(name):
    for s in secs:
        if s[0] == name:
            return s
    raise KeyError(name)

def parse_pdata():
    _, va, vs, ra, rs = find_sec(".pdata")
    ents = []
    n = min(vs, rs) // 12
    arr = np.frombuffer(d, dtype=np.uint32, count=n * 3, offset=ra).reshape(-1, 3)
    for b, e, u in arr:
        if b:
            ents.append((int(b), int(e)))
    ents.sort()
    return ents

_PD = None
_STARTS = None
def func_of(rva):
    global _PD, _STARTS
    if _PD is None:
        _PD = parse_pdata()
        _STARTS = [x[0] for x in _PD]
    i = bisect.bisect_right(_STARTS, rva) - 1
    if i >= 0 and _PD[i][0] <= rva < _PD[i][1]:
        return _PD[i]
    return None

def build_text_index():
    _, tva, tvs, tra, trs = find_sec(".text")
    raw = np.frombuffer(d, dtype=np.uint8, count=trs, offset=tra)
    win = np.lib.stride_tricks.as_strided(raw, shape=(trs - 3, 4), strides=(1, 1))
    disp = win.copy().view("<i4").reshape(-1)
    end_rvas = (np.arange(trs - 3, dtype=np.int64) + 4 + tva)
    targets = end_rvas + disp.astype(np.int64)
    return tva, tra, targets

_IDX = None
def find_xrefs(target_rvas):
    global _IDX
    if _IDX is None:
        _IDX = build_text_index()
    tva, tra, targets = _IDX
    tset = np.array(sorted(set(target_rvas)), dtype=np.int64)
    mask = np.isin(targets, tset)
    idxs = np.nonzero(mask)[0]
    out = {}
    for i in idxs:
        t = int(targets[i])
        out.setdefault(t, []).append(int(i))
    return out

def norm(a):
    a = int(a, 16) if isinstance(a, str) else a
    if a >= 0x140000000:
        return a - 0x140000000
    return a

if __name__ == "__main__":
    want = [norm(a) for a in sys.argv[1:]]
    res = find_xrefs(want)
    for w in want:
        hits = res.get(w, [])
        print(f"== target RVA 0x{w:X} (zword 0x{0x140000000+w:X}) : {len(hits)} rip xrefs")
        for i in hits:
            # i = index within .text; end rva = tva + i + 4
            end_rva = _IDX[0] + i + 4
            insn_rva = end_rva - 4
            # approximate instruction start: look back up to 8 bytes for the opcode? just report disp position
            fr = func_of(insn_rva)
            if fr:
                print(f"   disp_rva 0x{insn_rva:X}  func 0x{0x140000000+fr[0]:X} - 0x{0x140000000+fr[1]:X}  (off +0x{insn_rva-fr[0]:X})")
            else:
                print(f"   disp_rva 0x{insn_rva:X}  (no pdata function)")

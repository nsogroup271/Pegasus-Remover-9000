"""Find direct call (E8 rel32) / jmp (E9 rel32) sites to RVAs in BIGFOOT exe."""
import sys
import numpy as np
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref

d = xref.d
_CALLS = None

def build_call_index():
    global _CALLS
    _, tva, tvs, tra, trs = xref.find_sec(".text")
    raw = np.frombuffer(d, dtype=np.uint8, count=trs - 4, offset=tra)
    # candidate positions where byte is E8
    idx = np.nonzero(raw == 0xE8)[0]
    idx = idx[idx + 4 < len(raw)]
    win = np.lib.stride_tricks.as_strided(raw[1:], shape=(len(raw) - 4, 4), strides=(1, 1))
    disp = win[idx].copy().view('<i4').reshape(-1)
    # end of instruction rva = tva + idx + 5
    targets = tva + idx.astype(np.int64) + 5 + disp.astype(np.int64)
    order = np.argsort(targets)
    _CALLS = (targets[order], idx[order], tva)
    return _CALLS

def callers(target_rva):
    if _CALLS is None:
        build_call_index()
    targets, idx, tva = _CALLS
    lo = np.searchsorted(targets, target_rva, side='left')
    hi = np.searchsorted(targets, target_rva, side='right')
    out = []
    for k in range(lo, hi):
        call_rva = int(tva + idx[k])
        fr = xref.func_of(call_rva)
        out.append((call_rva, fr))
    return out

if __name__ == '__main__':
    for a in sys.argv[1:]:
        rva = int(a, 16)
        if rva >= 0x140000000:
            rva -= 0x140000000
        print(f'== callers of zword 0x{0x140000000+rva:X}:')
        seen = set()
        for call_rva, fr in callers(rva):
            if fr:
                f = 0x140000000 + fr[0]
                print(f'   call@0x{0x140000000+call_rva:X} in func 0x{f:X}-0x{0x140000000+fr[1]:X} (off +0x{call_rva-fr[0]:X})')
                seen.add(f)
            else:
                print(f'   call@0x{0x140000000+call_rva:X} (no enclosing pdata func)')

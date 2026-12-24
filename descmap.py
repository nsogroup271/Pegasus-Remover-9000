"""Map a log format string file offset to its log-site descriptor and referencing code functions."""
import sys, struct
sys.path.insert(0, r'C:\Users\Diego\Documents\bigfootfix')
import xref, findfunc

d = xref.d

def zword_of_file(off):
    # .rdata: file -> zword (0x140000000 + rva), delta 0xE00
    return 0x140000E00 + off

def find_ptr(val, lo=0x851F200, hi=0xAD52400):
    pat = struct.pack('<Q', val)
    out = []
    i = lo
    while True:
        k = d.find(pat, i, hi)
        if k < 0:
            break
        out.append(k)
        i = k + 1
    return out

def wstr_at(off, maxlen=120):
    out = []
    for i in range(maxlen):
        ch = d[off + 2*i] | (d[off + 2*i + 1] << 8)
        if ch == 0:
            break
        out.append(chr(ch))
    return ''.join(out)

def map_string(str_off):
    z = zword_of_file(str_off)
    ptrs = find_ptr(z)
    print(f'string @file 0x{str_off:X} zword 0x{z:X}: {len(ptrs)} qword ptrs {[hex(p) for p in ptrs[:6]]}')
    for p in ptrs[:6]:
        # treat p as descriptor start, check surrounding
        q1 = struct.unpack_from('<Q', d, p + 8)[0] if p + 16 <= len(d) else 0
        q2 = struct.unpack_from('<Q', d, p + 16)[0] if p + 24 <= len(d) else 0
        print(f'   desc@file 0x{p:X} (+8=0x{q1:X} +16=0x{q2:X})')
        desc_z = zword_of_file(p)
        findfunc.report([(f'desc 0x{desc_z:X}', desc_z)])
        # if q1 is a source path, print it
        if 0x140000000 <= q1 < 0x150000000:
            o = q1 - 0x140000000 - 0xE00
            if 0 <= o < len(d) - 4:
                raw = d[o:o+120]
                try:
                    s = raw.split(b'\0')[0].decode('ascii')
                    if all(32 <= ord(c) < 127 for c in s):
                        print(f'      +8 path: {s[:100]}  line={q2}')
                except Exception:
                    pass

if __name__ == '__main__':
    for a in sys.argv[1:]:
        map_string(int(a, 16))

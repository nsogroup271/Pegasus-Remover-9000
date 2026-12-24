import sys, re

EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE, "rb").read()

def dump_strings(data, base_off):
    out = []
    # UTF-16LE printable runs
    i = 0
    n = len(data)
    while i + 1 < n:
        j = i
        chars = []
        while j + 1 < n:
            lo, hi = data[j], data[j + 1]
            if hi == 0 and 32 <= lo < 127:
                chars.append(chr(lo)); j += 2
            else:
                break
        if len(chars) >= 3:
            out.append((base_off + i, 'u16', ''.join(chars)))
            i = j
        else:
            i += 2
    # ASCII runs
    for m in re.finditer(rb'[\x20-\x7e]{5,}', data):
        out.append((base_off + m.start(), 'asc', m.group().decode('ascii')))
    out.sort(key=lambda x: x[0])
    return out

def find16(text):
    pat = text.encode('utf-16-le')
    hits = []
    i = 0
    while True:
        k = d.find(pat, i)
        if k < 0:
            break
        hits.append(k)
        i = k + 1
    return hits

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'find':
        for q in sys.argv[2:]:
            hits = find16(q)
            print(f"== {q!r}: {[hex(h) for h in hits]}")
            for h in hits[:1]:
                # find enclosing string start
                s = h
                while s >= 2 and 32 <= d[s - 2] < 127 and d[s - 1] == 0:
                    s -= 2
                e = h
                while e + 1 < len(d) and 32 <= d[e] < 127 and d[e + 1] == 0:
                    e += 2
                print("   full:", d[s:e].decode('utf-16-le'))
    elif mode == 'dump':
        off = int(sys.argv[2], 16)
        before = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x400
        after = int(sys.argv[4], 16) if len(sys.argv) > 4 else 0x1000
        start = max(0, off - before)
        for o, enc, s in dump_strings(d[start:off + after], start):
            if len(s) > 160:
                s = s[:160] + '...'
            print(f"0x{o:X} {enc}: {s!r}")

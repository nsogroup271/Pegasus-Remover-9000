import sys, re

EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
BASE_DELTA = 0x140000000  # RVA - file_offset for this image

def strings_in(data, minlen=3):
    out = []
    # UTF-16LE runs
    i = 0
    n = len(data)
    while i + 1 < n:
        # try decode a run of printable UTF-16LE
        start = i
        chars = []
        while i + 1 < n:
            lo, hi = data[i], data[i+1]
            if hi == 0 and 32 <= lo < 127:
                chars.append(chr(lo))
                i += 2
            elif hi == 0 and lo == 0:
                break
            else:
                break
        if len(chars) >= minlen:
            out.append(('u16', start, ''.join(chars)))
        i = max(i + 1, start + 1)
    # ASCII runs
    for m in re.finditer(rb'[\x20-\x7e]{4,}', data):
        out.append(('asc', m.start(), m.group().decode('ascii')))
    return out

def dump(rva, before=0x800, after=0x3000, label=''):
    off = rva - BASE_DELTA
    start = max(0, off - before)
    with open(EXE, 'rb') as f:
        f.seek(start)
        data = f.read(after + before)
    print(f"===== {label} RVA 0x{rva:X} file 0x{off:X} =====")
    for enc, pos, s in strings_in(data):
        if len(s) > 300:
            s = s[:300] + '...'
        print(f"[0x{start+pos:X}] {enc}: {s!r}")

if __name__ == '__main__':
    for arg in sys.argv[1:]:
        if arg.startswith('0x'):
            dump(int(arg, 16), label=arg)

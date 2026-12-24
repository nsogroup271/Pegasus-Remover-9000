import sys
EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE, "rb").read()

def wstr_at_zword(z, maxlen=80):
    off = z - 0x140000E00
    if off < 0 or off >= len(d) - 2:
        return "<bad>"
    out = []
    for i in range(maxlen):
        ch = d[off + 2 * i] | (d[off + 2 * i + 1] << 8)
        if ch == 0:
            break
        out.append(chr(ch) if 32 <= ch < 0x10000 else "?")
    return "".join(out)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    for a in sys.argv[1:]:
        z = int(a, 16)
        s = wstr_at_zword(z)
        print(f"{a} -> {ascii(s)}")

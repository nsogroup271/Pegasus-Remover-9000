import ctypes, ctypes.wintypes as wt, struct, subprocess, re
k = ctypes.windll.kernel32; psapi = ctypes.windll.psapi
k.OpenProcess.restype = wt.HANDLE; k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
psapi.EnumProcessModules.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p), wt.DWORD, ctypes.POINTER(wt.DWORD)]
psapi.GetModuleBaseNameW.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.LPWSTR, wt.DWORD]
out = subprocess.check_output(["tasklist","/FI","IMAGENAME eq BIGFOOT-Win64-Shipping.exe","/FO","CSV","/NH"]).decode("mbcs", "replace")
pid = int(re.search(r'BIGFOOT-Win64-Shipping\.exe","(\d+)"', out).group(1))
h = k.OpenProcess(0x10 | 0x400, False, pid)
arr = (ctypes.c_void_p * 1024)(); need = wt.DWORD()
psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
base = None
for i in range(need.value // ctypes.sizeof(ctypes.c_void_p)):
    name = ctypes.create_unicode_buffer(260); psapi.GetModuleBaseNameW(h, arr[i], name, 260)
    if "BIGFOOT" in name.value.upper(): base = arr[i]; break
def rd(addr, n):
    buf = ctypes.create_string_buffer(n); got = ctypes.c_size_t(0)
    ok = k.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got))
    return buf.raw[:got.value] if ok else None
lo, hi = 0xb450000, 0xb460000
mem = rd(base+lo, hi-lo)
print("len", len(mem) if mem else None, "base", hex(base))
hits = 0
for off in range(0, len(mem)-16, 8):
    p, ln, cap = struct.unpack_from("<QII", mem, off)
    if 3 <= ln <= 80 and ln <= cap <= ln+16 and p > 0x10000:
        s = rd(p, ln*2+2)
        if not s: continue
        t = s.decode("utf-16le", "replace")
        if "\0" in t[:ln]: continue
        t = t[:ln]
        if not all(32 <= ord(c) < 127 for c in t): continue
        print(hex(0x140000000 + lo + off), repr(t)); hits += 1
        if hits > 150: break

raw = rd(base+0xb454a10, 16)
print("at a10:", raw.hex() if raw else None)
p, ln, cap = struct.unpack("<QII", raw)
print(hex(p), ln, cap)
print("s:", rd(p, ln*2+2))
raw2 = rd(base+0xb454a20, 16)
print("at a20:", raw2.hex() if raw2 else None)
p2, ln2, cap2 = struct.unpack("<QII", raw2)
print(hex(p2), ln2, cap2)
print("s2:", rd(p2, ln2*2+2))

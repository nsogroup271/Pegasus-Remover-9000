import ctypes, ctypes.wintypes as wt, struct, subprocess, re
k = ctypes.windll.kernel32
psapi = ctypes.windll.psapi
k.OpenProcess.restype = wt.HANDLE
k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
psapi.EnumProcessModules.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p), wt.DWORD, ctypes.POINTER(wt.DWORD)]
psapi.GetModuleBaseNameW.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.LPWSTR, wt.DWORD]
out = subprocess.check_output(["tasklist","/FI","IMAGENAME eq BIGFOOT-Win64-Shipping.exe","/FO","CSV","/NH"]).decode("mbcs", "replace")
pid = int(re.search(r'BIGFOOT-Win64-Shipping\.exe","(\d+)"', out).group(1))
h = k.OpenProcess(0x10 | 0x400, False, pid)
arr = (ctypes.c_void_p * 1024)()
need = wt.DWORD()
psapi.EnumProcessModules(h, arr, ctypes.sizeof(arr), ctypes.byref(need))
base = None
for i in range(need.value // ctypes.sizeof(ctypes.c_void_p)):
    name = ctypes.create_unicode_buffer(260)
    psapi.GetModuleBaseNameW(h, arr[i], name, 260)
    if "BIGFOOT" in name.value.upper():
        base = arr[i]; print("module", name.value, hex(base)); break
def rd(addr, n):
    buf = ctypes.create_string_buffer(n); got = ctypes.c_size_t(0)
    ok = k.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got))
    return buf.raw[:got.value] if ok else None
for rva in (0xb454a10, 0xb454a18, 0xb454a20, 0xb454a28, 0xb454f88, 0xb454fc8):
    raw = rd(base+rva, 16)
    print(hex(rva), raw.hex() if raw else "FAIL")
raw = rd(base+0xb454a10, 8)
if raw:
    p = struct.unpack("<Q", raw)[0]
    ln = struct.unpack("<I", rd(base+0xb454a18,4))[0]
    print("a10 ptr", hex(p), "len", ln)
    s = rd(p, min(200, max(4, ln*2+4)))
    print("a10 str:", s.decode("utf-16le", "replace") if s else None)
raw2 = rd(base+0xb454a28, 8)
if raw2:
    p = struct.unpack("<Q", raw2)[0]
    s = rd(p, 200)
    print("a28 ptr", hex(p), "str:", s.decode("utf-16le", "replace")[:80] if s else None)

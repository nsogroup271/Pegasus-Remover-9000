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
def fstr(rva):
    raw = rd(base + rva, 16)
    if not raw: return None
    p, ln = struct.unpack_from("<Q", raw, 0)[0], struct.unpack_from("<I", raw, 8)[0]
    if ln <= 0 or ln > 200: return ("len", ln, hex(p))
    s = rd(p, ln*2 + 2)
    return s.decode("utf-16le", "replace").rstrip("\0") if s else None
print("=== party subsystem type globals g_14b454a20..ae0 ===")
for rva in range(0xb454a20, 0xb454af0, 0x10):
    print(hex(0x14b454000 + (rva-0xb454000) + 0), fstr(rva))
for name, rva in [("party.source?",0xb454f88),("?",0xb454fc8)]:
    print(name, hex(rva), rd(base+rva, 16).hex() if rd(base+rva,16) else None)
    print("   as fstr:", fstr(rva))

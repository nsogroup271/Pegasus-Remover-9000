import struct

# EOSSDK 2026 (real SDK, not packed): find code xrefs to the two wide log-tag
# strings, then locate the surrounding logging call sites.
p = r"C:\Users\Diego\Documents\bigfootfix\clean-test-quarantine\EOSSDK-Win64-Shipping.dll"
d = open(p, 'rb').read()
e = struct.unpack_from('<I', d, 0x3C)[0]
image_base_lo = 0x180000000  # typical for Epic SDK DLLs; verify from header
opt = e + 24
# PE32+ optional header: ImageBase at opt+24
image_base = struct.unpack_from('<Q', d, opt + 24)[0]
print(f"image base: 0x{image_base:X}")

nsec = struct.unpack_from('<H', d, e + 6)[0]
optsz = struct.unpack_from('<H', d, e + 20)[0]
secs = []
st = e + 24 + optsz
for i in range(nsec):
    off = st + i * 40
    name = d[off:off+8].rstrip(b'\x00').decode('ascii', 'replace')
    vsize, vaddr, rsize, roff = struct.unpack_from('<IIII', d, off + 8)
    secs.append((name, vaddr, vsize, roff, rsize))
    print(f"sec {name:9} VA 0x{vaddr:X} VS 0x{vsize:X} raw 0x{roff:X} RS 0x{rsize:X}")

def rva2off(rva):
    for name, va, vs, ro, rs in secs:
        if va <= rva < va + max(vs, rs):
            return ro + (rva - va)
    return None

strs = {}
for nm in ('ResolveProductUserIdMappingPrivate', 'GetProductUserExternalAccountIdPrivate'):
    w = nm.encode('utf-16-le')
    k = d.find(w)
    strs[nm] = k
    print(f"{nm}: file off 0x{k:X}")

# convert file offset -> RVA -> VA
for nm, off in strs.items():
    for name, va, vs, ro, rs in secs:
        if ro <= off < ro + rs:
            rva = va + (off - ro)
            va_abs = image_base + rva
            print(f"  {nm}: RVA 0x{rva:X} VA 0x{va_abs:X}")
            strs[nm] = va_abs
            break

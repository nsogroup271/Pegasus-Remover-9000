import struct

p = r"C:\Users\Diego\Documents\bigfootfix\clean-test-quarantine\EOSSDK-Win64-Shipping.dll"
d = open(p, 'rb').read()
BASE = 0x180000000

lits = {
    'FConnectClient_Resolve': 'FConnectClient::ResolveProductUserIdMappingPrivate',
    'FAccountUtil_Resolve': 'FAccountUtil::ResolveToIntegratedPlatformAccountId',
}
locs = {}
for nm, s in lits.items():
    w = s.encode('utf-16-le')
    k = d.find(w)
    print(f"{nm}: literal at file 0x{k:X}")
    # literal start includes a length prefix? UE LogLine = wide string; find the true start:
    locs[nm] = k

# file offset -> RVA for .text (raw==rva mapping in .text: raw 0x400 -> VA 0x1000, so RVA = off - 0x400 + 0x1000)
def off2rva(off):
    return off - 0x400 + 0x1000

text_lo, text_hi = 0x1000, 0x1000 + 0xE5041C

for nm, k in locs.items():
    if k < 0:
        continue
    rva = off2rva(k)
    va = BASE + rva
    print(f"{nm}: RVA 0x{rva:X} VA 0x{va:X}")
    hits = 0
    for i in range(text_lo, text_hi - 8):
        disp = struct.unpack_from('<i', d, i)[0]
        end_va = BASE + i + 4
        if end_va + disp == va:
            if (d[i-2] == 0x48 and d[i-1] == 0x8D) or (d[i-2] == 0x4C and d[i-1] == 0x8D):
                print(f"  lea at RVA 0x{i-2:X} (VA 0x{BASE+i-2:X})")
                hits += 1
                if hits >= 6:
                    break
    if hits == 0:
        print("  no lea-form refs")

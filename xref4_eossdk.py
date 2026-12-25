import struct

p = r"C:\Users\Diego\Documents\bigfootfix\clean-test-quarantine\EOSSDK-Win64-Shipping.dll"
d = open(p, 'rb').read()
BASE = 0x180000000

strs = {'ResolveProductUserIdMappingPrivate': 0xF6617A, 'GetProductUserExternalAccountIdPrivate': 0xF74E0A}

for nm, rva in strs.items():
    va = BASE + rva
    print(f"=== {nm}: RVA 0x{rva:X} VA 0x{va:X} ===")
    # 8-byte absolute VA refs anywhere in the file
    q = struct.pack('<Q', va)
    i = 0
    hits = 0
    while True:
        k = d.find(q, i)
        if k < 0: break
        print(f"  ABS VA ref at file 0x{k:X}")
        i = k + 1; hits += 1
    # 4-byte RVA refs anywhere
    r4 = struct.pack('<I', rva)
    i = 0
    while True:
        k = d.find(r4, i)
        if k < 0: break
        print(f"  RVA32 ref at file 0x{k:X}")
        i = k + 1; hits += 1
    # 4-byte VA low-dword refs (rare)
    if hits == 0:
        print("  no pointer refs — the string is referenced by displacement from a nearby base")

import struct

p = r"C:\Users\Diego\Documents\bigfootfix\clean-test-quarantine\EOSSDK-Win64-Shipping.dll"
d = open(p, 'rb').read()
BASE = 0x180000000

# broader scan: ANY disp32 in .text landing anywhere within each literal
lits = {
    'FConnectClient_Resolve': (0xF743A0, 0xF743A0 + 0x200),
    'FAccountUtil_Resolve': (0xF65710, 0xF65710 + 0x240),
}
text_lo, text_hi = 0x1000, 0x1000 + 0xE5041C

for nm, (lo, hi) in lits.items():
    print(f"=== {nm} literal VA 0x{BASE+lo:X}..0x{BASE+hi:X} ===")
    hits = 0
    for i in range(text_lo, text_hi - 4):
        disp = struct.unpack_from('<i', d, i)[0]
        end_va = BASE + i + 4
        tgt = end_va + disp
        if lo <= tgt < hi:
            print(f"  ref at RVA 0x{i:X} -> literal+0x{tgt-lo:X}")
            hits += 1
            if hits >= 8:
                break
    if hits == 0:
        print("  none in .text disp32")

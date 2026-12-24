import struct

p = r"C:\Users\Diego\Documents\bigfootfix\clean-test-quarantine\EOSSDK-Win64-Shipping.dll"
d = open(p, 'rb').read()
BASE = 0x180000000

# .text: VA 0x1000, raw 0x400  =>  RVA = file_off - 0x400 + 0x1000
def off2rva(off):
    return off - 0x400 + 0x1000

lits = {
    'FConnectClient_Resolve': 0xF737A0,   # file offsets of the wide literals
    'FAccountUtil_Resolve': 0xF64B10,
}
for nm, foff in lits.items():
    rva = off2rva(foff)
    va = BASE + rva
    print(f"=== {nm}: literal RVA 0x{rva:X} VA 0x{va:X} ===")
    hits = 0
    # scan .text raw range 0x400 .. 0x400+0xE50600
    for i in range(0x400, 0x400 + 0xE50600 - 8):
        disp = struct.unpack_from('<i', d, i)[0]
        insn_rva = off2rva(i)
        end_rva = insn_rva + 4
        if rva <= end_rva + disp <= rva + 0x400:
            # check lea prefix bytes (48/4C 8D)
            if d[i-2] == 0x48 and d[i-1] == 0x8D or d[i-2] == 0x4C and d[i-1] == 0x8D:
                print(f"  lea at RVA 0x{insn_rva-2:X} (file 0x{i-2:X}) -> literal+0x{end_rva + disp - rva:X}")
                hits += 1
                if hits >= 10:
                    break
    if hits == 0:
        print("  no lea-form refs with corrected mapping")

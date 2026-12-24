import struct

p = r"C:\Users\Diego\Documents\bigfootfix\clean-test-quarantine\EOSSDK-Win64-Shipping.dll"
d = open(p, 'rb').read()
BASE = 0x180000000

targets = {
    'ResolveProductUserIdMappingPrivate': 0xF6617A,
    'GetProductUserExternalAccountIdPrivate': 0xF74E0A,
}

# RIP-relative lea references: scan .text for disp32 whose target == string VA
text_lo, text_hi = 0x1000, 0x1000 + 0xE5041C
for nm, tva in targets.items():
    print(f"=== refs to {nm} (VA 0x{tva:X}) ===")
    hits = 0
    for i in range(text_lo, text_hi - 8):
        disp = struct.unpack_from('<i', d, i)[0]
        end_va = BASE + i + 4
        if end_va + disp == tva:
            # require a lea-ish opcode just before (48 8D / 4C 8D)
            if d[i-2] == 0x48 and d[i-1] == 0x8D or d[i-2] == 0x4C and d[i-1] == 0x8D:
                print(f"  lea at RVA 0x{i-2:X} (VA 0x{BASE+i-2:X})")
                hits += 1
                if hits >= 8:
                    break
    if hits == 0:
        print("  (no lea-form refs found)")

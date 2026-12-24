import struct

p = r"C:\Users\Diego\Documents\bigfootfix\clean-test-quarantine\EOSSDK-Win64-Shipping.dll"
d = open(p, 'rb').read()
BASE = 0x180000000

# The log tags are likely passed via a wider logging-context string (prefixed).
# Find ALL 4-byte dwords that resolve into the string region near each tag.
str_offs = {'resolve': 0xF6617A, 'getext': 0xF74E0A}
text_lo, text_hi = 0x1000, 0x1000 + 0xE5041C

for nm, soff in str_offs.items():
    print(f"=== {nm} string region 0x{soff:X} ===")
    # try every dword-aligned position in .text as a potential disp32
    hits = 0
    for i in range(text_lo, text_hi - 4, 1):
        disp = struct.unpack_from('<i', d, i)[0]
        end_va = BASE + i + 4
        tgt = end_va + disp
        # target must land within the string bytes (start or inside)
        if soff <= tgt <= soff + 80:
            # just count + report with 3 preceding bytes
            ctx = d[i-6:i+4]
            print(f"  ref at RVA 0x{i:X}: bytes {ctx.hex()} -> VA 0x{tgt:X} (off +{tgt-soff})")
            hits += 1
            if hits >= 10:
                break
    if hits == 0:
        print("  none")

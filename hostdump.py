d = open(r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe", 'rb').read()

# The game's own backend: find wide-string URLs (UE FString hosts) and any
# https:// wide literals. Also dump every ASCII url-ish string containing a dot+TLD.
import re
hits = []
i = 0
pat = b'https://'
while True:
    k = d.find(pat, i)
    if k < 0:
        break
    s = k
    while s > 0 and 32 <= d[s-1] < 127:
        s -= 1
    e = k
    while e < len(d) and 32 <= d[e] < 127:
        e += 1
    txt = d[s:e].decode('ascii', 'replace')
    hits.append((k, txt[:140]))
    i = k + 1
seen = set()
for k, txt in hits:
    if txt in seen:
        continue
    seen.add(txt)
    print(f"@0x{k:X}: {txt}")

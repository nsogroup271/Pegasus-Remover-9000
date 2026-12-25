d = open(r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe", 'rb').read()

# EOS auth endpoint found: https://api.epicgames.dev/auth/v1/oauth/token
# find the game's own backend domain candidates: search wide-strings for likely hosts
import re

# 1) every "api." / "auth" / "bigfoot" / "session" ASCII URL-ish strings
pats = [b'bigfoot', b'api.', b'sessions', b'matchmaking', b'auth/v1', b'/auth/', b'login']
for pat in pats:
    hits = []
    i = 0
    while len(hits) < 8:
        k = d.find(pat, i)
        if k < 0:
            break
        # printable run
        s = k
        while s > 0 and 32 <= d[s-1] < 127:
            s -= 1
        e = k
        while e < len(d) and 32 <= d[e] < 127:
            e += 1
        txt = d[s:e].decode('ascii', 'replace')
        if len(txt) > len(pat) and ('.' in txt or '/' in txt):
            hits.append((k, txt[:110]))
        i = k + 1
    print(f"=== {pat.decode()} ===")
    seen = set()
    for k, txt in hits:
        if txt in seen:
            continue
        seen.add(txt)
        print(f"  @0x{k:X}: {txt}")

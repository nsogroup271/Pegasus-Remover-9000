import re

EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
d = open(EXE, 'rb').read()

pats = [b'BaseUrl', b'PublicAuth', b'AuthUrl', b'BackendUrl', b'AuthClientSettings',
        b'BackendSettings', b'ApiBase', b'c-ares', b'ares_', b'CURL_VERSION_ASYNCHDNS',
        b'Environment', b'BackendEnvironment', b'AuthServer', b'AuthBase']
for pat in pats:
    hits = []
    i = 0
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
        if len(txt) < 120:
            hits.append((k, txt))
        i = k + 1
        if len(hits) >= 12:
            break
    if hits:
        print(f"=== {pat.decode()} ===")
        seen = set()
        for k, txt in hits:
            if txt in seen:
                continue
            seen.add(txt)
            print(f"  @0x{k:X}: {txt}")

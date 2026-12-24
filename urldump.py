d = open(r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe", 'rb').read()
offs = [97963244, 104733280, 113842750, 113850550, 113851027, 114007039]
for o in offs:
    chunk = d[o:o + 200]
    s = ''.join(chr(c) if 32 <= c < 127 else '\x01' for c in chunk)
    url = s.split('\x01')[0]
    print(f"@0x{o:X}: {url}")

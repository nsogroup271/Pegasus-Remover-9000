import os

root = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent"
targets = [
    b'bigfoot-game',
    'bigfoot-game'.encode('utf-16-le'),
    b'steam/login',
    b'/auth/steam',
    b'auth.bigfoot',
    b'bigfoot-game.com',
]
files = [
    root + r"\Bigfoot\Content\Paks\BIGFOOT-Windows.pak",
    root + r"\Bigfoot\Content\Paks\global.ucas",
    root + r"\Bigfoot\Content\Paks\global.utoc",
]
for f in files:
    d = open(f, 'rb').read()
    print("==", os.path.basename(f), len(d))
    for t in targets:
        hits = []
        i = 0
        while True:
            k = d.find(t, i)
            if k < 0:
                break
            hits.append(k)
            i = k + 1
            if len(hits) >= 8:
                break
        if hits:
            print("   ", t, [hex(h) for h in hits])
            k = hits[0]
            print("     ctx:", d[max(0, k - 80):k + 140])

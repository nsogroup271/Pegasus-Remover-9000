import struct
exe = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"
data = open(exe,"rb").read()
pe = struct.unpack_from("<I", data, 0x3C)[0]
nsec = struct.unpack_from("<H", data, pe+6)[0]
opt = struct.unpack_from("<H", data, pe+20)[0]
print("pe", hex(pe), "nsec", nsec, "opt", opt, "size", hex(len(data)))
off = pe + 24 + opt
for i in range(nsec):
    name = data[off:off+8].rstrip(b"\0").decode("latin1")
    vsize, va, rsize, rptr = struct.unpack_from("<IIII", data, off+8)
    chars = struct.unpack_from("<I", data, off+36)[0]
    print("%-8s va=%08x vsize=%08x rptr=%08x rsize=%08x chars=%08x" % (name, va, vsize, rptr, rsize, chars))
    off += 40
# zword claimed ref at source 0x1466cc51a target 0x149c83f80
src_rva = 0x1466cc51a - 0x140000000
# find which section contains it and convert to file offset
off = pe + 24 + opt
for i in range(nsec):
    name = data[off:off+8].rstrip(b"\0").decode("latin1")
    vsize, va, rsize, rptr = struct.unpack_from("<IIII", data, off+8)
    if va <= src_rva < va + max(vsize, rsize):
        fo = rptr + (src_rva - va)
        print("src in", name, "fileoff", hex(fo), "bytes", data[fo:fo+8].hex())
        disp = struct.unpack_from("<i", data, fo)[0]
        print("disp", hex(disp & 0xffffffff), "end+disp", hex(src_rva + 4 + disp))
    off += 40

"""Readers for the OoT remake's resource formats: .zs (zstd + dictionaries), SARC, and BYML.

Usage:
  python tools/nxfmt.py dump <file> [--out out.json]   # .zs/.byml/.sarc -> JSON (SARCs list members)
  python tools/nxfmt.py ls <sarc-or-pack.zs>           # list SARC members
  python tools/nxfmt.py cat <sarc.zs> <member> [--out f] # extract one member (raw bytes, decompressed if .zs)
  python tools/nxfmt.py grep <romfs-subdir> <text>     # search decompressed files for a byte string
"""
import json, os, struct, sys
import zstandard as zstd

ROMFS = os.environ.get("OOT_ROMFS", r"C:\Users\justi\Games\Longshot\stable\v3.2.0\romfs")

# ---------------------------------------------------------------- zstd
_dicts = None

def _load_dicts():
    global _dicts
    if _dicts is not None:
        return _dicts
    _dicts = {}
    raw = zstd.ZstdDecompressor().decompress(open(os.path.join(ROMFS, "Pack", "ZsDic.pack.zs"), "rb").read(),
                                             max_output_size=1 << 26)
    for name, data in sarc_files(raw).items():
        d = zstd.ZstdCompressionDict(data)
        _dicts[d.dict_id()] = d
    return _dicts

def unzs(data: bytes) -> bytes:
    params = zstd.get_frame_parameters(data)
    d = _load_dicts().get(params.dict_id) if params.dict_id else None
    dctx = zstd.ZstdDecompressor(dict_data=d) if d else zstd.ZstdDecompressor()
    return dctx.decompress(data, max_output_size=1 << 30)

def read(path: str) -> bytes:
    data = open(path, "rb").read()
    return unzs(data) if path.endswith(".zs") else data

# ---------------------------------------------------------------- SARC
def sarc_files(data: bytes) -> dict:
    assert data[:4] == b"SARC", "not a SARC"
    bom = data[6:8]
    e = "<" if bom == b"\xff\xfe" else ">"
    data_off = struct.unpack_from(e + "I", data, 0x0C)[0]
    hdr = struct.unpack_from(e + "H", data, 0x04)[0]
    sfat = hdr
    assert data[sfat:sfat + 4] == b"SFAT"
    count = struct.unpack_from(e + "H", data, sfat + 6)[0]
    nodes = []
    for i in range(count):
        h, attr, start, end = struct.unpack_from(e + "IIII", data, sfat + 0x0C + i * 16)
        nodes.append((attr, start, end))
    sfnt = sfat + 0x0C + count * 16
    assert data[sfnt:sfnt + 4] == b"SFNT"
    names_off = sfnt + 8
    out = {}
    for i, (attr, start, end) in enumerate(nodes):
        if attr & 0x01000000:
            p = names_off + (attr & 0xFFFF) * 4
            name = data[p:data.index(b"\0", p)].decode("utf-8")
        else:
            name = f"#{i}"
        out[name] = data[data_off + start:data_off + end]
    return out

def sarc_hash(name: str, key=0x65) -> int:
    h = 0
    for c in name.encode("utf-8"):
        h = (h * key + c) & 0xFFFFFFFF
    return h

def sarc_write(files: dict, data_align=8, data_off_align=0x10) -> bytes:
    """Write a little-endian SARC (v0x100, hash key 0x65), entries sorted by name hash."""
    items = sorted(files.items(), key=lambda kv: sarc_hash(kv[0]))
    names = bytearray(); name_offs = []
    for n, _ in items:
        name_offs.append(len(names)); names += n.encode("utf-8") + b"\0"
        while len(names) % 4: names += b"\0"
    data = bytearray(); spans = []
    for _, b in items:
        while len(data) % data_align: data += b"\0"
        spans.append((len(data), len(data) + len(b))); data += b
    sfat = bytearray(b"SFAT" + struct.pack("<HHI", 0x0C, len(items), 0x65))
    for (n, _), no, (s, e) in zip(items, name_offs, spans):
        sfat += struct.pack("<IIII", sarc_hash(n), 0x01000000 | (no // 4), s, e)
    head_len = 0x14 + len(sfat) + 8 + len(names)
    data_off = (head_len + data_off_align - 1) // data_off_align * data_off_align
    total = data_off + len(data)
    out = bytearray(b"SARC" + struct.pack("<H", 0x14) + b"\xff\xfe" + struct.pack("<IIHH", total, data_off, 0x100, 0))
    out += sfat + b"SFNT" + struct.pack("<HH", 8, 0) + names
    out += bytes(data_off - len(out)) + data
    return bytes(out)

# ---------------------------------------------------------------- BYML
class Byml:
    def __init__(self, data: bytes):
        if data[:2] == b"YB":
            self.e = "<"
        elif data[:2] == b"BY":
            self.e = ">"
        else:
            raise ValueError("not BYML")
        self.d = data
        self.version = self.u16(2)
        key_off, str_off, root_off = struct.unpack_from(self.e + "III", data, 4)
        self.keys = self._strtab(key_off) if key_off else []
        self.strs = self._strtab(str_off) if str_off else []
        self.root = self.node(data[root_off], root_off) if root_off else None

    def u16(self, o): return struct.unpack_from(self.e + "H", self.d, o)[0]
    def u32(self, o): return struct.unpack_from(self.e + "I", self.d, o)[0]
    def u24(self, o):
        b = self.d[o:o + 3]
        return int.from_bytes(b, "little" if self.e == "<" else "big")

    def _strtab(self, off):
        assert self.d[off] == 0xC2
        n = self.u24(off + 1)
        offs = [self.u32(off + 4 + 4 * i) for i in range(n + 1)]
        return [self.d[off + offs[i]:self.d.index(b"\0", off + offs[i])].decode("utf-8", "replace") for i in range(n)]

    def value(self, t, raw_off):
        v = self.u32(raw_off)
        if t == 0xA0: return self.strs[v]
        if t == 0xA1:
            size = self.u32(v); return {"_bin": self.d[v + 4:v + 4 + size].hex()}
        if t == 0xA2:
            size = self.u32(v); return {"_bin": self.d[v + 8:v + 8 + size].hex()}
        if t in (0xC0, 0xC1, 0x20, 0x21): return self.node(t, v)
        if t == 0xD0: return bool(v)
        if t == 0xD1: return struct.unpack_from(self.e + "i", self.d, raw_off)[0]
        if t == 0xD2: return struct.unpack_from(self.e + "f", self.d, raw_off)[0]
        if t == 0xD3: return v
        if t == 0xD4: return struct.unpack_from(self.e + "q", self.d, v)[0]
        if t == 0xD5: return struct.unpack_from(self.e + "Q", self.d, v)[0]
        if t == 0xD6: return struct.unpack_from(self.e + "d", self.d, v)[0]
        if t == 0xFF: return None
        return {"_unknown_type": hex(t), "_raw": v}

    def node(self, t, off):
        assert self.d[off] == t, (hex(t), hex(self.d[off]), off)
        n = self.u24(off + 1)
        if t == 0xC0:
            types = self.d[off + 4:off + 4 + n]
            vals = off + 4 + ((n + 3) & ~3)
            return [self.value(types[i], vals + 4 * i) for i in range(n)]
        if t == 0xC1:
            out = {}
            for i in range(n):
                e = off + 4 + 8 * i
                k = self.u24(e); ty = self.d[e + 3]
                out[self.keys[k]] = self.value(ty, e + 4)
            return out
        if t in (0x20, 0x21):
            esz = 8 if t == 0x20 else 12
            types = off + 4 + esz * n
            out = {}
            for i in range(n):
                e = off + 4 + esz * i
                h = self.u32(e) if t == 0x20 else struct.unpack_from(self.e + "Q", self.d, e)[0]
                out[f"0x{h:x}"] = self.value(self.d[types + i], e + esz - 4)
            return out
        raise ValueError(hex(t))

def byml(data: bytes):
    return Byml(data).root

def decode_any(data: bytes, name=""):
    if data[:2] in (b"YB", b"BY"): return byml(data)
    if data[:4] == b"SARC": return {"_sarc_members": sorted(sarc_files(data))}
    if data[:4] == b"\x28\xb5\x2f\xfd": return decode_any(unzs(data), name)
    return {"_raw_size": len(data), "_magic": data[:8].hex()}

def main(argv):
    cmd = argv[0]
    out = None
    if "--out" in argv:
        i = argv.index("--out"); out = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    if cmd == "dump":
        obj = decode_any(read(argv[1]))
        s = json.dumps(obj, indent=1, ensure_ascii=False)
        (open(out, "w", encoding="utf-8").write(s) if out else print(s))
    elif cmd == "ls":
        for k, v in sarc_files(read(argv[1])).items():
            print(f"{len(v):>10}  {k}")
    elif cmd == "cat":
        data = sarc_files(read(argv[1]))[argv[2]]
        if data[:4] == b"\x28\xb5\x2f\xfd": data = unzs(data)
        if out: open(out, "wb").write(data)
        else: print(json.dumps(decode_any(data), indent=1, ensure_ascii=False))
    elif cmd == "grep":
        needle = argv[2].encode()
        for root, _, files in os.walk(os.path.join(ROMFS, argv[1])):
            for f in files:
                p = os.path.join(root, f)
                try:
                    data = read(p)
                except Exception as ex:
                    continue
                if needle in data:
                    print(os.path.relpath(p, ROMFS))
    else:
        print(__doc__)

if __name__ == "__main__":
    main(sys.argv[1:])

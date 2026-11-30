"""RESTBL (resource size table) reader/writer.

Layout: "RESTBL" | u32 version | u32 name_len (160) | u32 crc_count | u32 name_count
        crc entries  (u32 crc32(path without .zs), u32 size), sorted by crc
        name entries (char[name_len] path, u32 size)  -- used for paths whose crc collides
"""
import struct, zlib

class Rstb:
    def __init__(self, data: bytes):
        assert data[:6] == b"RESTBL"
        self.version, self.name_len, ncrc, nname = struct.unpack_from("<IIII", data, 6)
        off = 22
        self.crc = {}
        for i in range(ncrc):
            c, s = struct.unpack_from("<II", data, off); self.crc[c] = s; off += 8
        self.names = {}
        for i in range(nname):
            n = data[off:off + self.name_len].split(b"\0")[0].decode(); off += self.name_len
            self.names[n] = struct.unpack_from("<I", data, off)[0]; off += 4

    @staticmethod
    def key(path: str) -> str:
        return path[:-3] if path.endswith(".zs") else path

    def get(self, path):
        p = self.key(path)
        return self.names.get(p, self.crc.get(zlib.crc32(p.encode())))

    def set(self, path, size):
        p = self.key(path)
        if p in self.names: self.names[p] = size
        else: self.crc[zlib.crc32(p.encode())] = size

    def dumps(self) -> bytes:
        out = bytearray(b"RESTBL" + struct.pack("<IIII", self.version, self.name_len, len(self.crc), len(self.names)))
        for c in sorted(self.crc): out += struct.pack("<II", c, self.crc[c])
        for n in sorted(self.names):
            out += n.encode().ljust(self.name_len, b"\0") + struct.pack("<I", self.names[n])
        return bytes(out)

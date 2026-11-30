"""Typed BYML (v2-v7, little endian) reader + writer that round-trips the game's files.

Python value  <->  BYML node type
  str                 A0 string
  Bin(bytes)          A1 binary          BinAlign(bytes, align)  A2
  list                C0 array
  dict (str keys)     C1 dictionary
  HashMap32 / 64      20 / 21 hash maps (int keys)
  bool                D0
  int                 D1 (s32)
  float               D2 (f32)
  U32 / I64 / U64     D3 / D4 / D5
  F64                 D6
  None                FF
"""
import struct

class U32(int): pass
class I64(int): pass
class U64(int): pass
class F64(float): pass
class Bin(bytes): pass
class BinAlign(bytes):
    def __new__(cls, data, align=0):
        o = super().__new__(cls, data); o.align = align; return o
class HashMap32(dict): pass
class HashMap64(dict): pass

# ------------------------------------------------------------------ reader
def loads(d: bytes):
    if d[:2] != b"YB":
        raise ValueError("not a little-endian BYML")
    version = struct.unpack_from("<H", d, 2)[0]
    key_off, str_off, root_off = struct.unpack_from("<III", d, 4)
    u32 = lambda o: struct.unpack_from("<I", d, o)[0]
    u24 = lambda o: int.from_bytes(d[o:o + 3], "little")

    def strtab(off):
        if not off: return []
        n = u24(off + 1)
        offs = [u32(off + 4 + 4 * i) for i in range(n + 1)]
        return [d[off + offs[i]:off + offs[i + 1]].split(b"\0", 1)[0].decode("utf-8") for i in range(n)]

    keys, strs = strtab(key_off), strtab(str_off)

    def value(t, at):
        v = u32(at)
        if t == 0xA0: return strs[v]
        if t == 0xA1: return Bin(d[v + 4:v + 4 + u32(v)])
        if t == 0xA2: return BinAlign(d[v + 8:v + 8 + u32(v)], u32(v + 4))
        if t in (0xC0, 0xC1, 0x20, 0x21): return node(v)
        if t == 0xD0: return bool(v)
        if t == 0xD1: return struct.unpack_from("<i", d, at)[0]
        if t == 0xD2: return struct.unpack_from("<f", d, at)[0]
        if t == 0xD3: return U32(v)
        if t == 0xD4: return I64(struct.unpack_from("<q", d, v)[0])
        if t == 0xD5: return U64(struct.unpack_from("<Q", d, v)[0])
        if t == 0xD6: return F64(struct.unpack_from("<d", d, v)[0])
        if t == 0xFF: return None
        raise ValueError(f"unknown BYML type {t:#x} at {at:#x}")

    def node(off):
        t, n = d[off], u24(off + 1)
        if t == 0xC0:
            vals = off + 4 + ((n + 3) & ~3)
            return [value(d[off + 4 + i], vals + 4 * i) for i in range(n)]
        if t == 0xC1:
            return {keys[u24(off + 4 + 8 * i)]: value(d[off + 4 + 8 * i + 3], off + 8 + 8 * i) for i in range(n)}
        if t in (0x20, 0x21):
            esz = 8 if t == 0x20 else 12
            types = off + 4 + esz * n
            out = HashMap32() if t == 0x20 else HashMap64()
            for i in range(n):
                e = off + 4 + esz * i
                h = u32(e) if t == 0x20 else struct.unpack_from("<Q", d, e)[0]
                out[h] = value(d[types + i], e + esz - 4)
            return out
        raise ValueError(f"unknown container {t:#x} at {off:#x}")

    root = node(root_off) if root_off else None
    return root, version

# ------------------------------------------------------------------ writer
def _type(v):
    if isinstance(v, bool): return 0xD0
    if isinstance(v, U32): return 0xD3
    if isinstance(v, I64): return 0xD4
    if isinstance(v, U64): return 0xD5
    if isinstance(v, int): return 0xD1
    if isinstance(v, F64): return 0xD6
    if isinstance(v, float): return 0xD2
    if isinstance(v, str): return 0xA0
    if isinstance(v, BinAlign): return 0xA2
    if isinstance(v, (Bin, bytes)): return 0xA1
    if isinstance(v, HashMap32): return 0x20
    if isinstance(v, HashMap64): return 0x21
    if isinstance(v, dict): return 0xC1
    if isinstance(v, list): return 0xC0
    if v is None: return 0xFF
    raise TypeError(type(v))

def dumps(root, version=7) -> bytes:
    keys, strs = set(), set()
    def collect(v):
        if isinstance(v, (HashMap32, HashMap64)):
            for x in v.values(): collect(x)
        elif isinstance(v, dict):
            for k, x in v.items(): keys.add(k); collect(x)
        elif isinstance(v, list):
            for x in v: collect(x)
        elif isinstance(v, str):
            strs.add(v)
    collect(root)
    sk = lambda s: s.encode("utf-8")
    keys = sorted(keys, key=sk); strs = sorted(strs, key=sk)
    kidx = {k: i for i, k in enumerate(keys)}; sidx = {s: i for i, s in enumerate(strs)}

    buf = bytearray(16)
    def align(n=4):
        while len(buf) % n: buf.append(0)
    def strtab(items):
        if not items: return 0
        align(); off = len(buf)
        enc = [s.encode("utf-8") + b"\0" for s in items]
        hdr = 4 + 4 * (len(items) + 1)
        offs, pos = [], hdr
        for e in enc: offs.append(pos); pos += len(e)
        offs.append(pos)
        buf.extend(bytes([0xC2]) + len(items).to_bytes(3, "little"))
        for o in offs: buf.extend(struct.pack("<I", o))
        for e in enc: buf.extend(e)
        return off

    key_off = strtab(keys)
    str_off = strtab(strs)

    def write_container(v):
        """Write node v; children containers written after it, offsets patched in."""
        align(); off = len(buf); t = _type(v)
        pending = []  # (slot_offset, child_value)
        def slot(child, at):
            ct = _type(child)
            if ct == 0xA0: struct.pack_into("<I", buf, at, sidx[child])
            elif ct == 0xD0: struct.pack_into("<I", buf, at, 1 if child else 0)
            elif ct == 0xD1: struct.pack_into("<i", buf, at, child)
            elif ct == 0xD2: struct.pack_into("<f", buf, at, child)
            elif ct == 0xD3: struct.pack_into("<I", buf, at, child)
            elif ct == 0xFF: struct.pack_into("<I", buf, at, 0)
            else: pending.append((at, child))
            return ct
        if t == 0xC0:
            n = len(v)
            buf.extend(bytes([0xC0]) + n.to_bytes(3, "little"))
            buf.extend(bytes(_type(x) for x in v)); align()
            base = len(buf); buf.extend(bytes(4 * n))
            for i, x in enumerate(v): slot(x, base + 4 * i)
        elif t == 0xC1:
            items = sorted(v.items(), key=lambda kv: sk(kv[0]))
            buf.extend(bytes([0xC1]) + len(items).to_bytes(3, "little"))
            for k, x in items:
                e = len(buf); buf.extend(kidx[k].to_bytes(3, "little") + bytes([_type(x)]) + bytes(4))
                slot(x, e + 4)
        elif t in (0x20, 0x21):
            items = sorted(v.items())
            buf.extend(bytes([t]) + len(items).to_bytes(3, "little"))
            slots = []
            for h, x in items:
                buf.extend(struct.pack("<I" if t == 0x20 else "<Q", h)); slots.append(len(buf)); buf.extend(bytes(4))
            buf.extend(bytes(_type(x) for _, x in items)); align()
            for (h, x), at in zip(items, slots): slot(x, at)
        for at, child in pending:
            ct = _type(child)
            if ct in (0xC0, 0xC1, 0x20, 0x21):
                struct.pack_into("<I", buf, at, write_container(child))
            else:
                align(8 if ct in (0xD4, 0xD5, 0xD6) else 4); o = len(buf)
                if ct == 0xD4: buf.extend(struct.pack("<q", child))
                elif ct == 0xD5: buf.extend(struct.pack("<Q", child))
                elif ct == 0xD6: buf.extend(struct.pack("<d", child))
                elif ct == 0xA1: buf.extend(struct.pack("<I", len(child)) + bytes(child))
                elif ct == 0xA2: buf.extend(struct.pack("<II", len(child), child.align) + bytes(child))
                struct.pack_into("<I", buf, at, o)
        return off

    root_off = write_container(root) if root is not None else 0
    align()
    struct.pack_into("<2sHIII", buf, 0, b"YB", version, key_off, str_off, root_off)
    return bytes(buf)

# ------------------------------------------------------------------ JSON view
def to_json(v):
    if isinstance(v, (HashMap32, HashMap64)): return {f"0x{k:x}": to_json(x) for k, x in v.items()}
    if isinstance(v, dict): return {k: to_json(x) for k, x in v.items()}
    if isinstance(v, list): return [to_json(x) for x in v]
    if isinstance(v, (bytes,)): return {"_bin": bytes(v).hex()}
    return v

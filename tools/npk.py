"""NPK016 / NPK16 images of Tenshouki PC (decoder in TENSHOU.EXE: 0x43d170).

Header 0x30 bytes: magic, u16 4 (planes), u16 640, u16 400/480, u16 w, u16 h (at 12, 14), palette. Then units of 4 pixels, row by
row; a flag byte (low bit first) says for each of the next 8 units:
  0  literal: bytes A B = p3 p2 (high, low nibble of A), p1 p0 (of B); bit 3 of a nibble = left pixel
  1  copy, one byte vddn nnnn: n + 1 units from d + 1 units to the left (v 0) or d + 1 rows up (v 1)
Packs (PACKGRP, REKISHI3, GAMEN ...): u16 count, count x (u32 offset, u16 size), offsets from the end of the table."""
import struct


def pack_entries(d):
    n = struct.unpack_from('<H', d)[0]
    return [d[2 + 6 * n + o:2 + 6 * n + o + s] for o, s in (struct.unpack_from('<IH', d, 2 + 6 * i) for i in range(n))]


def decode(d):
    """-> w, h, bytearray of colours 0-15, bytes used"""
    assert d[:5] in (b'NPK01', b'NPK16')
    w, h = struct.unpack_from('<HH', d, 12)
    g, p, out, fl = (w + 3) // 4, 0x30, [], 0
    while len(out) < g * h:
        if fl < 0x100:
            fl = 0xff00 | d[p]; p += 1
        if fl & 1:
            t = d[p]; p += 1
            k = ((t >> 5 & 3) + 1) * (g if t & 0x80 else 1)
            for _ in range((t & 31) + 1):
                out.append(out[-k] if k <= len(out) else (0, 0, 0, 0))
        else:
            a, b = d[p], d[p + 1]; p += 2
            out.append(tuple((b >> k & 1) | (b >> 4 + k & 1) << 1 | (a >> k & 1) << 2 | (a >> 4 + k & 1) << 3 for k in (3, 2, 1, 0)))
        fl >>= 1
    return w, h, bytearray(v for u in out[:g * h] for v in u), p


def encode(px, w, h, head):
    """px: colours 0-15, row by row (w a multiple of 4) -> file bytes with the header of the original"""
    g = w // 4
    U = [tuple(px[i:i + 4]) for i in range(0, w * h, 4)]
    toks, i = [], 0
    while i < len(U):
        best, end = (0, 0), i - i % g + g         # a run must end with its row
        for v in (0, 0x80):
            for k in range(4):
                back = (k + 1) * (g if v else 1)
                if back > (i if v else i % g):
                    continue
                n = 0
                while n < 32 and i + n < end and U[i + n] == U[i + n - back]:
                    n += 1
                best = max(best, (n, v | k << 5))
        if best[0]:
            toks.append((1, bytes([best[1] | best[0] - 1]))); i += best[0]
        else:
            n = [sum((U[i][x] >> b & 1) << (3 - x) for x in range(4)) for b in range(4)]
            toks.append((0, bytes([n[3] << 4 | n[2], n[1] << 4 | n[0]]))); i += 1
    out = bytearray(head[:0x30])
    for j in range(0, len(toks), 8):
        out.append(sum(f << b for b, (f, _) in enumerate(toks[j:j + 8])))
        out += b''.join(t for _, t in toks[j:j + 8])
    return bytes(out)

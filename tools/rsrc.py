"""Menu bar and About dialog of TENSHOU.EXE (.rsrc) in English: patches() -> [(va, old bytes, new bytes)] for tools/patchgen.py.

The dialog (id 1001) and the menu (id 2001) lie next to each other, 656 bytes with the padding: both are written again into
that room, and their data entries get the new address and size."""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

BASE = 0x400000
# (flags, id, text); 0x10 = popup, 0x80 = last of its level
MENU = [(0, 0x64, 'E&xit!'),
        (0x10, None, '&Settings'), (0, 0x6f, 'Play movies at &double size'), (0x80, 0x70, '&Special screen effects'),
        (0x90, None, '&Help'), (0, 0x79, '&Help topics'), (0, 0, ''), (0x80, 0x81, '&About...')]
TITLE, FONT = 'About Tenshouki', 'Arial'
TEXTS = {2: 'Tenshouki with Power-Up Kit', 3: 'Version 1.0', 4: 'Copyright (C) KOEI 1995', 6: 'for Windows 95'}   # by item


def z(s):
    return s.encode('utf-16le') + b'\0\0'


def pad(b):
    return b + bytes(-len(b) % 4)


def menu():
    return bytes(4) + b''.join(struct.pack('<H', f) + (b'' if i is None else struct.pack('<H', i)) + z(t) for f, i, t in MENU)


def dialog(d):
    def text(p):                        # menu / class / title field -> (raw bytes, next)
        if d[p:p + 2] == b'\xff\xff':
            return d[p:p + 4], p + 4
        e = p
        while d[e:e + 2] != b'\0\0':
            e += 2
        return d[p:e + 2], e + 2
    n = struct.unpack_from('<H', d, 8)[0]
    mnu, p = text(18)
    cls, p = text(p)
    _, p = text(p)
    size = d[p:p + 2]                   # font size (DS_SETFONT)
    _, p = text(p + 2)
    out = d[:18] + mnu + cls + z(TITLE) + size + z(FONT)
    for i in range(n):
        p += -p % 4
        head = d[p:p + 18]
        c, q = text(p + 18)
        t, q = text(q)
        extra = struct.unpack_from('<H', d, q)[0]
        out = pad(out) + head + c + (z(TEXTS[i]) if i in TEXTS else t) + d[q:q + 2 + extra]
        p = q + 2 + extra
    return out


def patches():
    d = open(paths.orig(paths.EXE_NAME), 'rb').read()
    pe = struct.unpack_from('<I', d, 60)[0]
    nsec, opt = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
    secs = [struct.unpack_from('<8sIIII', d, pe + 24 + opt + 40 * i) for i in range(nsec)]
    rva, roff = next((s[2], s[4]) for s in secs if s[0].startswith(b'.rsrc'))
    found = {}

    def walk(o, path):
        a, b = struct.unpack_from('<HH', d, roff + o + 12)
        for i in range(a + b):
            k, v = struct.unpack_from('<II', d, roff + o + 16 + 8 * i)
            if v >> 31:
                walk(v & 0x7fffffff, path + (k,))
            else:
                found[path] = (rva + v,) + struct.unpack_from('<II', d, roff + v)
    walk(0, ())
    (de, dr, ds), (me, mr, ms) = found[5, 1001], found[4, 2001]
    at = lambda r, n: d[r - rva + roff:r - rva + roff + n]
    room = mr + ms - dr
    assert 0 <= mr - dr - ds < 4
    dlg, mnu = pad(dialog(at(dr, ds))), menu()
    assert len(dlg + mnu) <= room, 'menu + dialog: %d > %d bytes' % (len(dlg + mnu), room)
    return [(BASE + dr, at(dr, room), (dlg + mnu).ljust(room, b'\0')),
            (BASE + de, at(de, 8), struct.pack('<II', dr, len(dlg))),
            (BASE + me, at(me, 8), struct.pack('<II', dr + len(dlg), len(mnu)))]


if __name__ == '__main__':
    for va, old, new in patches():
        print('%x: %d bytes, %d used' % (va, len(old), len(new.rstrip(b'\0'))))

"""Japanese text drawn into graphics -> English (tl/gfx.txt): GRAPH.NB6, HEXGRP.NB6, REKISHI3.N6P, LOGO.N6P.

Planar images (GRAPH, HEXGRP; both LS11): rows of 4-byte groups per 8 px, one byte per plane (bit 7 = left pixel), colour =
p0 | p1 << 1 | p2 << 2 | p3 << 3; 0 = transparent. GRAPH.NB6 (one block):
  0x0100  7 top bar buttons 32x32, normal + pressed      TAB
  0x1d00  13 command buttons 32x32, normal + pressed     CMD
  0x5100  3 buttons 24x24, normal + pressed              ICON
  0x57c0  4 season marks 24x24                           SEASON
  0x69e0  52 sub-menu labels 32x16 on transparent        SUB
  0xb180  4 marks 16x16 in 3 planes (seat, post, court title, learning grade)   MARK
HEXGRP.NB6 block 2: 0x3080 4 weather marks 32x16 (WEATHER); block 3: battle panel labels (WAR).
REKISHI3.N6P: raw images in entries 23, 24 (castle button 24x24, normal + pressed; BTN) and 25 (sub-menu label 32x16).
LOGO.N6P: NPK images at fixed offsets (tools/npk.py); each has to fit its old place.
A button's empty face = the most common colour of each pixel class (x & 1, y & 1) inside its frame.

KAMON2.N6P: corps numbers, see kamon().

usage: gfx.py OUT.png    all changed images, old and new (local check)"""
import collections, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ls11, npk, paths, pixfont  # noqa: E402

TL = os.path.join(paths.TL, 'gfx.txt')
WHITE, DARK, DIM = 15, 8, 13
WAR = [('DAIMYO', 32), ('CORPS', 64), ('SORTIE', 32), ('MEN', 32), ('RICE', 32), ('NMEN', 48), ('NSORTIE', 48), ('BACK', 16)]


def load_tl():
    out = {}
    for ln in open(TL, encoding='utf-8'):
        if '\t' in ln and ln[0] != '#':
            k, en = ln.rstrip('\n').split('\t')
            out[k] = en
    return out


def get(d, off, w, h, np=4):
    g = w // 8
    return [[sum((d[off + (y * g + x // 8) * np + k] >> (7 - x % 8) & 1) << k for k in range(np)) for x in range(w)]
            for y in range(h)]


def put(d, off, px, np=4):
    g = len(px[0]) // 8
    for y, row in enumerate(px):
        for x in range(0, g * 8, 8):
            for k in range(np):
                d[off + (y * g + x // 8) * np + k] = sum((row[x + i] >> k & 1) << (7 - i) for i in range(8))


def text_bits(en, room):
    """-> width, ink pixels; letters unspaced when wider than room"""
    g = pixfont.glyphs()
    for tight in (0, 1):
        ink, x = set(), 0
        for c in en:
            rows, adv = g[c]
            ink |= {(x + i, y) for y, r in enumerate(rows) for i in range(8) if r >> (7 - i) & 1}
            x += adv - (tight if c != ' ' else 0)
        w = max(p[0] for p in ink) + 1
        if w <= room:
            break
    if w > room:
        raise SystemExit('gfx: %r is %d px > %d' % (en, w, room))
    return w, ink


def draw(px, en, box, col=WHITE, shadow=DARK, halo=False, dx=0, dy=0):
    x0, y0, x1, y1 = box
    w, ink = text_bits(en, x1 - x0)
    ox, oy = x0 + (x1 - x0 - w) // 2 + dx, (y0 + y1 - 9) // 2 - pixfont.TOP + dy     # capitals = 9 rows
    ink = {(x + ox, y + oy) for x, y in ink}
    near = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)] if halo else [(1, 0), (0, 1), (1, 1)]
    for pts, c in (({(x + a, y + b) for x, y in ink for a, b in near} - ink, shadow), (ink, col)):
        if c is not None:
            for x, y in pts:
                if 0 <= y < len(px) and 0 <= x < len(px[0]):
                    px[y][x] = c


def clean(px, box, by_row=False):
    """empty the box: most common colour by (x & 1, y & 1), or by row and x & 1"""
    x0, y0, x1, y1 = box
    cnt = collections.defaultdict(collections.Counter)
    key = (lambda x, y: (x & 1, y)) if by_row else (lambda x, y: (x & 1, y & 1))
    for y in range(y0, y1):
        for x in range(x0, x1):
            if px[y][x] not in (WHITE, DARK, 14):
                cnt[key(x, y)][px[y][x]] += 1
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = cnt[key(x, y)]
            if c:
                px[y][x] = c.most_common(1)[0][0]


def face(imgs, box, plain, shift=0, inner=None):
    """empty button from the images of one group: frame = most common colour of each pixel, inside = dark (plain) or the most
    common colour by (x & 1, y & 1) of all images"""
    w, mode = len(imgs[0]), lambda c: collections.Counter(c).most_common(1)[0][0]
    px = [[mode([m[y][x] for m in imgs]) for x in range(w)] for y in range(w)]
    x0, y0, x1, y1 = box
    ins = [(x, y) for y in range(y0, y1) for x in range(x0, x1)]
    cls = {} if plain else {(a, b): mode([m[y][x] for m in inner or imgs for x, y in ins if (x & 1, y & 1) == (a, b) and m[y][x] not in (WHITE, DARK, 14)])
           for a in (0, 1) for b in (0, 1)}
    for x, y in ins:
        px[y][x] = DARK if plain else cls[x - shift & 1, y - shift & 1]
    return px


def graph(tl):
    f = open(paths.orig('GRAPH.NB6'), 'rb').read()
    d = bytearray(ls11.unpack(f)[0])
    done = []

    def image(off, w, h, fn):
        px = get(d, off, w, h)
        old = [r[:] for r in px]
        fn(px)
        put(d, off, px)
        done.append((old, px))

    for key, n, at, w, room, edge, plain in (('TAB', 7, 0x100, 32, (1, 4, 32, 28), (2, 6, 32, 27), True),
                                             ('CMD', 13, 0x1d00, 32, (0, 3, 31, 28), (3, 4, 28, 27), False),
                                             ('ICON', 3, 0x5100, 24, (1, 2, 23, 21), (3, 3, 21, 20), False)):
        size = w * w // 2
        up = [get(d, at + 2 * i * size, w, w) for i in range(n)]
        for s in (0, 1):
            blank = face([get(d, at + (2 * i + s) * size, w, w) for i in range(n)], edge, plain, s, up)
            for i in range(n):
                def button(px):
                    px[:] = [r[:] for r in blank]
                    draw(px, tl['%s:%d' % (key, i)], room, DIM if s and plain else WHITE, None if plain else DARK,
                         dx=0 if plain else s, dy=s)
                image(at + (2 * i + s) * size, w, w, button)
    for i in range(4):
        def season(px):
            clean(px, (2, 2, 22, 22), True)
            draw(px, tl['SEASON:%d' % i], (1, 2, 23, 22), halo=True)
        image(0x57c0 + i * 0x120, 24, 24, season)
    for i in range(52):
        def sub(px):
            for r in px:
                r[:] = [0] * 32
            draw(px, tl['SUB:%d' % i], (0, 1, 31, 14), halo=True)
        image(0x69e0 + i * 0x100, 32, 16, sub)
    for i in range(4):                                   # 3 planes: black = 0, white = 7
        px = get(d, 0xb180 + i * 0x60, 16, 16, 3)
        old = [r[:] for r in px]
        c = [collections.Counter(old[y][x] for y in range(1, 15) for x in range(1, 15) if (x + y) & 1 == p
                                 and old[y][x] not in (0, 7)).most_common(1)[0][0] for p in (0, 1)]
        for y in range(1, 15):
            px[y][1:15] = [c[(x + y) & 1] for x in range(1, 15)]
        draw(px, tl['MARK:%d' % i], (1, 1, 15, 15), 7, 0)
        put(d, 0xb180 + i * 0x60, px, 3)
        done.append((old, px))
    return ls11.pack([bytes(d)], orig=f), done


def kamon(tl):
    """corps numbers, white on black in a frame: 16x16 at 0x7300, 11x11 (16 wide) at 0x7700"""
    d, done = bytearray(open(paths.orig('KAMON2.N6P'), 'rb').read()), []
    for off, h in ((0x7300, 16), (0x7700, 11)):
        for i in range(8):
            px = get(d, off + i * h * 8, 16, h)
            old = [r[:] for r in px]
            for y in range(1, h - 1):
                px[y][1:h - 1] = [0] * (h - 2)
            draw(px, str(i + 1), (1, 1, h - 1, h - 1), 15, None)
            put(d, off + i * h * 8, px)
            done.append((old, px))
    return bytes(d), done


def hexgrp(tl):
    f = open(paths.orig('HEXGRP.NB6'), 'rb').read()
    b = ls11.unpack(f)
    d2, d3, done = bytearray(b[2]), bytearray(b[3]), []
    for i in range(4):
        px = get(d2, 0x3080 + i * 0x100, 32, 16)
        old = [r[:] for r in px]
        clean(px, (15, 1, 31, 15), True)
        px[0][15:31] = [DARK] * 16                 # tops of the kanji stick out into the frame
        draw(px, tl['WEATHER:%d' % i], (1, 1, 32, 15), halo=True, dx=6 if tl['WEATHER:%d' % i] != 'Snow' else 3)
        put(d2, 0x3080 + i * 0x100, px)
        done.append((old, px))
    off = 0
    for k, w in WAR:
        px = get(d3, off, w, 16)
        old = [r[:] for r in px]
        if k == 'BACK':
            for y in range(1, 15):
                px[y][1:15] = [old[1][1]] * 14
        else:
            clean(px, (2, 2, w - 2, 14))
        px[0] = [DARK] * w                          # the kanji touch the frame rows
        px[15] = [DARK] * w
        draw(px, tl['WAR:' + k], (1, 1, w - 1, 15))
        put(d3, off, px)
        done.append((old, px))
        off += w * 8
    b[2], b[3] = bytes(d2), bytes(d3)
    return ls11.pack(b, orig=f), done


def rekishi(tl):
    d, done = bytearray(open(paths.orig('REKISHI3.N6P'), 'rb').read()), []
    n = struct.unpack_from('<H', d)[0]
    at = [2 + 6 * n + struct.unpack_from('<I', d, 2 + 6 * i)[0] for i in range(n)]
    g = ls11.unpack(open(paths.orig('GRAPH.NB6'), 'rb').read())[0]
    icons = [[get(g, 0x5100 + (2 * i + s) * 0x120, 24, 24) for i in range(3)] for s in (0, 1)]
    for s in (0, 1):
        old = get(d, at[23 + s], 24, 24)
        px = face(icons[s] + [old], (3, 3, 21, 20), False, s, icons[0])
        draw(px, tl['BTN:CASTLE'], (1, 2, 23, 21), dx=s, dy=s)
        put(d, at[23 + s], px)
        done.append((old, px))
    old = get(d, at[25], 32, 16)
    px = [[0] * 32 for _ in range(16)]
    draw(px, tl['BTN:EDIT'], (0, 1, 31, 14), halo=True)
    put(d, at[25], px)
    done.append((old, px))
    return bytes(d), done


def logo(tl):
    """white capitals of 2 x 3 dots per font pixel on black"""
    d = bytearray(open(paths.orig('LOGO.N6P'), 'rb').read())
    at, i = [], d.find(b'NPK16\0')
    while i >= 0:
        at.append(i)
        i = d.find(b'NPK16\0', i + 1)
    a, e = at[2], at[3]
    w, h, old, _ = npk.decode(d[a:])
    fill = max(set(old) - {0}, key=old.count)
    tw, ink = text_bits(tl['LOGO:GENRE'], w // 2 - 2)
    px = bytearray(w * h)
    x0, y0 = (w - 2 * tw) // 2, (h - 27) // 2
    for x, y in ink:
        for yy in range(3):
            for xx in range(2):
                px[(y0 + (y - pixfont.TOP) * 3 + yy) * w + x0 + 2 * x + xx] = fill
    n = npk.encode(px, w, h, d[a:a + 0x30])
    assert npk.decode(n)[2] == px and len(n) <= e - a, 'LOGO: %d > %d bytes' % (len(n), e - a)
    d[a:a + len(n)] = n
    rows = lambda p: [list(p[y * w:y * w + w]) for y in range(h)]
    return bytes(d), [(rows(old), rows(px))]


def build():
    """-> [(file name, new bytes)]"""
    tl = load_tl()
    return [('GRAPH.NB6', graph(tl)[0]), ('HEXGRP.NB6', hexgrp(tl)[0]), ('KAMON2.N6P', kamon(tl)[0]), ('REKISHI3.N6P', rekishi(tl)[0]),
            ('LOGO.N6P', logo(tl)[0])]


def main(out):
    from PIL import Image
    pal = [(0, 0, 70), (24, 49, 140), (150, 40, 30), (150, 80, 160), (30, 100, 40), (40, 130, 130), (190, 160, 60), (190, 190, 190),
           (45, 45, 45), (30, 70, 150), (170, 60, 30), (190, 130, 70), (90, 110, 50), (90, 160, 160), (230, 220, 120), (255, 255, 255)]
    tl = load_tl()
    im = Image.new('RGB', (1480, 1500), (80, 0, 80))
    X = Y = R = 0
    for old, new in graph(tl)[1] + hexgrp(tl)[1] + rekishi(tl)[1] + kamon(tl)[1] + logo(tl)[1]:
        w, h = len(old[0]), len(old)
        k = 1 if w > 100 else 2
        if X + 2 * k * w + 10 > im.width:
            X, Y, R = 0, Y + R + 4, 0
        for px in (old, new):
            q = Image.new('RGB', (w, h))
            q.putdata([pal[v] for r in px for v in r])
            im.paste(q.resize((w * k, h * k), 0), (X, Y))
            X += w * k + 2
        X += 8
        R = max(R, h * k)
    im.crop((0, 0, im.width, Y + R)).save(out)


if __name__ == '__main__':
    main(sys.argv[1])

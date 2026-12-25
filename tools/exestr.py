"""TENSHOU.EXE program strings (cp932 in .rdata/.data) -> English. Ported from the Sangokushi V PC project.

TENSHOU.EXE is never changed on disk: our N6PWAV.DLL applies the strings at run time (build/patches.h,
tools/patchgen.py).

  tl/exestr_refs.tsv   VA<TAB>slot<TAB>flags<TAB>ref,ref,...   (survey output; ref = VA:kind)
  tl/exestr.txt        VA<TAB>English   (our translation; no Koei text in the repo)
  script/exestr.txt    VA<TAB>Japanese<TAB>English<TAB># refs   (local working copy, git-ignored)

Survey: references come from the EXE's relocations (exact). A string = NUL-terminated cp932 with at least one
double-byte character, either referenced or found after a NUL (4-byte aligned) without a reference.
kind = push / mov / lea / movm / load / ptr (data word) / copy (inlined fixed-size copy: mov esi + movs).
flags (the English must fit the slot):
  MID   some reference goes into the middle of the string, or it is copied with a fixed size
  ARR   no reference of its own, or the first of a run of such strings (array of fixed-size elements)
slot = the string's bytes up to the next one (NUL and padding to 4 bytes included).

English: empty line or missing = keep the Japanese unless another string with the same Japanese has
English (translation memory); "-" = keep the Japanese on purpose (names the hook translates at draw
time, sentinels, file names). "VA@REF" as key = English for that one reference only (a string the compiler
shares between two meanings); empty is allowed there. "\\n" = newline, "\\e" = ESC (\\eC0 ...: colours). printf conversions must match the Japanese.

  exestr.py survey                  write tl/exestr_refs.tsv
  exestr.py export                  write/merge script/exestr.txt (Japanese from orig/, English from tl/)
  exestr.py save                    script/exestr.txt English column -> tl/exestr.txt
  exestr.py ps1 [PS1_PROJECT]       fill empty English in script/exestr.txt from our PS1 translation
                                    (tl/progstr + script/progstr.json, by Japanese)
  exestr.py apply FILE              merge "VA|English" lines into tl/exestr.txt (then export again)
  exestr.py todo [N]                unique Japanese strings without English
  exestr.py check                   English that does not fit / bad printf conversions
  exestr.py stats
"""
import bisect, collections, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths, pixfont  # noqa: E402
ROOT = paths.ROOT
REFS = os.path.join(paths.TL, 'exestr_refs.tsv')
TL = os.path.join(paths.TL, 'exestr.txt')
WORK = os.path.join(paths.SCRIPT, 'exestr.txt')
BASE = 0x400000
MIDLOG = '-v' in sys.argv
GOOD = re.compile(rb'^(?:[\x81-\x84\x88-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|[\x09\x0a\x0d\x1b\x20-\x7e\xa1-\xdf])+$')
FMT = re.compile(r'%[-+ #0]*\d*(?:\.\d+)?[hl]?[diouxXcsfeEgGp%]')


def convs(s):
    return [re.sub(r'^%[-+ #0]*\d*(?:\.\d+)?', '%', c) for c in FMT.findall(s)]


class Exe:
    """Sections of TENSHOU.EXE by name: (va, file offset, raw size); file bytes in .raw"""
    def __init__(self, path=None):
        import pefile
        self.path = path or paths.orig(paths.EXE_NAME)
        self.pe = pefile.PE(self.path, fast_load=True)
        self.raw = bytes(open(self.path, 'rb').read())
        self.sec = {s.Name.rstrip(b'\0').decode(): s for s in self.pe.sections}

    def span(self, name):
        s = self.sec[name]
        return s.VirtualAddress + BASE, s.PointerToRawData, min(s.SizeOfRawData, s.Misc_VirtualSize)

    def data(self):
        """(va, bytes) of .rdata..end of .data's raw part, laid out as in memory"""
        rva, roff, rlen = self.span('.rdata')
        dva, doff, dlen = self.span('.data')
        r = self.raw[roff:roff + rlen]
        return rva, r + b'\0' * (dva - rva - len(r)) + self.raw[doff:doff + dlen]

    def relocs(self):
        """VAs of all relocated words"""
        _, o, n = self.span('.reloc')
        out, end = [], o + n
        while o + 8 <= end:
            page, size = struct.unpack_from('<II', self.raw, o)
            if size < 8:
                break
            for i in range(o + 8, o + size, 2):
                w = struct.unpack_from('<H', self.raw, i)[0]
                if w >> 12 == 3:
                    out.append(BASE + page + (w & 0xfff))
            o += size
        return out


def cstr(dva, data, va):
    """the Japanese string starting at va, or None"""
    o = va - dva
    if not 0 <= o < len(data) or (o and data[o - 1] and va % 4):    # start: after a NUL or aligned
        return None
    e = data.find(b'\0', o)
    if e < 0:
        return None
    s = data[o:e]
    if not GOOD.match(s):
        return None
    try:
        t = s.decode('cp932')
    except UnicodeDecodeError:
        return None
    if not re.search(r'[\u3000-\u9fff\uff01-\uff5e]', t):
        return None
    if len(t) == 2 and re.search(r"[\x21-\x7e\uff61-\uff9f]", t):     # " X" (space + kanji) is a real string
        return None
    return t


def slot_len(dva, data, va, n):
    """bytes from va up to the next string: n + NUL + zero padding up to a 4-byte boundary"""
    o = va - dva
    e = o + n + 1
    while e < len(data) and data[e] == 0 and (dva + e) % 4:
        e += 1
    return e - o


def imm_kind(tb, i):
    """kind of the instruction whose imm32/disp32 operand is at tb[i:i+4] (None = not an address)"""
    p = tb[i - 1]
    if p == 0x68:
        return 'push'
    if 0xb8 <= p <= 0xbf:
        return 'mov'
    if i >= 2 and tb[i - 2] == 0x8d and (p & 0xc7) == 5:
        return 'lea'
    # loads from an absolute address (inlined strcpy of a short literal: mov eax, [str];
    # mov ecx, [str+4] ...): the later loads are mid references, so the string stays in place
    if p == 0xa1 or (i >= 2 and tb[i - 2] in (0x8b, 0x8a) and (p & 0xc7) == 5):
        return 'load'
    # C7 /0 imm32: the immediate is the last operand
    for back, ok in ((1, lambda m: m & 0xc0 == 0 and m & 7 not in (4, 5)),
                     (2, lambda m: m & 0xc0 == 0x40 and m & 7 != 4),
                     (3, lambda m: m & 0xc7 == 0x44),
                     (5, lambda m: m == 5 or m & 0xc0 == 0x80 and m & 7 != 4),
                     (6, lambda m: m & 0xc7 in (0x84, 0x05))):
        a = i - back - 1
        if a >= 0 and tb[a] == 0xc7 and ok(tb[a + 1]) and tb[a + 1] & 0x38 == 0:
            return 'movm'
    return None


def fixed_copy(tb, i):
    """tb[i:i+4] = the operand of `mov esi, str`: is it followed by movs without a strlen (inlined memcpy)?"""
    if tb[i - 1] != 0xbe:
        return False
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    for k, ins in enumerate(md.disasm(tb[i + 4:i + 60], 0)):
        if 'scas' in ins.mnemonic or ins.mnemonic[0] == 'j' or ins.mnemonic in ('call', 'ret') or k > 9:
            return False
        if 'movs' in ins.mnemonic and 'esi' in ins.op_str and 'edi' in ins.op_str:
            return True
    return False


def survey():
    """-> ({va: Japanese}, {va: [(ref va, kind)]}, {va: slot}, {va: flag})"""
    exe = Exe()
    dva, data = exe.data()
    dlen = len(data)
    tva, toff, tlen = exe.span('.text')
    tb = exe.raw[toff:toff + tlen]
    cand = []                                   # (word va, target, kind)
    for at in exe.relocs():
        if tva <= at < tva + tlen:
            i = at - tva
            w = struct.unpack_from('<I', tb, i)[0]
            k = 'copy' if fixed_copy(tb, i) else imm_kind(tb, i) or 'other'
        elif dva <= at < dva + dlen - 3:
            w, k = struct.unpack_from('<I', data, at - dva)[0], 'ptr'
        else:
            continue
        if dva <= w < dva + dlen:
            cand.append((at, w, k))
    strs, refs = {}, collections.defaultdict(list)
    for at, w, k in cand:
        if w not in strs:
            t = cstr(dva, data, w)
            if t is None:
                continue
            strs[w] = t
        refs[w].append((at, k))
    starts = sorted(strs)
    end = {va: va + len(strs[va].encode('cp932')) for va in starts}
    # strings without a reference: after a NUL, outside the ones above
    unref = set()
    for o in range(0, dlen, 4):
        va = dva + o
        if va in strs or (o and data[o - 1]):
            continue
        t = cstr(dva, data, va)
        if t is None or re.search(r'[\uff61-\uff9f\t]', t):          # table noise
            continue
        j = bisect.bisect_right(starts, va) - 1
        if j >= 0 and va < end[starts[j]]:
            continue
        unref.add(va)
        strs[va] = t
    starts = sorted(strs)
    n = {va: len(strs[va].encode('cp932')) for va in starts}
    slot = {va: slot_len(dva, data, va, n[va]) for va in starts}
    flag = {}
    for j, va in enumerate(starts):
        if va in unref:
            flag[va] = 'ARR'
            if j and starts[j - 1] + slot[starts[j - 1]] == va:
                flag[starts[j - 1]] = 'ARR'
    for at, w, k in cand:
        j = bisect.bisect_right(starts, w) - 1
        if j >= 0 and k != 'other' and starts[j] < w < starts[j] + n[starts[j]]:   # other = [i*4 + table - n]
            if MIDLOG:
                print('mid %x %s -> %x %r' % (at, k, starts[j], strs[starts[j]][:20]))
            flag[starts[j]] = 'MID'
    for va in starts:
        if any(k in ('load', 'copy', 'other') for _, k in refs.get(va, ())):
            flag[va] = 'MID'
            slot[va] = n[va] + 1
    return strs, dict(refs), slot, flag


def write_refs():
    strs, refs, slot, flag = survey()
    with open(REFS, 'w') as f:
        f.write('# TENSHOU.EXE strings (tools/exestr.py survey): VA<TAB>slot<TAB>flags<TAB>refs (VA:kind)\n')
        for va in sorted(strs):
            f.write('%x\t%d\t%s\t%s\n' % (va, slot[va], flag.get(va, '-'),
                                          ','.join('%x:%s' % r for r in sorted(refs.get(va, ())))))
    c = collections.Counter(flag.values())
    print('%d strings, %d unique, %s -> %s' % (len(strs), len(set(strs.values())), dict(c), REFS))


def load_refs():
    """-> {va: (slot, flag or '', [(ref va, kind)])}"""
    out = {}
    for ln in open(REFS):
        if ln.startswith('#'):
            continue
        va, slot, fl, rs = ln.rstrip('\n').split('\t')
        out[int(va, 16)] = (int(slot), fl if fl != '-' else '',
                            [(int(a, 16), k) for a, k in (r.split(':') for r in rs.split(',') if r)])
    return out


def japanese():
    """-> {va: Japanese} for the surveyed strings, read from orig/TENSHOU.EXE (.data is not encrypted)"""
    dva, data = Exe().data()
    out = {}
    for va in load_refs():
        t = cstr(dva, data, va)
        if t is None:
            sys.exit('%x: no string in orig/%s: wrong EXE or survey' % (va, paths.EXE_NAME))
        out[va] = t
    return out


# --- tl files ------------------------------------------------------------------------------

def esc(s):
    return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r').replace('\x7f', '\\x7f').replace('\x1b', '\\e')


def unesc(s):
    """\\n \\t \\r, \\xHH (e.g. \\x7f: the hook's figure-width blank, hook/wrap.c), \\\\"""
    return re.sub(r'\\(x[0-9a-fA-F]{2}|.)', lambda m: chr(int(m.group(1)[1:], 16)) if len(m.group(1)) == 3
                  else {'n': '\n', 't': '\t', 'r': '\r', 'e': '\x1b'}.get(m.group(1), m.group(1)), s)


def encode(en):
    """English -> bytes: ASCII, the font's macron letters (pixfont.EXTRA), full-width characters as cp932"""
    return b''.join(bytes([pixfont.EXTRA[c]]) if c in pixfont.EXTRA else c.encode('cp932') for c in en)


def load_overrides(path=TL):
    """-> {(va, ref): English} from the "VA@REF" lines"""
    out = {}
    for ln in open(path, encoding='utf-8') if os.path.exists(path) else ():
        k, _, en = ln.rstrip('\n').partition('\t')
        if '@' in k and k[0] != '#':
            a, r = k.split('@')
            out[int(a, 16), int(r, 16)] = unesc(en)
    return out


def load_tl(path=TL):
    """-> {va: English} (escapes resolved; without the "VA@REF" lines)"""
    out = {}
    if os.path.exists(path):
        for ln in open(path, encoding='utf-8'):
            ln = ln.rstrip('\n')
            if ln and not ln.startswith('#') and '@' not in ln.split('\t')[0]:
                f = ln.split('\t')
                out[int(f[0], 16)] = unesc(f[1]) if len(f) > 1 else ''
    return out


def resolve(jp, tl):
    """-> {va: English} for every string that gets English (translation memory by Japanese)"""
    mem = {}
    for va in sorted(tl):
        if tl[va] and va in jp:
            mem.setdefault(jp[va], tl[va])
    out = {}
    for va in jp:
        en = tl.get(va) or mem.get(jp[va], '')
        if en and en != '-':
            out[va] = en
    return out


def check_fmt(jp, en):
    """same printf conversions and the same ESC colour codes"""
    esc_codes = lambda s: re.findall('\x1b..', s)
    return convs(jp) == convs(en) and esc_codes(jp) == esc_codes(en)


def export():
    jp, refs, tl = japanese(), load_refs(), load_tl()
    old = {}
    if os.path.exists(WORK):                    # unsaved English in the working copy wins
        for ln in open(WORK, encoding='utf-8'):
            f = ln.rstrip('\n').split('\t')
            if not ln.startswith('#') and len(f) >= 3 and f[2]:
                old[int(f[0], 16)] = unesc(f[2])
    os.makedirs(paths.SCRIPT, exist_ok=True)
    with open(WORK, 'w', encoding='utf-8') as f:
        f.write('# TENSHOU.EXE strings (exestr.py export; save -> tl/exestr.txt). VA<TAB>Japanese<TAB>English'
                '  (empty = same as another line with this Japanese; "-" = keep Japanese)\n')
        for va in sorted(jp):
            slot, mid, rs = refs[va]
            info = ' '.join(sorted(set(k for _, k in rs))) + (' ' + mid if mid else '')
            f.write('%x\t%s\t%s\t# %d %s slot %d\n' % (va, esc(jp[va]), esc(old.get(va, tl.get(va, ''))),
                                                      len(rs), info, slot))
    print('%d strings, %d unique -> %s' % (len(jp), len(set(jp.values())), WORK))


def save():
    jp = japanese()
    out, bad = [], 0
    for ln in open(WORK, encoding='utf-8'):
        f = ln.rstrip('\n').split('\t')
        if ln.startswith('#') or len(f) < 3 or not f[2]:
            continue
        va, en = int(f[0], 16), unesc(f[2])
        if en != '-' and not check_fmt(jp[va], en):
            print('! %x printf conversions differ: %s -> %s' % (va, esc(jp[va]), f[2]))
            bad += 1
        out.append('%x\t%s\n' % (va, esc(en)))
    out += ['%x@%x\t%s\n' % (a, r, esc(en)) for (a, r), en in sorted(load_overrides().items())]
    with open(TL, 'w', encoding='utf-8') as f:
        f.write('# TENSHOU.EXE strings: VA<TAB>English (tools/exestr.py; "-" = keep the original)\n')
        f.writelines(out)
    print('%d lines -> %s, %d printf errors' % (len(out), TL, bad))


PS1_DEFAULT = os.path.expanduser('~/Projects/nobunaga_tenshouki_puk_ps1_translation')


def _norm(s):
    import unicodedata
    s = unicodedata.normalize('NFKC', s.replace('\n', '').replace(' ', '').replace('\u3000', ''))
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def ps1_memory(root=PS1_DEFAULT):
    """-> {normalised Japanese: English (escaped, padding stripped)} from the PS1 project"""
    import json
    rows = json.load(open(os.path.join(root, 'script', 'progstr.json'), encoding='utf-8'))
    en = {}
    d = os.path.join(root, 'tl', 'progstr')
    for fn in sorted(os.listdir(d)):
        for ln in open(os.path.join(d, fn), encoding='utf-8'):
            if not ln.startswith('#') and '\t' in ln:
                k, e = ln.rstrip('\n').split('\t', 1)
                if e and e != '-' and not e.startswith('{'):
                    en[k] = re.sub(r'\{@\d+\}', '', e).strip(' ')
    mem = {}
    for r in rows:
        e = en.get(r['key'])
        if e:
            mem.setdefault(_norm(r['jp']), e)
    return mem


def apply(path):
    """merge "VA<TAB or |>English" lines (VA may leave out the leading 4) into tl/exestr.txt"""
    jp, tl, ov, bad = japanese(), load_tl(), load_overrides(), 0
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if not ln or ln.startswith('#'):
            continue
        k, en = re.split(r'[|\t]', ln, maxsplit=1)
        va, _, ref = k.partition('@')
        va = int(va, 16)
        va += 0x400000 if va < 0x400000 else 0
        if va not in jp or (en not in ('', '-') and not check_fmt(jp[va], unesc(en))):
            print('! %s: %s -> %s' % (k, esc(jp[va]) if va in jp else 'no such string', en))
            bad += 1
        elif ref:
            ov[va, int(ref, 16)] = unesc(en)
        else:
            tl[va] = unesc(en)
    with open(TL, 'w', encoding='utf-8') as f:
        f.write('# TENSHOU.EXE strings: VA<TAB>English (tools/exestr.py; "-" = keep the original)\n')
        f.writelines('%x\t%s\n' % (a, esc(tl[a])) for a in sorted(tl) if tl[a])
        f.writelines('%x@%x\t%s\n' % (a, r, esc(ov[a, r])) for a, r in sorted(ov))
    print('%d lines in %s, %d refused' % (len(tl) + len(ov), TL, bad))


def ps1(root=PS1_DEFAULT):
    mem = ps1_memory(root)
    out, n = [], 0
    for ln in open(WORK, encoding='utf-8'):
        f = ln.rstrip('\n').split('\t')
        if not ln.startswith('#') and len(f) >= 3 and not f[2]:
            e = mem.get(_norm(unesc(f[1])))
            if e:
                f[2] = e
                n += 1
                ln = '\t'.join(f) + '\n'
        out.append(ln)
    open(WORK, 'w', encoding='utf-8').writelines(out)
    print('%d strings got PS1 English -> %s' % (n, WORK))


def todo(n=None):
    jp, tl = japanese(), load_tl()
    have = set(jp[va] for va in resolve(jp, tl)) | set(jp[va] for va, en in tl.items() if en == '-' and va in jp)
    seen = []
    for va in sorted(jp):
        if jp[va] not in have and jp[va] not in seen:
            seen.append(jp[va])
    for s in seen[:n]:
        print(esc(s))
    print('%d unique without English' % len(seen), file=sys.stderr)


def stats():
    jp, tl = japanese(), load_tl()
    en = resolve(jp, tl)
    keep = sum(1 for va in jp if va not in en and tl.get(va) == '-')
    print('%d strings: %d English, %d kept Japanese ("-"), %d untranslated'
          % (len(jp), len(en), keep, len(jp) - len(en) - keep))


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == 'survey':
        write_refs()
    elif a[0] == 'export':
        export()
    elif a[0] == 'save':
        save()
    elif a[0] == 'ps1':
        ps1(*a[1:])
    elif a[0] == 'apply':
        apply(a[1])
    elif a[0] == 'check':
        import patchgen
        _, _, bad = patchgen.strings(patchgen.image())
        print('\n'.join(bad + ['%d errors' % len(bad)]))
    elif a[0] == 'todo':
        todo(int(a[1]) if len(a) > 1 else None)
    elif a[0] == 'stats':
        stats()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()

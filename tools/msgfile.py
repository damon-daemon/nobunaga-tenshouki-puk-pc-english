"""MESSAGE.N6P (24 blocks) and BFILE.N6P (27 blocks, officer bios): Koei message script, PC version.

Each file is an LS11 archive (ls11.py), one entry per block. Block = u16 block-relative offsets, count = first
offset / 2, then the records. Message id = block * 1000 + index. Block 0 (grammar words) is the same in both files.
The game loads block 0 at +0 and the current block at +0x1ea9 (= the clean block 0's size) of one 0x8000 buffer
(loader 0x46bf9b, id lookup 0x46beea, byte reader 0x46b7cd); hook/text.c makes both larger.

The bytecode is the PS1 version's (Parser below is unchanged from that project):
Record = segments, each ending in 05 05 05.
  01 'I' cond      if cond false skip to after the next "X 05 05", else print the segment and end
  01 'S' expr      skip expr segments
  01 'C' u16       call message id      01 'J' u16   jump to message id
  02 ...           expression printed as text (names, numbers)
  1b x             ESC: H = half-width kana shown as hiragana (default), K/k = katakana, C/W passed on
  0a               newline (08, 09 also passed to the renderer); other bytes < 0x20 ignored
  0xa6-0xdf        half-width kana -> full-width hira/kata; other bytes >= 0x20: SJIS (2 bytes) / ASCII
cond := cmp (06 op cmp)* ; cmp := expr [04 op expr] ; expr := term (03 op term)*
term := 02 v args(kind_of(v)) | digit{1,5}
"""
import os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ls11, paths

FILES = {'MESSAGE': 'MESSAGE.N6P', 'BFILE': 'BFILE.N6P'}
NBLOCKS = {'MESSAGE': 24, 'BFILE': 27}
END = b'\x05\x05\x05'
BUF, SPLIT = 0x20000, 0x4000             # hook/text.c: buffer size, where the current block starts


def records(blk):
    n = struct.unpack_from('<H', blk, 0)[0] // 2
    offs = struct.unpack_from('<%dH' % n, blk, 0)
    return [blk[a:e] for a, e in zip(offs, list(offs[1:]) + [len(blk)])]


def load(which):
    """Clean file -> list of record lists."""
    out = [records(b) for b in ls11.unpack(open(paths.orig(FILES[which]), 'rb').read())]
    assert len(out) == NBLOCKS[which]
    return out


class ParseError(Exception):
    pass


def kind_of(v):
    """Operand kind after 02 v (term 0x800824a4): 'off' officer slot + field byte (+1 after 0x0e), 'f' field
    byte, 'num' digits, 'a'/'aa' one/two "02 nn" args, '' none."""
    if 1 <= v <= 0x0a:
        return 'off'
    if v <= 0x19:
        return 'f'                        # castle/other entity slots + field byte
    if v in (0x29, 0x2a):
        return 'num'
    if 0x2b <= v <= 0x2f:
        return 'aa'
    if v in (0x32, 0x33):
        return 'a'
    return ''                             # 1a-28 string/number params, callbacks; 30, 31


class Parser:
    """Splits a record into tokens: ('t', bytes) text, ('c', bytes) code (kept verbatim)."""

    def __init__(self, b):
        self.b, self.i = b, 0

    def peek(self, k=0):
        return self.b[self.i + k] if self.i + k < len(self.b) else None

    def take(self, n=1):
        s = self.b[self.i:self.i + n]
        if len(s) < n:
            raise ParseError('eof at %#x' % self.i)
        self.i += n
        return s

    def digits(self):
        k = 0
        while k < 4 and self.peek() is not None and 0x30 <= self.peek() <= 0x39:
            self.take(); k += 1

    def term(self):
        c = self.peek()
        if c == 2:
            v = self.take(2)[1]
            k = kind_of(v)
            if k == 'off':
                if self.take()[0] == 0x0e:
                    self.take()
            elif k == 'f':
                self.take()
            elif k == 'num':
                if self.peek() is None or not 0x30 <= self.peek() <= 0x39:
                    raise ParseError('num at %#x' % self.i)
                self.take(); self.digits()
            elif k in ('a', 'aa'):
                for _ in k:
                    if self.peek() != 2:
                        raise ParseError('arg at %#x' % self.i)
                    self.take(2)
        elif c is not None and 0x30 <= c <= 0x39:
            self.take(); self.digits()
        else:
            raise ParseError('term %r at %#x' % (c, self.i))

    def expr(self):
        self.term()
        while self.peek() == 3:
            self.take(2); self.term()

    def cmp(self):
        self.expr()
        if self.peek() == 4:
            self.take(2); self.expr()

    def cond(self):
        self.cmp()
        while self.peek() == 6:
            self.take(2); self.cmp()

    def tokens(self):
        out, txt = [], bytearray()

        def code(s):
            if txt:
                out.append(('t', bytes(txt))); txt.clear()
            out.append(('c', self.b[s:self.i]))

        while self.i < len(self.b):
            s, c = self.i, self.b[self.i]
            if c == 5 and self.b[s:s + 3] == END:
                self.i += 3; code(s)
            elif c == 1:
                op = self.take(2)[1]
                if op == 0x49:
                    self.cond()
                elif op == 0x53:
                    self.expr()
                elif op in (0x43, 0x4a):
                    self.take(2)
                code(s)
            elif c == 2:
                self.expr(); code(s)
            elif c == 0x1b:
                self.take(2); code(s)
            elif c < 0x20:
                self.i += 1; code(s)
            elif 0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc:
                txt += self.take(2)
            else:
                txt += self.take()
        if txt:
            out.append(('t', bytes(txt)))
        return out


def build_block(recs):
    offs, pos = [], 2 * len(recs)
    for r in recs:
        offs.append(pos); pos += len(r)
    return struct.pack('<%dH' % len(recs), *offs) + b''.join(recs)


def check_sizes(which, blks):
    """The position in the buffer is a u16 (0x4cd758), so SPLIT + block must stay below 64 KB."""
    errs = []
    for b, recs in enumerate(blks):
        n, lim = len(build_block(recs)), SPLIT if b == 0 else 0x10000 - SPLIT
        if n > lim:
            errs.append('%s block %d: %d > %d bytes' % (which, b, n, lim))
    return errs


def build(which, blks):
    """Record lists -> LS11 file (unchanged blocks keep their clean compressed bytes)."""
    return ls11.pack([build_block(r) for r in blks], orig=open(paths.orig(FILES[which]), 'rb').read())


if __name__ == '__main__':
    for w in FILES:
        blks = load(w)
        n = sum(len(Parser(r).tokens()) and 1 for b in blks for r in b)
        same = build(w, blks) == open(paths.orig(FILES[w]), 'rb').read()
        print('%s: %d blocks, %d records parse, rebuild %s' % (w, len(blks), n, 'identical' if same else 'DIFFERS'))

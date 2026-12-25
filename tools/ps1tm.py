"""Reuse the English of our PS1 Tenshouki translation (~/Projects/nobunaga_tenshouki_puk_ps1_translation).

A PC segment gets the English of a PS1 segment of the same file with the same Japanese and the same inline codes
(line breaks, spaces and kana escapes ignored): the record with the same id first, else the first in the file.
Entries already in tl/msg win. The PS1 project is only read.

usage: ps1tm.py stats | import     [PS1_PROJECT]"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths, text, tl

# runs inside the PS1 project's tools/ (its own modules)
_DUMP = r'''
import json, sys
import msgfile, text, tl
out = []
for w in msgfile.FILES:
    tls = tl.load_tls(w); tm = tl.memory(w, tls)
    for b in tl.blocks_of(w):
        for k, toks in sorted(tl.jp_block(w, b).items()):
            out.append([w, k[0], k[1], [[a, v.hex()] for a, v in toks], tls[b].get(k, tm.get(text.seg_str(toks)))])
json.dump(out, sys.stdout)
'''


def norm(tokens):
    out = b''
    for k, v in tokens:
        if k == 't':
            out += v.replace(b'\x81\x40', b'').replace(b' ', b'')
        elif v != b'\n' and v[:1] != b'\x1b':
            out += b'<' + v.hex().encode() + b'>'
    return out


def ps1(root):
    py = os.path.join(root, '.venv', 'bin', 'python')
    r = subprocess.run([py if os.path.exists(py) else sys.executable, '-B', '-c', _DUMP], stdout=subprocess.PIPE,
                       cwd=os.path.join(root, 'tools'), check=True)
    return [(w, m, n, [(a, bytes.fromhex(v)) for a, v in t], en) for w, m, n, t, en in json.loads(r.stdout)]


def main():
    cmd = sys.argv[1]
    by_id, by_text = {}, {}
    for w, m, n, toks, en in ps1(sys.argv[2] if len(sys.argv) > 2 else paths.PS1_DEFAULT):
        if en is None:
            continue
        by_id[(w, m, n)] = (norm(toks), en)
        by_text.setdefault((w, norm(toks)), en)
    tot = hit = 0
    for w in tl.msgfile.FILES:
        for b in tl.blocks_of(w):
            recs, t, h, bad = tl.parse_tl(tl.tl_path(w, b)), 0, 0, 0
            for (m, n), toks in sorted(tl.jp_block(w, b).items()):
                t += 1
                k = norm(toks)
                en = by_id[(w, m, n)][1] if by_id.get((w, m, n), (None,))[0] == k else by_text.get((w, k))
                if en is None:
                    continue
                if text.check(toks, en):
                    bad += 1; continue
                h += 1
                recs.setdefault((m, n), en)
            if cmd == 'import' and recs:
                tl.write_tl(w, b, recs)
            print('%-7s %02d: %4d / %4d%s' % (w, b, h, t, '  (%d rejected)' % bad if bad else ''))
            tot += t; hit += h
    print('total: %d / %d segments from the PS1 release' % (hit, tot))


if __name__ == '__main__':
    main()

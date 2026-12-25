"""Copy the clean game files to orig/ and check them against tools/files.tsv (name, size, SHA-1).

usage: setup.py [CD/SETUP folder] [--write]     (--write: make files.tsv from this copy; once)"""
import hashlib, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

TSV = os.path.join(paths.ROOT, 'tools', 'files.tsv')
RENAME = {'TENSHOU.95': 'TENSHOU.EXE'}


def main():
    args = [a for a in sys.argv[1:] if a != '--write']
    src = args[0] if args else os.path.join(paths.GAME_DEFAULT, 'cd', 'SETUP')
    os.makedirs(paths.ORIG, exist_ok=True)
    rows = []
    for f in sorted(os.listdir(src)):
        out = RENAME.get(f.upper(), f.upper())
        shutil.copyfile(os.path.join(src, f), os.path.join(paths.ORIG, out))
        d = open(os.path.join(paths.ORIG, out), 'rb').read()
        rows.append('%s\t%d\t%s' % (out, len(d), hashlib.sha1(d).hexdigest()))
    if '--write' in sys.argv:
        open(TSV, 'w').write('\n'.join(rows) + '\n')
    want = open(TSV).read().split('\n')[:-1]
    bad = sorted(set(want) ^ set(rows))
    print('\n'.join(bad))
    print('%d files, %s' % (len(rows), 'NOT the known release' if bad else 'all match the known release'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())

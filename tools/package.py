"""Package a release: release/<Name>_v<version>.zip with N6PWAV.DLL, N6PEN.PAK and README.txt.

usage: .venv/bin/python tools/package.py 0.9.0

Run tools/build.py first. README.txt is generated from README.md (the notices, "What's translated", "Installing",
"Known issues", "Credits"). No Koei files are packaged: N6PWAV.DLL is our own code, N6PEN.PAK holds diffs against the
game's data files (applied by the DLL in the player's game folder, after checking the originals)."""
import os, re, sys, textwrap, time, zipfile, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n6pak, paths

TITLE = 'Nobunaga no Yabou: Tenshouki with Power-Up Kit (Windows 95) - English Translation'
ZIP_NAME = 'Nobunaga_Tenshouki_PUK_PC_English'


def section(md, name):
    m = re.search(r'^## %s\n(.*?)(?=^## |\Z)' % re.escape(name), md, re.S | re.M)
    if not m:
        sys.exit('README.md has no section "%s"' % name)
    return m.group(1).strip()


def plain(text):
    """Markdown -> readable plain text (bold, code, links, quotes, sub-headings)."""
    text = re.sub(r'^> ?', '', text, flags=re.M)
    text = re.sub(r'^### (.+)$', r'-- \1 --', text, flags=re.M)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text, flags=re.S)
    text = re.sub(r'(?<!\w)\*(\S.*?)\*(?!\w)', r'\1', text)
    text = re.sub(r'`([^`]*)`', r'\1', text)
    return re.sub(r'\[([^\]]+)\]\((http[^)]+)\)', r'\1 (\2)', text)


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r'\d+\.\d+\.\d+', sys.argv[1]):
        sys.exit('usage: tools/package.py VERSION   (e.g. 0.9.0)')
    version = sys.argv[1]
    dll, pak = (os.path.join(paths.BUILD, f) for f in ('N6PWAV.DLL', paths.PAK_NAME))
    for p in (dll, pak):
        if not os.path.exists(p):
            sys.exit('missing %s (run tools/build.py first)' % p)
    if open(dll, 'rb').read() == open(paths.orig('N6PWAV.DLL'), 'rb').read():
        sys.exit('build/N6PWAV.DLL is the game\'s own file')
    data = open(pak, 'rb').read()                            # the pack was made against these orig/ files
    for i in range(int.from_bytes(data[8:12], 'little')):
        name, osz, ocrc = n6pak.ENTRY.unpack_from(data, 12 + i * n6pak.ENTRY.size)[:3]
        name = name.rstrip(b'\0').decode()
        old = open(paths.orig(name), 'rb').read()
        if (len(old), zlib.crc32(old)) != (osz, ocrc):
            sys.exit('%s entry %s does not match orig/ (rebuild)' % (paths.PAK_NAME, name))

    md = open(os.path.join(paths.ROOT, 'README.md'), encoding='utf-8').read()
    out = [TITLE, 'Version ' + version, '=' * len(TITLE), '']
    for note in re.findall(r'(?:^>.*\n)+', md, re.M):
        out += [textwrap.fill(' '.join(plain(note).split()), 78), '']
    for name in ("What's translated", 'Installing (players)', 'Known issues', 'Credits'):
        out += [name, '-' * len(name), '', plain(section(md, name)), '']
    text = '\ufeff' + '\n'.join(out)                         # BOM: old Notepads then read the macrons right

    os.makedirs(os.path.join(paths.ROOT, 'release'), exist_ok=True)
    zpath = os.path.join(paths.ROOT, 'release', '%s_v%s.zip' % (ZIP_NAME, version))
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(dll, 'N6PWAV.DLL')
        z.write(pak, paths.PAK_NAME)
        info = zipfile.ZipInfo('README.txt', time.localtime()[:6])
        info.external_attr, info.compress_type = 0o644 << 16, zipfile.ZIP_DEFLATED
        z.writestr(info, text.replace('\n', '\r\n'))
    print(zpath)


if __name__ == '__main__':
    main()

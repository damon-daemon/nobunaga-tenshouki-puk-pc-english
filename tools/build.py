"""Build build/N6PWAV.DLL (hook) and build/N6PEN.PAK (diffs of the changed data files)."""
import os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fontgen, gfx, hlp, msgfile, n6pak, names, patchgen, paths, tl


def main():
    files = []
    with ProcessPoolExecutor(4) as pool:                    # the slow parts side by side
        pics = pool.submit(gfx.build)
        texts = {w: pool.submit(tl.english_blocks, w) for w in msgfile.FILES}
        texts = {w: t.result() for w, t in texts.items()}
        pics = pics.result()
    help_files, errs = hlp.build()
    for w, name in msgfile.FILES.items():
        blks, done, e = texts[w]
        blks[0] = texts['MESSAGE'][0][0]                    # BFILE's block 0 is MESSAGE's
        errs += e + msgfile.check_sizes(w, blks)
        files.append((name, msgfile.build(w, blks)))
        print('%s: %d segments' % (w, done))
    if errs:
        sys.exit('\n'.join(errs))
    fontgen.main()
    patchgen.main()
    names.write()
    subprocess.run([os.path.join(paths.HOOK, 'build.sh')], check=True)
    n6pak.make(os.path.join(paths.BUILD, paths.PAK_NAME), files + pics + help_files)


if __name__ == '__main__':
    main()

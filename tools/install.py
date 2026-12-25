"""Install the build into a game folder (or --restore it): N6PWAV.DLL -> N6PWAVJ.DLL, then ours + N6PEN.PAK.

usage: install.py FOLDER [--log] | install.py FOLDER --restore"""
import hashlib, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

j = os.path.join


def main():
    d = sys.argv[1]
    real, kept = j(d, 'N6PWAV.DLL'), j(d, 'N6PWAVJ.DLL')
    clean = hashlib.sha1(open(paths.orig('N6PWAV.DLL'), 'rb').read()).hexdigest()
    if not os.path.exists(kept):
        if hashlib.sha1(open(real, 'rb').read()).hexdigest() != clean:
            sys.exit('N6PWAV.DLL is not the original')
        if '--restore' in sys.argv:
            return print('nothing installed')
        os.rename(real, kept)
    if '--restore' in sys.argv:
        os.replace(kept, real)
        for f in (paths.PAK_NAME, 'TEXTLOG.TXT'):
            if os.path.exists(j(d, f)):
                os.remove(j(d, f))
        shutil.rmtree(j(d, 'english'), ignore_errors=True)
        return print('restored')
    shutil.copyfile(j(paths.BUILD, 'N6PWAV.DLL'), real)
    shutil.copyfile(j(paths.BUILD, paths.PAK_NAME), j(d, paths.PAK_NAME))
    if '--log' in sys.argv:
        open(j(d, 'TEXTLOG.TXT'), 'w').close()
    print('installed in', d)


if __name__ == '__main__':
    main()

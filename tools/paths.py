"""Project folders and the clean game files.

orig/   clean copies of the CD's SETUP files (tools/setup.py makes it; git-ignored); TENSHOU.95 = the EXE.
script/ generated working text (Japanese + English; git-ignored).  build/ = build output (git-ignored).
tl/     our own English."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG, BUILD, SCRIPT, TL, HOOK = (os.path.join(ROOT, d) for d in ('orig', 'build', 'script', 'tl', 'hook'))
EXE_NAME = 'TENSHOU.EXE'
PAK_NAME = 'N6PEN.PAK'
GAME_DEFAULT = os.path.expanduser('~/Games/Nobunaga.Tenshouki.PUK')
PS1_DEFAULT = os.path.expanduser('~/Projects/nobunaga_tenshouki_puk_ps1_translation')


def orig(name):
    p = os.path.join(ORIG, name.upper())
    if not os.path.exists(p):
        raise FileNotFoundError('orig/%s missing: run tools/setup.py first' % name)
    return p

# Nobunaga no Yabou: Tenshouki with Power-Up Kit (PC, Windows 95) — English Translation

A fan translation of **信長の野望・天翔記 with パワーアップキット** for Windows 95 (Koei) into English.
*Tenshouki* is the sixth *Nobunaga's Ambition*: you lead a clan in Sengoku-era Japan, govern your
castles through your corps commanders, train and recruit officers, deal with the other daimyo and
the imperial court, and fight field battles and sieges to unify the country. The Power-Up Kit adds
scenarios, editors and more.

> **This is a full machine translation.** The game's text was translated from Japanese by an AI
> model, not by a human translator, and it has not been proofread by a fluent Japanese speaker.
> Much of it is shared with our translation of the PlayStation version
> ([nobunaga-tenshouki-puk-english](https://github.com/damon-daemon/nobunaga-tenshouki-puk-english)).
> Expect occasional mistranslations, awkward phrasing and inconsistent terms. Corrections are
> welcome.

> **This is a beta.** The game's text is in English and the main screens, commands, diplomacy,
> battles and sieges have been seen in game, but many events, the contests and the endings have
> not. Expect some text that is squeezed, cut short or wrapped oddly.

This repository contains the English text and the tools that build the patch. It does **not**
contain the game or any of its data — you need your own copy of the game.

## Screenshots

| | | |
|:-:|:-:|:-:|
| ![Scenario](docs/screenshots/01_scenario.png) | ![Introduction](docs/screenshots/02_intro.png) | ![Daimyo select](docs/screenshots/03_daimyo.png) |
| Scenario select | Scenario introduction | Daimyo select |
| ![Main map](docs/screenshots/04_map.png) | ![Officer](docs/screenshots/05_officer.png) | ![Clan map](docs/screenshots/06_clan_map.png) |
| Main map | Officer and biography | Clan map |
| ![Envoy](docs/screenshots/07_envoy.png) | ![Battle](docs/screenshots/08_battle.png) | |
| Envoy | Battle | |

## What's translated

- All message text: dialogue, events and news, the scenario introductions, treasure and castle
  descriptions, officer biographies
- The program's own text: menu bar, windows, lists, labels, settings, editors, battle screens
- Names of officers (with macrons: Hōjō, Mōri), clans, castles, provinces, treasures and court
  titles, drawn in English at run time
- Text drawn into graphics: the top bar, command buttons, seasons and weather, battle labels
- The help file (Help menu), with its index
- A proportional English font with word wrap; windows, lists and buttons are laid out for the
  English text

Not translated: the title logo, any text inside the movies, and the pictures in the help file
(Japanese screenshots).

## Known issues

- **Not tested on a real Windows system**, only under Wine on Linux.
- Some labels are abbreviated or squeezed to fit narrow boxes, and a few long names are cut
  (for example Nihonmatsu Yoshikuni in the daimyo list).
- The help file is in the old WinHelp format. Windows 10 and 11 no longer include a viewer for
  it, so the Help menu may not open there. The Japanese help file has the same problem.

Bug reports with a screenshot and where it happened are welcome.

## Installing (players)

The patch is made for the **2002 rerelease** of the Windows version (`TENSHOU.EXE` dated
19 November 2002, 1,012,736 bytes). With another release the game stays in Japanese.

1. Install the game from your disc.
2. Open the game folder (the one with `TENSHOU.EXE`) and **rename `N6PWAV.DLL` to
   `N6PWAVJ.DLL`**. Don't skip this: it holds the game's sound effects. When updating from an
   older version of this patch, `N6PWAVJ.DLL` is already there: skip this step.
3. Copy `N6PWAV.DLL` and `N6PEN.PAK` from the zip into the game folder.
4. Start the game as usual. On the first start the patch writes the translated data files into a
   new folder `english` in the game folder, so the game folder must be writable.

Apart from the renamed `N6PWAV.DLL`, the game's own files stay as they are.

If the game is still in Japanese, it is another release, or the folder is not writable. If the
sound effects are gone, `N6PWAVJ.DLL` is missing: copy `N6PWAV.DLL` from the `SETUP` folder of the
disc into the game folder under the name `N6PWAVJ.DLL`.

To uninstall: delete `N6PWAV.DLL`, `N6PEN.PAK` and the `english` folder, then rename `N6PWAVJ.DLL`
back to `N6PWAV.DLL`.

**Linux (Wine):** the patch needs no DLL override. The game itself is another matter: it wants a
256-colour screen and Japanese fonts and did not run in a plain Wine setup for us. Get the Japanese
game running first, then add the patch.

## How it works

The patch is two files:

- `N6PWAV.DLL` takes the place of the game's sound-effect library and passes the sound calls on to
  the original (`N6PWAVJ.DLL`). When the game starts, it applies the translation in memory: English
  text, font, word wrap, window sizes, names. `TENSHOU.EXE` is not changed on disk.
- `N6PEN.PAK` holds the changes to the data files as differences against the originals. On the first
  start the DLL checks the originals and writes the English copies to `english\`.

## Building from source

Requirements: Python 3.10+, clang, lld-link and llvm-dlltool (LLVM), and the game disc.

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/setup.py DISC/SETUP       # copies the game files to orig/ and checks them
.venv/bin/python tools/build.py                  # build/N6PWAV.DLL + build/N6PEN.PAK
.venv/bin/python tools/install.py GAME_FOLDER    # optional: install for testing (--restore undoes it)
.venv/bin/python tools/package.py 0.9.0          # release/Nobunaga_Tenshouki_PUK_PC_English_v0.9.0.zip
```

`tools/setup.py` checks every game file against `tools/files.tsv` (size and SHA-1). `orig/`,
`script/`, `build/` and `release/` are never committed.

## Repository layout

| Path | Contents |
|---|---|
| `tl/msg/` | English for the message files (`MESSAGE.N6P`, `BFILE.N6P`), one file per block |
| `tl/exestr.txt`, `exestr_refs.tsv` | English for the program's own strings, by address |
| `tl/names.txt`, `gfx.txt`, `hlp.txt` | Names; labels in graphics; the help file |
| `tools/setup.py`, `build.py`, `install.py`, `package.py` | Set up from the disc, build, test-install, package a release |
| `tools/tl.py`, `msgfile.py`, `ls11.py`, `text.py`, `ps1tm.py` | Message text: show, check, build; import from our PS1 translation |
| `tools/exestr.py`, `patchgen.py`, `names.py`, `rsrc.py` | Program strings, names, menu and dialog -> run-time patches |
| `tools/pixfont.py`, `fontgen.py` | The English pixel font |
| `tools/gfx.py`, `npk.py`, `hlp.py`, `n6pak.py` | Graphics; help file; data file differences |
| `hook/` | The DLL: start-up (`main.c`), font (`text.c`), layout (`wrap.c`), names (`names.c`), data files (`datafiles.c`), patches (`exepatch.c`) |

## Credits

- Translation and hacking: [damon-daemon](https://github.com/damon-daemon)
- Nobunaga no Yabou: Tenshouki with Power-Up Kit © Koei Tecmo. This is an unofficial fan project,
  not affiliated with or endorsed by Koei Tecmo. Please support the official releases.

## License

The tools, documentation and English translation text in this repository are released under the
[MIT License](LICENSE). This covers only original work in this repository: the game itself and
all of its content (code, Japanese text, graphics, audio) are copyright Koei Tecmo and are not
included or licensed here.

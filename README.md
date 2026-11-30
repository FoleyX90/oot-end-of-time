# End of Time (working title)

A fan-made total-conversion mod in progress: a dark, adult-Link sequel to Majora's Mask, built on the PC recompilation of the Ocarina of Time remake ([Longshot](https://git.magicbean.dev/MagicBeanDev/Longshot)).

**This repository contains no game files.** The tools read resources from your own legally obtained copy of the game, as built by Longshot, and write mods into Longshot's `mods` folder.

## Status

The proof of concept works. New Game skips the intro and starts adult Link in a custom scene with custom box collision. See [NOTES.md](NOTES.md) for everything confirmed so far, the file formats, and the test log.

## Requirements

- Longshot v3.2.0 built from game build `e0f3ccfa`. The paths are currently hard-coded in the tools (`GAME = ...`).
- Python 3.11+ with `pip install zstandard`
- ffmpeg with `libsvtav1` (only for the intro skip)

## Tools

| Script | What it does |
| --- | --- |
| `tools/nxfmt.py` | Read `.zs` (zstd + the game's dictionaries), SARC (read/write) and BYML; `dump` / `ls` / `cat` / `grep` |
| `tools/byml.py` | Typed BYML v7 reader/writer (round-trips the game's files) |
| `tools/rstb.py` | Resource size table reader/writer |
| `tools/make_skip_intro_mod.py` | `mods/05-skip-intro`: no intro video, no Deku Tree scene, camera starts behind Link |
| `tools/make_clone_scene.py --start --whitebox [--layout NAME]` | `mods/20-contract-ruin`: the custom scene, New Game start, whitebox collision |
| `tools/whitebox_layout.py` | The whitebox layout (a list of boxes); default `--layout` |
| `tools/village_layout.py` | `--layout village`: the abandoned burned village |
| `tools/gallery_layout.py` | `--gallery`: every catalogued model in numbered rows |
| `tools/catalog.py` | Builds `catalog/models.md` (gallery legend with sizes) |
| `tools/make_start_scene_mod.py` | Early experiment: swap the New Game scene by byte patch |

## Credits

The scene-cloning and box-collision recipes follow the research published in [Kabosune/oot-remake-modding](https://github.com/Kabosune/oot-remake-modding).

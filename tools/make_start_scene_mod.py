"""Build a mod that changes the scene New Game starts in, by patching the
FirstBancParam path string in the title/opening sequence AINB files.

Only same-length replacements are safe with this byte patch (no AINB rewriting yet).

  python tools/make_start_scene_mod.py KokiriForest_Child KokiriForest_Adult 10-start-scene
"""
import os, sys

GAME = r"C:\Users\justi\Games\Longshot\stable\v3.2.0"
FILES = [
    "Sequence/FormalSequence.root.ainb",
    "Sequence/Opening.module.ainb",
    "Sequence/Title.module.ainb",
    "Sequence/NormalTitle.module.ainb",
    # The opening's loading event carries its own scene (MayaLocationParam.BancParamName);
    # this is what actually loads the first scene on New Game.
    "Event/EventSetting/EventSettingComponent/GameEventBaseSetting/"
    "Opening_LoadingKokiriForest.game__event__GameEventBaseSetting.bgyml",
]

def main(old_scene, new_scene, mod_name):
    old = f"Work/Banc/GameBancParam/{old_scene}.game__banc__GameBancParam.gyml".encode()
    new = f"Work/Banc/GameBancParam/{new_scene}.game__banc__GameBancParam.gyml".encode()
    if len(old) != len(new):
        sys.exit(f"length differs ({len(old)} vs {len(new)}); needs a real AINB writer")
    for rel in FILES:
        data = open(os.path.join(GAME, "romfs", rel), "rb").read()
        n = data.count(old)
        if n == 0:
            print(f"skip {rel}: string not found"); continue
        out = os.path.join(GAME, "mods", mod_name, "romfs", rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(data.replace(old, new))
        print(f"patched {rel}: {n} occurrence(s)")

if __name__ == "__main__":
    main(*sys.argv[1:4])

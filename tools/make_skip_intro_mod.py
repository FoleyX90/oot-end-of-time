"""Build mods/05-skip-intro: skip the New Game intro.

 1. Event/Movie/Dm_Kokiri_0000.webm -> 1 s black clip (the pre-rendered Deku Tree intro video)
 2. Event/EventFlow/OpeningEvent.bfevfl.zs: in entry point Opening_Introduction, the chain is
      ... ev28 camera -> ev23 Wait -> ev0 EventTransition (the cutscene) -> ev17 IsEventSkipped? -> ev19 fade ...
    Patch ev23.next from 0 to 17 so the EventTransition (in-engine Deku Tree scene) never runs, while the
    fades, Navi placement, BGM, challenge step and autosave around it still do.

BFEVFL v4 notes (OpeningEvent): EVFL block at 0x90, events array at 0x308, 48 bytes per event:
  +0 name ptr (u64), +8 type (0 action, 1 switch, 2 fork, 3 join, 4 subflow), +10 next (u16),
  +12 actor idx, +14 action/query idx.
"""
import os, shutil, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import zstandard as zstd
import nxfmt

GAME = r"C:\Users\justi\Games\Longshot\stable\v3.2.0"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(GAME, "mods", "05-skip-intro", "romfs")
FLOW = "Event/EventFlow/OpeningEvent.bfevfl.zs"
EVENTS_OFF, EVENT_SIZE = 0x308, 48

def name_of(d, i):
    p = struct.unpack_from("<Q", d, EVENTS_OFF + EVENT_SIZE * i)[0]
    n = struct.unpack_from("<H", d, p)[0]
    return d[p + 2:p + 2 + n].decode()

def main():
    old = os.path.join(GAME, "mods", "05-skip-intro-movie")
    if os.path.exists(old):
        shutil.rmtree(old)
    if os.path.exists(os.path.dirname(MOD)):
        shutil.rmtree(os.path.dirname(MOD))

    movie = os.path.join(MOD, "Event/Movie/Dm_Kokiri_0000.webm")
    os.makedirs(os.path.dirname(movie), exist_ok=True)
    blank = os.path.join(ROOT, "build", "blank_1s_1080p60.webm")
    if not os.path.exists(blank):   # same format as the game's intro: AV1, 1920x1080, 60 fps, no audio
        import subprocess
        os.makedirs(os.path.dirname(blank), exist_ok=True)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                        "-i", "color=c=black:s=1920x1080:r=60", "-t", "1", "-c:v", "libsvtav1",
                        "-pix_fmt", "yuv420p", "-an", blank], check=True)
    shutil.copy(blank, movie)

    raw = open(os.path.join(nxfmt.ROMFS, FLOW), "rb").read()
    d = bytearray(nxfmt.unzs(raw))
    assert d[0x90:0x94] == b"EVFL"
    assert name_of(d, 17) == "Event23" and d[EVENTS_OFF + EVENT_SIZE * 17 + 8] == 1   # the skip-check switch
    # (event index, its name, old next, new next, why)
    PATCHES = [
        (23, "Event27", 0, 17, "Wait -> skip-check: bypass EventTransition (the Deku Tree scene)"),
        # Camera fix: these use absolute Kokiri Forest coordinates (Deku Tree view; beside Link's bed) and
        # ev3 makes the player camera keep that pose, so in any other scene the camera starts far away.
        (27, "Event31", 28, 23, "TerrainPin -> Wait: skip ev28 camera move to the Deku Tree"),
        (10, "Event2", 26, 21, "NaviWarp -> Wait: skip fork ev26 (ev16 camera to Link's bed + DoF subflow)"),
        (2, "Event10", 3, 4, "Navi talked flag -> AutoSave: skip ev3 'player camera keeps event pose'"),
    ]
    for i, name, old_next, new_next, why in PATCHES:
        e = EVENTS_OFF + EVENT_SIZE * i
        assert name_of(d, i) == name and d[e + 8] == 0, (i, name_of(d, i))
        assert struct.unpack_from("<H", d, e + 10)[0] == old_next, (i, struct.unpack_from("<H", d, e + 10)[0])
        struct.pack_into("<H", d, e + 10, new_next)
        print(f"  ev{i}: next {old_next} -> {new_next}  ({why})")
    dict_id = zstd.get_frame_parameters(raw).dict_id
    cdict = nxfmt._load_dicts().get(dict_id) if dict_id else None
    out = zstd.ZstdCompressor(level=16, dict_data=cdict, write_content_size=True).compress(bytes(d))
    p = os.path.join(MOD, FLOW)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(out)
    print("05-skip-intro: intro video blanked; Deku Tree scene and Kokiri-specific camera moves skipped")

if __name__ == "__main__":
    main()

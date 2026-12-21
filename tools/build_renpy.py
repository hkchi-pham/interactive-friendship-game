#!/usr/bin/env python3
"""
MEMBER 4 — BUILD SCRIPT

Assembles everything Ren'Py needs into a target game/ directory.

    python tools/build_renpy.py /path/to/MyRenpyProject/game

Never hand-copy these files. Run this after any change to engine/ or chapters/.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    target = os.path.abspath(sys.argv[1])

    print("Validating...")
    if subprocess.call([sys.executable, os.path.join(ROOT, "tools", "simulate.py"), "--validate"]):
        print("Validation failed — build aborted.")
        return 1

    print("Transpiling chapters...")
    gen = os.path.join(target, "chapters_generated")
    if subprocess.call([sys.executable, os.path.join(ROOT, "tools", "transpile.py"), "--out", gen]):
        return 1

    # engine package -> game/python-packages/engine
    pkg = os.path.join(target, "python-packages", "engine")
    shutil.rmtree(pkg, ignore_errors=True)
    shutil.copytree(
        os.path.join(ROOT, "engine"), pkg,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    print("  engine/ -> %s" % pkg)

    # chapter data -> game/chapters
    data = os.path.join(target, "chapters")
    shutil.rmtree(data, ignore_errors=True)
    os.makedirs(data)
    for filename in os.listdir(os.path.join(ROOT, "chapters")):
        if filename.endswith(".json"):
            shutil.copy2(os.path.join(ROOT, "chapters", filename), data)
    print("  chapters/*.json -> %s" % data)

    # bridge + overlays
    shutil.copy2(os.path.join(ROOT, "renpy_game", "engine_bridge.rpy"), target)
    overlays_src = os.path.join(ROOT, "renpy_game", "overlays")
    if os.path.isdir(overlays_src):
        overlays_dst = os.path.join(target, "overlays")
        os.makedirs(overlays_dst, exist_ok=True)
        for filename in os.listdir(overlays_src):
            shutil.copy2(os.path.join(overlays_src, filename), overlays_dst)
    print("  engine_bridge.rpy + overlays -> %s" % target)

    print("\nBuild complete. Open the project in Ren'Py and press Run.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
